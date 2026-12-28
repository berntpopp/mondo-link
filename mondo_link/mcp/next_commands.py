"""Builders for `_meta.next_commands` entries: `{tool, arguments}` steps.

The envelope-facing subset (``cmd``, ``widen_cmd``, ``default_error_next_commands``,
``withdrawn_recovery``) is consumed by the error boundary; the per-tool ``after_*``
chainers steer the success path (resolve -> record -> hierarchy -> cross-ontology).
"""

from __future__ import annotations

import unicodedata
from typing import Any


def cmd(tool: str, **arguments: Any) -> dict[str, Any]:
    """One ready-to-call next step."""
    return {"tool": tool, "arguments": arguments}


def widen_cmd(tool: str, base_args: dict[str, Any], total: int, ceiling: int) -> dict[str, Any]:
    """A ready-to-call step that re-runs ``tool`` with ``limit`` raised to fit."""
    return cmd(tool, **{**base_args, "limit": min(total, ceiling)})


def page_cmd(tool: str, base_args: dict[str, Any], next_offset: int) -> dict[str, Any]:
    """A ready-to-call step that fetches the NEXT page (advance ``offset`` forward).

    Preferred over ``widen_cmd`` for large closures: it never re-sends rows the
    client already has, where raising ``limit`` re-fetches the whole head.
    """
    return cmd(tool, **{**base_args, "offset": next_offset})


def safe_echo(value: Any) -> bool:
    """True if a caller string may be repeated in a page/widen step (GTS-CORE-TXT-04):
    at most 200 characters and no control/format code points (Unicode Cc/Cf)."""
    text = str(value)
    return len(text) <= 200 and not any(unicodedata.category(c) in ("Cc", "Cf") for c in text)


def _more_steps(
    tool: str, base_args: dict[str, Any], payload: dict[str, Any], ceiling: int
) -> list[dict[str, Any]]:
    """Forward-page step (if any) then a widen step, for a truncated list payload.

    Omitted when a repeated argument fails ``safe_echo``.
    """
    if not payload.get("truncated") or not all(map(safe_echo, base_args.values())):
        return []
    steps: list[dict[str, Any]] = []
    next_offset = payload.get("next_offset")
    if next_offset is not None:
        steps.append(page_cmd(tool, base_args, int(next_offset)))
    steps.append(widen_cmd(tool, base_args, int(payload.get("total", 0)), ceiling))
    return steps


def default_error_next_commands(
    tool: str, error_code: str, arguments: dict[str, Any]
) -> list[dict[str, Any]]:
    """A fixed, argument-free recovery step for an error lacking explicit steps.

    The caller's own input (``term``/``query``/``xref_id``) is NOT echoed into a
    recovery argument: on the error path that value is unresolved and may carry
    injection prose, so echoing it into a ``next_commands`` argument would place
    attacker-influenced text into an executable recovery suggestion. Recovery
    therefore routes to fixed, argument-free discovery commands only.
    """
    if error_code == "upstream_unavailable":
        # The local Mondo index is this server's only upstream; when it is unavailable
        # (missing/building), get_diagnostics reports its build status.
        return [cmd("get_diagnostics")]
    return [cmd("get_server_capabilities")]


def withdrawn_recovery(replaced_by: list[dict[str, str]]) -> list[dict[str, Any]]:
    """After an obsolete-term error: chain to the successor record(s)."""
    targets = [r.get("mondo_id") for r in replaced_by if r.get("mondo_id")]
    if not targets:
        return [cmd("get_server_capabilities")]
    return [cmd("get_disease", term=t) for t in targets[:2]]


def after_capabilities() -> list[dict[str, Any]]:
    """After get_server_capabilities (the discovery root): start the canonical
    resolve->record workflow, then offer the freshness/diagnostics check.

    The discovery root is not exempt from the universal ``next_commands`` invariant
    (its own ``per_call_meta`` lists ``next_commands`` as guaranteed), so it points
    at the first real step rather than leaving the chain empty.
    """
    return [cmd("resolve_disease", query="Marfan syndrome"), cmd("get_diagnostics")]


