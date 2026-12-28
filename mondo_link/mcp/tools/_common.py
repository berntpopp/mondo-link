"""Shared annotated argument types for the Mondo MCP tools."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import Field

from mondo_link.constants import XrefPrefix
from mondo_link.mcp.service_adapters import get_mondo_service

ResponseMode = Annotated[
    Literal["minimal", "compact", "standard", "full"],
    Field(description="Verbosity: minimal|compact|standard|full (default compact)."),
]

QueryStr = Annotated[
    str,
    Field(
        description="A disease label, synonym, a MONDO id (MONDO:0008426 or 0008426), or a "
        "cross-reference CURIE (OMIM:182212, Orphanet:2462, DOID:...).",
        examples=["Shprintzen-Goldberg syndrome", "MONDO:0008426", "OMIM:182212"],
    ),
]

TermStr = Annotated[
    str,
    Field(
        description="A MONDO id (MONDO:0008426 or 0008426), a disease label/synonym, or an "
        "external xref CURIE that resolves to a single Mondo term.",
        examples=["MONDO:0008426", "Marfan syndrome", "OMIM:182212"],
    ),
]

XrefIdStr = Annotated[
    str,
    Field(
        description="An external cross-reference CURIE (prefix:local), e.g. OMIM/Orphanet/DOID, "
        "to resolve back to the Mondo term(s) that map to it.",
        examples=["OMIM:182212", "Orphanet:2462", "DOID:0050776"],
    ),
]

FieldsArg = Annotated[
    list[str] | None,
    Field(
        description="Sparse fieldset: return ONLY these top-level keys (dot into a grouped "
        "object, e.g. 'xrefs.OMIM'). Identity anchors (mondo_id, name, mondo_version) are "
        "always included. Omit for the full payload.",
        examples=[["xrefs.OMIM"], ["definition", "parents"]],
    ),
]

#: A CLOSED array vocabulary: the item type is ``XrefPrefix`` (a ``Literal``), so an
#: ``enum`` appears under ``items`` in the advertised schema and pydantic rejects an
#: unrecognised or blank source (e.g. ``["ICD10CM"]`` / ``[" "]``) with invalid_input
#: BEFORE the tool body -- never schema-valid-but-runtime-rejected, and never silently
#: matching nothing.
PrefixesArg = Annotated[
    list[XrefPrefix] | None,
    Field(
        description="Restrict to these first-class cross-reference sources "
        "(OMIM/ORPHA/DOID/NCIT/UMLS/MESH/MEDGEN/SCTID/GARD/ONCOTREE). An unrecognised prefix is "
        "rejected with invalid_input. Omit to return every source.",
        examples=[["OMIM", "ORPHA"], ["DOID"]],
    ),
]


def _is_live_term(mondo_id: str) -> bool:
    term = get_mondo_service().repo.get_term(mondo_id)
    return term is not None and not term["is_obsolete"]


def needs_absence_note(record: dict[str, Any], response_mode: str) -> bool:
    """A live term's ``causal_genes: []`` gets the note; ``minimal`` and obsolete terms do not.

    Obsolescence is read from the index, not the record: a ``fields`` projection can drop
    the record's own ``obsolete`` flag.
    """
    if response_mode == "minimal" or record.get("causal_genes") != []:
        return False
    return _is_live_term(record["mondo_id"])


def needs_incomplete_gene_note(record: dict[str, Any], response_mode: str) -> bool:
    """A live term with rolled-up descendant ``causal_genes`` gets an incompleteness note."""
    if response_mode == "minimal":
        return False
    genes = record.get("causal_genes")
    if not (isinstance(genes, list) and any("from_descendant" in g for g in genes)):
        return False
    return _is_live_term(record["mondo_id"])
