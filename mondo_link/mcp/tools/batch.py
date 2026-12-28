"""Batch tools: resolve_disease_batch, get_disease_batch (partial success).

These loop the existing single-item service calls behind one tool round-trip. Each
item resolves independently: a per-item failure becomes an ``{ok: false, error_code,
message}`` row (classified by the shared :func:`classify_exception`) rather than
failing the whole call. A batch-size cap returns a single ``invalid_input`` error.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, Any

from fastmcp.tools import ToolResult
from pydantic import Field

from mondo_link.constants import MAX_BATCH_ITEMS
from mondo_link.exceptions import InvalidInputError
from mondo_link.mcp.annotations import READ_ONLY_OPEN_WORLD
from mondo_link.mcp.envelope import McpErrorContext, classify_exception, run_mcp_tool
from mondo_link.mcp.next_commands import (
    INCOMPLETE_GENE_NOTE_BATCH,
    NO_GENE_NOTE_BATCH,
    after_get_disease_batch,
    after_resolve_batch,
)
from mondo_link.mcp.service_adapters import get_mondo_service
from mondo_link.mcp.tools._common import (
    FieldsArg,
    ResponseMode,
    needs_absence_note,
    needs_incomplete_gene_note,
)
from mondo_link.mcp.untrusted_content import (
    UntrustedText,
    enforce_untrusted_text_limits,
)

if TYPE_CHECKING:
    from fastmcp import FastMCP

#: Hard cap on items per batch call (bounds token blowup / abuse). Defined in
#: ``constants`` so capabilities.limits advertises the exact value enforced here.
MAX_BATCH = MAX_BATCH_ITEMS


def _require_batch(items: list[str], field: str) -> None:
    """Validate batch size: non-empty and within ``MAX_BATCH``."""
    if not items:
        raise InvalidInputError(f"{field} must be a non-empty list.", field=field)
    if len(items) > MAX_BATCH:
        raise InvalidInputError(
            f"{field} accepts at most {MAX_BATCH} items (got {len(items)}).", field=field
        )


def _note_gene_rows(payload: dict[str, Any], response_mode: str) -> None:
    """ONE top-level note (never per row) for empty or rolled-up ``causal_genes`` rows."""
    if any(needs_absence_note(row, response_mode) for row in payload["results"]):
        payload["absence_note"] = NO_GENE_NOTE_BATCH
    if any(needs_incomplete_gene_note(row, response_mode) for row in payload["results"]):
        payload["causal_genes_note"] = INCOMPLETE_GENE_NOTE_BATCH


def register_batch_tools(mcp: FastMCP) -> None:
    """Register the batch resolve/get tools on a FastMCP instance."""

    @mcp.tool(
        name="resolve_disease_batch",
        title="Resolve Diseases (batch)",
        annotations=READ_ONLY_OPEN_WORLD,
        output_schema=None,  # Tool-Surface Budget v1 B2 (see tools/__init__.py)
        tags={"disease", "resolve", "batch"},
        description=(
            "Resolve many labels/ids/xrefs in one call (partial success: each item "
            "returns its resolution {mondo_id, name, match_type} or its own "
            "ok=false/error_code/message; the call never fails wholesale). Every row "
            "carries its `index` (0-based, 1:1 with the input) so results key back "
            "uniformly regardless of ok. "
            f"Max {MAX_BATCH} items; compact per item. "
            "Signature: resolve_disease_batch(queries, response_mode=)."
        ),
    )
    async def resolve_disease_batch(
        queries: Annotated[
            list[str],
            Field(
                description=f"1..{MAX_BATCH} disease labels/synonyms, MONDO ids, or xref CURIEs.",
                min_length=1,
                max_length=MAX_BATCH,
                examples=[["Marfan syndrome", "MONDO:0009061", "OMIM:143100"]],
            ),
        ],
        response_mode: ResponseMode = "compact",
    ) -> dict[str, Any] | ToolResult:
        async def call() -> dict[str, Any]:
            _require_batch(queries, "queries")
            svc = get_mondo_service()
            results: list[dict[str, Any]] = []
            for index, query in enumerate(queries):
                try:
                    rec = svc.resolve_disease(query, response_mode=response_mode)
                    # `index` on EVERY row (success and failure) so a client keys results
                    # back to inputs uniformly; a failure row omits the raw `query`
                    # (unresolved input may carry prose the error surface must not echo).
                    results.append({**rec, "index": index, "query": query, "ok": True})
                except Exception as exc:  # per-item boundary; the call still succeeds
                    # `message` is a FIXED classified string and `index` (an int)
                    # correlates the failure to its 1:1-ordered input WITHOUT
                    # echoing the caller's raw value (which could carry injection
                    # prose that survives code-point stripping).
                    code, message = classify_exception(exc)
                    results.append(
                        {"index": index, "ok": False, "error_code": code, "message": message}
                    )
            payload: dict[str, Any] = {"count": len(results), "results": results}
            _note_gene_rows(payload, response_mode)
            payload.setdefault("_meta", {})["next_commands"] = after_resolve_batch(payload)
            return payload

        return await run_mcp_tool(
            "resolve_disease_batch",
            call,
            context=McpErrorContext("resolve_disease_batch", response_mode=response_mode),
        )

    @mcp.tool(
        name="get_disease_batch",
        title="Get Diseases (batch)",
        annotations=READ_ONLY_OPEN_WORLD,
        output_schema=None,  # Tool-Surface Budget v1 B2 (see tools/__init__.py)
        tags={"disease", "batch"},
        description=(
            "Fetch many disease records in one call (partial success per item: each "
            "row is the record or its own ok=false/error_code/message). Each term "
            "accepts a MONDO id, label, or xref CURIE; pass fields=[...] for a sparse "
            "projection. Every row carries its `index` (0-based, 1:1 with the input). "
            f"Max {MAX_BATCH} items; compact per item. "
            "Signature: get_disease_batch(terms, response_mode=, fields=)."
        ),
    )
    async def get_disease_batch(
        terms: Annotated[
            list[str],
            Field(
                description=f"1..{MAX_BATCH} MONDO ids, disease labels/synonyms, or xref CURIEs.",
                min_length=1,
                max_length=MAX_BATCH,
                examples=[["MONDO:0009061", "Marfan syndrome", "OMIM:143100"]],
            ),
        ],
        response_mode: ResponseMode = "compact",
        fields: FieldsArg = None,
    ) -> dict[str, Any] | ToolResult:
        async def call() -> dict[str, Any]:
            _require_batch(terms, "terms")
            svc = get_mondo_service()
            results: list[dict[str, Any]] = []
            # Aggregate every fenced definition across ALL rows so the v1.1
            # ceilings bound the WHOLE batch response (up to MAX_BATCH records),
            # not just each record in isolation (each get_disease already checks
            # its own single definition). A breach raises UntrustedTextLimitError
            # -> a typed invalid_input envelope (never a masked internal_error).
            fenced: list[UntrustedText] = []
            for index, term in enumerate(terms):
                try:
                    rec = svc.get_disease(term, response_mode=response_mode, fields=fields)
                    # `index` on every row for uniform keying (see resolve_disease_batch).
                    results.append({**rec, "index": index, "term": term, "ok": True})
                    definition = rec.get("definition")
                    if isinstance(definition, dict) and definition.get("kind") == "untrusted_text":
                        fenced.append(UntrustedText.model_validate(definition))
                except Exception as exc:  # per-item boundary; the call still succeeds
                    # `index` (int) correlates the failure to its input without
                    # echoing the caller's raw value; `message` is FIXED.
                    code, message = classify_exception(exc)
                    results.append(
                        {"index": index, "ok": False, "error_code": code, "message": message}
                    )
            enforce_untrusted_text_limits(fenced)
            payload: dict[str, Any] = {"count": len(results), "results": results}
            _note_gene_rows(payload, response_mode)
            payload.setdefault("_meta", {})["next_commands"] = after_get_disease_batch(payload)
            return payload

        return await run_mcp_tool(
            "get_disease_batch",
            call,
            context=McpErrorContext("get_disease_batch", response_mode=response_mode),
        )