#: Router-namespaced tools on sibling fleet servers (genefoundry router), with the
#: arguments a step may pass. Not in this server's TOOLS; the router leaves them as-is.
FLEET_TOOLS: dict[str, frozenset[str]] = {
    "hgnc_resolve_symbol": frozenset({"query"}),
    "hpo_get_genes_for_disease": frozenset({"disease_id"}),
    "gencc_get_disease_curations": frozenset({"disease"}),
    "clingen_search_validity": frozenset({"mondo"}),
}

#: Typed absence notes for ``causal_genes: []`` (issue #134): an empty list is Mondo's
#: silence, not evidence that no gene is known. Fixed strings; the lookup is named only
#: when a step is actually offered.
_NO_GENE = "Mondo asserts no causal gene for {}; that is not evidence none is known. "
_SEE_MAP = "map_cross_ontology shows whether {} has an OMIM/Orphanet mapping."
NO_GENE_NOTE = _NO_GENE.format("this term") + _SEE_MAP.format("it")
NO_GENE_NOTE_WITH_STEP = (
    _NO_GENE.format("this term") + "Look genes up by its OMIM/Orphanet id (_meta.next_commands)."
)
NO_GENE_NOTE_BATCH = _NO_GENE.format("rows with causal_genes: []") + _SEE_MAP.format("a term")

#: Note for rolled-up descendant ``causal_genes`` (issue #140): Mondo uses one relation
#: only and sibling descendants (e.g. aniridia 1 / PAX6) may carry no gene axiom.
_INCOMPLETE_GENE = (
    "rolled up from descendants using Mondo's has_material_basis_in_germline_mutation_in "
    "relation only; other subtypes may lack Mondo gene axioms, so this list may be incomplete."
)
INCOMPLETE_GENE_NOTE = (
    f"causal_genes was {_INCOMPLETE_GENE} Verify with GenCC or ClinGen (_meta.next_commands)."
)
INCOMPLETE_GENE_NOTE_BATCH = (
    f"Rows with causal_genes_incomplete: true were {_INCOMPLETE_GENE} Verify with GenCC or ClinGen."
)


def no_gene_steps(disease_ids: list[str]) -> list[dict[str, Any]]:
    """Gene lookup (hpo-link) by the OMIM/ORPHA ids Mondo maps as equivalent (max two)."""
    return [cmd("hpo_get_genes_for_disease", disease_id=i) for i in disease_ids[:2]]


def incomplete_gene_steps(mondo_id: str) -> list[dict[str, Any]]:
    """Second-source gene-disease validity lookups (GenCC, ClinGen) by MONDO id."""
    return [
        cmd("gencc_get_disease_curations", disease=mondo_id),
        cmd("clingen_search_validity", mondo=mondo_id),
    ]


def _gene_steps(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """HGNC lookup (band, locus, details) for each Mondo germline-basis gene."""
    genes = payload.get("causal_genes") or []
    return [cmd("hgnc_resolve_symbol", query=g["symbol"]) for g in genes[:3] if g.get("symbol")]


def after_resolve_disease(resolution: dict[str, Any]) -> list[dict[str, Any]]:
    """After resolve_disease: open the canonical record, else a fixed discovery step.

    The unresolved query is never forwarded (GTS-CORE-TXT-04).
    """
    mondo_id = resolution.get("mondo_id")
    if not mondo_id:
        return [cmd("get_server_capabilities")]
    return [cmd("get_disease", term=mondo_id), *_gene_steps(resolution)]


def after_search(query: str, payload: dict[str, Any]) -> list[dict[str, Any]]:
    """After search_diseases: open the top hit; widen if truncated."""
    hits = payload.get("results", [])
    if not hits:
        return [cmd("get_server_capabilities")]  # never forward a no-hit query (TXT-04)
    steps: list[dict[str, Any]] = []
    top = hits[0].get("mondo_id")
    if top:
        steps.append(cmd("get_disease", term=top))
    steps += _more_steps("search_diseases", {"query": query}, payload, 200)
    return steps or [cmd("get_server_capabilities")]


def after_get_disease(disease: dict[str, Any]) -> list[dict[str, Any]]:
    """After get_disease: walk up the DAG and map across ontologies."""
    mondo_id = disease.get("mondo_id")
    if not mondo_id:
        return [cmd("get_server_capabilities")]
    return [
        cmd("get_disease_ancestors", term=mondo_id),
        cmd("map_cross_ontology", term=mondo_id),
        *_gene_steps(disease),
    ]


def after_ancestors(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """After get_disease_ancestors: offer parents/descendants; widen if truncated."""
    mondo_id = payload.get("mondo_id")
    if not mondo_id:
        return [cmd("get_server_capabilities")]
    steps = _more_steps("get_disease_ancestors", {"term": mondo_id}, payload, 1000)
    steps += [
        cmd("get_disease_parents", term=mondo_id),
        cmd("get_disease_descendants", term=mondo_id),
    ]
    return steps


def after_descendants(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """After get_disease_descendants: offer children/ancestors; widen if truncated."""
    mondo_id = payload.get("mondo_id")
    if not mondo_id:
        return [cmd("get_server_capabilities")]
    steps = _more_steps("get_disease_descendants", {"term": mondo_id}, payload, 1000)
    steps += [
        cmd("get_disease_children", term=mondo_id),
        cmd("get_disease_ancestors", term=mondo_id),
    ]
    return steps


def after_parents(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """After get_disease_parents: open the first parent, then the full ancestor set."""
    mondo_id = payload.get("mondo_id")
    parents = payload.get("parents", [])
    if not mondo_id:
        return [cmd("get_server_capabilities")]
    steps: list[dict[str, Any]] = []
    if parents and parents[0].get("mondo_id"):
        steps.append(cmd("get_disease", term=parents[0]["mondo_id"]))
    steps.append(cmd("get_disease_ancestors", term=mondo_id))
    return steps


def after_children(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """After get_disease_children: open the first child, then the full descendant set."""
    mondo_id = payload.get("mondo_id")
    children = payload.get("children", [])
    if not mondo_id:
        return [cmd("get_server_capabilities")]
    steps: list[dict[str, Any]] = []
    if children and children[0].get("mondo_id"):
        steps.append(cmd("get_disease", term=children[0]["mondo_id"]))
    steps.append(cmd("get_disease_descendants", term=mondo_id))
    return steps


def after_resolve_xref(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """After resolve_xref: open the top matching Mondo term; widen if truncated."""
    matches = payload.get("matches", [])
    if not matches:
        return [cmd("get_server_capabilities")]  # never forward an unmatched xref (TXT-04)
    steps: list[dict[str, Any]] = []
    top = matches[0].get("mondo_id")
    if top:
        steps.append(cmd("get_disease", term=top))
    if payload.get("xref_id"):
        steps += _more_steps("resolve_xref", {"xref_id": payload["xref_id"]}, payload, 200)
    return steps or [cmd("get_server_capabilities")]


def after_cross_ontology(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """After map_cross_ontology: walk up the DAG, or open the record itself."""
    mondo_id = payload.get("mondo_id")
    if not mondo_id:
        return [cmd("get_server_capabilities")]
    return [cmd("get_disease_ancestors", term=mondo_id), cmd("get_disease", term=mondo_id)]


def _first_resolved_id(payload: dict[str, Any]) -> str | None:
    """Return the mondo_id of the first successfully resolved item in a batch."""
    for item in payload.get("results", []):
        if item.get("ok") and item.get("mondo_id"):
            return str(item["mondo_id"])
    return None


def after_resolve_batch(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """After resolve_disease_batch: open the first successfully resolved record."""
    mondo_id = _first_resolved_id(payload)
    if mondo_id:
        return [cmd("get_disease", term=mondo_id)]
    return [cmd("get_server_capabilities")]


def after_get_disease_batch(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """After get_disease_batch: map the first resolved record across ontologies."""
    mondo_id = _first_resolved_id(payload)
    if mondo_id:
        return [cmd("map_cross_ontology", term=mondo_id)]
    return [cmd("get_server_capabilities")]
