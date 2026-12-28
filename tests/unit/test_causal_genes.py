"""Mondo germline-basis genes (issue #127): parse, serve, degrade, chain to HGNC."""

from __future__ import annotations

import shutil
import sqlite3
from pathlib import Path
from typing import Any

import pytest

from mondo_link.data.repository import MondoRepository
from mondo_link.ingest.parser import parse_mondo_obo
from mondo_link.mcp import next_commands as nc
from mondo_link.services.mondo_service import MondoService

SGS = "MONDO:0008426"  # Shprintzen-Goldberg syndrome -> SKI (fixture)
SKI = {
    "hgnc_id": "HGNC:10896",
    "symbol": "SKI",
    "source": "Mondo has_material_basis_in_germline_mutation_in",
}


def test_parser_keeps_hgnc_genes_deduplicated() -> None:
    obo = (
        "[Term]\nid: MONDO:0000208\nname: x\n"
        "intersection_of: has_material_basis_in_germline_mutation_in "
        "http://identifiers.org/hgnc/1 ! ONLYDEF\n"
        "intersection_of: has_material_basis_in_germline_mutation_in "
        "http://identifiers.org/hgnc/11771 ! TGFBI\n"
        "relationship: has_material_basis_in_germline_mutation_in "
        'http://identifiers.org/hgnc/28403 {source="OMIM:616033"} ! TRMT10A\n'
        "relationship: has_material_basis_in_germline_mutation_in "
        "http://identifiers.org/hgnc/11771 ! TGFBI\n"
        "relationship: has_material_basis_in_germline_mutation_in "
        'http://identifiers.org/ncbigene/403811 {source="OMIA:1"} ! KIT\n'
        "relationship: excluded_subClassOf MONDO:0000001 ! disease\n"
    )
    genes = parse_mondo_obo(obo)["MONDO:0000208"]["causal_genes"]
    assert genes == [("HGNC:1", "ONLYDEF"), ("HGNC:11771", "TGFBI"), ("HGNC:28403", "TRMT10A")]


@pytest.mark.parametrize("mode", ["compact", "standard", "full"])
def test_get_disease_serves_causal_genes(service: MondoService, mode: str) -> None:
    assert service.get_disease(SGS, response_mode=mode)["causal_genes"] == [SKI]


def test_minimal_keeps_gene_identifiers(service: MondoService) -> None:
    genes = service.get_disease(SGS, response_mode="minimal")["causal_genes"]
    assert genes == [{"hgnc_id": "HGNC:10896", "symbol": "SKI"}]


def test_resolve_disease_serves_causal_genes(service: MondoService) -> None:
    assert service.resolve_disease("Shprintzen-Goldberg syndrome")["causal_genes"] == [SKI]


@pytest.mark.parametrize("mode", ["minimal", "compact", "standard", "full"])
def test_no_gene_disease_returns_empty_list(service: MondoService, mode: str) -> None:
    # [] = "Mondo asserts no germline causal gene", distinct from the field being absent.
    assert service.get_disease("MONDO:0005012", response_mode=mode)["causal_genes"] == []
    assert service.resolve_disease("MONDO:0005012", response_mode=mode)["causal_genes"] == []


@pytest.mark.parametrize("term", ["MONDO:0017310", "MONDO:0015159"])
def test_umbrella_term_lists_descendant_genes(service: MondoService, term: str) -> None:
    # Issue #136: an umbrella's genes sit on its children; list them, marked by child.
    rolled = [{**SKI, "from_descendant": SGS}]
    assert service.get_disease(term)["causal_genes"] == rolled
    assert service.resolve_disease(term)["causal_genes"] == rolled
    minimal = service.get_disease(term, response_mode="minimal")["causal_genes"]
    assert minimal == [{"hgnc_id": "HGNC:10896", "symbol": "SKI", "from_descendant": SGS}]


def test_umbrella_over_the_cap_stays_empty(
    service: MondoService, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A broad grouping is not a gene list: above the cap, [] + the absence note path.
    monkeypatch.setattr("mondo_link.services.mondo_service.DESCENDANT_GENE_CAP", 0)
    assert service.get_disease("MONDO:0017310")["causal_genes"] == []


def test_schema3_data_without_table_omits_field(built_db: Path, tmp_path: Path) -> None:
    old = tmp_path / "schema3.sqlite"
    shutil.copy(built_db, old)
    with sqlite3.connect(old) as conn:
        conn.execute("DROP TABLE causal_gene")
    repo = MondoRepository(old)
    try:
        svc = MondoService(repo)
        assert "causal_genes" not in svc.get_disease(SGS, response_mode="full")
        assert "causal_genes" not in svc.resolve_disease(SGS)
    finally:
        repo.close()


def test_next_commands_chain_to_hgnc(service: MondoService) -> None:
    step = {"tool": "hgnc_resolve_symbol", "arguments": {"query": "SKI"}}
    assert step in nc.after_get_disease(service.get_disease(SGS))
    assert step in nc.after_resolve_disease(service.resolve_disease(SGS))


def test_fleet_tool_targets_exist() -> None:
    # Guard: a cross-server step names the router-namespaced hgnc-link tool
    # (`resolve_symbol(query)` behind namespace `hgnc`) and only its real arguments.
    steps = nc.after_get_disease({"mondo_id": SGS, "causal_genes": [SKI]})
    fleet = [s for s in steps if s["tool"] in nc.FLEET_TOOLS]
    assert fleet
    for s in fleet:
        assert set(s["arguments"]) <= nc.FLEET_TOOLS[s["tool"]]
    # hpo-link, gencc-link, clingen-link (issues #134, #140).
    fleet_surface = {
        "hgnc_resolve_symbol": frozenset({"query"}),
        "hpo_get_genes_for_disease": frozenset({"disease_id"}),
        "gencc_get_disease_curations": frozenset({"disease"}),
        "clingen_search_validity": frozenset({"mondo"}),
    }
    assert fleet_surface == nc.FLEET_TOOLS
    for s in nc.incomplete_gene_steps("MONDO:0019172"):
        assert s["tool"] in nc.FLEET_TOOLS
        assert set(s["arguments"]) <= nc.FLEET_TOOLS[s["tool"]]


def _hpo_ids(payload: dict[str, Any]) -> list[str]:
    steps = payload["_meta"].get("next_commands") or []
    return [s["arguments"]["disease_id"] for s in steps if s["tool"].startswith("hpo_")]


@pytest.mark.parametrize(("tool", "arg"), [("resolve_disease", "query"), ("get_disease", "term")])
@pytest.mark.parametrize(
    ("term", "ids"),
    [
        ("MONDO:0005012", ["OMIM:155600"]),  # the loose OMIM:155601 xref is never chained
    ],
)
async def test_no_gene_term_says_so_and_chains_to_gene_lookup(
    facade: Any, structured: Any, tool: str, arg: str, term: str, ids: list[str]
) -> None:
    # Issue #134: [] must not read as "no gene known".
    payload = structured(await facade.call_tool(tool, {arg: term}))
    assert payload["result"]["causal_genes"] == []
    assert payload["result"]["absence_note"] == nc.NO_GENE_NOTE_WITH_STEP
    assert _hpo_ids(payload) == ids


@pytest.mark.parametrize(
    ("term", "ids"),
    [
        ("MONDO:0015159", ["OMIM:900001", "OMIM:900002", "ORPHA:900003"]),  # OMIM before ORPHA
        ("MONDO:0017310", ["ORPHA:284993"]),  # no OMIM mapping: the equivalent ORPHA id
    ],
)
def test_gene_lookup_ids_order(service: MondoService, term: str, ids: list[str]) -> None:
    assert service.gene_lookup_ids(term) == ids
    assert [s["arguments"]["disease_id"] for s in nc.no_gene_steps(ids)] == ids[:2]  # cap 2


async def test_umbrella_with_descendant_genes_has_no_absence_note(
    facade: Any, structured: Any
) -> None:
    payload = structured(await facade.call_tool("resolve_disease", {"query": "MONDO:0017310"}))
    assert payload["result"]["causal_genes"][0]["from_descendant"] == SGS
    assert "absence_note" not in payload["result"]
    assert {"tool": "hgnc_resolve_symbol", "arguments": {"query": "SKI"}} in payload["_meta"][
        "next_commands"
    ]


async def test_no_gene_term_without_mapping_has_note_only(facade: Any, structured: Any) -> None:
    payload = structured(await facade.call_tool("get_disease", {"term": "MONDO:0000003"}))
    assert payload["result"]["causal_genes"] == []
    assert payload["result"]["absence_note"] == nc.NO_GENE_NOTE  # names no lookup it cannot offer
    assert _hpo_ids(payload) == []


async def test_minimal_mode_has_no_absence_note(facade: Any, structured: Any) -> None:
    args = {"term": "MONDO:0005012", "response_mode": "minimal"}
    payload = structured(await facade.call_tool("get_disease", args))
    assert payload["result"]["causal_genes"] == []
    assert "absence_note" not in payload["result"]


async def test_obsolete_term_gets_no_note_or_gene_step(facade: Any, structured: Any) -> None:
    payload = structured(await facade.call_tool("resolve_disease", {"query": "OMIM:900009"}))
    assert (payload["result"]["mondo_id"], payload["result"]["obsolete"]) == ("MONDO:0099999", True)
    assert "absence_note" not in payload["result"]
    assert _hpo_ids(payload) == []
    # A `fields` projection drops the record's own `obsolete` flag; still no note or step.
    args = {"term": "OMIM:900009", "fields": ["causal_genes"]}
    sparse = structured(await facade.call_tool("get_disease", args))
    assert "absence_note" not in sparse["result"]
    assert _hpo_ids(sparse) == []


async def test_term_with_genes_has_no_absence_note(facade: Any, structured: Any) -> None:
    payload = structured(await facade.call_tool("resolve_disease", {"query": SGS}))
    assert payload["result"]["causal_genes"]
    assert "absence_note" not in payload["result"]
    assert _hpo_ids(payload) == []


@pytest.mark.parametrize(
    ("tool", "arg"), [("resolve_disease_batch", "queries"), ("get_disease_batch", "terms")]
)
async def test_batch_carries_one_top_level_absence_note(
    facade: Any, structured: Any, tool: str, arg: str
) -> None:
    payload = structured(await facade.call_tool(tool, {arg: [SGS, "MONDO:0000003", "nope zz"]}))
    assert payload["absence_note"] == nc.NO_GENE_NOTE_BATCH
    assert all("absence_note" not in row for row in payload["results"])
    with_genes = structured(await facade.call_tool(tool, {arg: [SGS, "nope zz"]}))
    assert "absence_note" not in with_genes
    minimal = {arg: ["MONDO:0000003"], "response_mode": "minimal"}
    assert "absence_note" not in structured(await facade.call_tool(tool, minimal))


@pytest.mark.parametrize(
    ("tool", "arg"), [("resolve_disease_batch", "queries"), ("get_disease_batch", "terms")]
)
async def test_batch_carries_one_top_level_incomplete_gene_note(
    facade: Any, structured: Any, tool: str, arg: str
) -> None:
    payload = structured(await facade.call_tool(tool, {arg: [SGS, "MONDO:0017310", "nope zz"]}))
    assert payload["causal_genes_note"] == nc.INCOMPLETE_GENE_NOTE_BATCH
    assert all("causal_genes_note" not in row for row in payload["results"])
    assert payload["results"][1]["causal_genes_incomplete"] is True
    assert "causal_genes_incomplete" not in payload["results"][0]
    direct_only = structured(await facade.call_tool(tool, {arg: [SGS, "nope zz"]}))
    assert "causal_genes_note" not in direct_only
    minimal = structured(
        await facade.call_tool(tool, {arg: ["MONDO:0017310"], "response_mode": "minimal"})
    )
    assert "causal_genes_note" not in minimal
    assert minimal["results"][0]["causal_genes_incomplete"] is True


# Regression fixture for issue #140: Mondo 2026-11-03 carries germline gene axioms on
# aniridia 2 (ELP4) and aniridia 3 (TRIM44), but NONE on aniridia 1 (OMIM:106210, PAX6).
_ANIRIDIA_OBO = """\
format-version: 1.2
data-version: mondo/releases/2026-11-03/mondo.owl

[Term]
id: MONDO:0000001
name: disease or disorder

[Term]
id: MONDO:0019172
name: aniridia
is_a: MONDO:0000001 ! disease or disorder

[Term]
id: MONDO:0007119
name: isolated aniridia
xref: Orphanet:250923 {source="MONDO:equivalentTo"}
is_a: MONDO:0019172 ! aniridia

[Term]
id: MONDO:0024507
name: aniridia 1
xref: OMIM:106210 {source="MONDO:equivalentTo"}
is_a: MONDO:0007119 ! isolated aniridia

[Term]
id: MONDO:0014937
name: aniridia 2
xref: OMIM:617141 {source="MONDO:equivalentTo"}
is_a: MONDO:0007119 ! isolated aniridia
relationship: has_material_basis_in_germline_mutation_in http://identifiers.org/hgnc/1171 {source="OMIM:617141"} ! ELP4

[Term]
id: MONDO:0014938
name: aniridia 3
xref: OMIM:617142 {source="MONDO:equivalentTo"}
is_a: MONDO:0007119 ! isolated aniridia
relationship: has_material_basis_in_germline_mutation_in http://identifiers.org/hgnc/19016 {source="OMIM:617142"} ! TRIM44
"""


@pytest.fixture
def aniridia_facade(tmp_path: Path) -> Any:
    from mondo_link.config import ServerSettings
    from mondo_link.ingest import builder
    from mondo_link.mcp.facade import create_mondo_mcp
    from mondo_link.mcp.service_adapters import set_mondo_service

    obo_path = tmp_path / "aniridia.obo"
    obo_path.write_text(_ANIRIDIA_OBO, encoding="utf-8")
    cfg = ServerSettings()
    cfg.data.data_dir = tmp_path / "data"
    cfg.data.db_filename = "mondo.sqlite"
    builder.build_database(cfg, paths={"obo": obo_path, "sssom": None}, validators={})
    repo = MondoRepository(cfg.data.db_path)
    set_mondo_service(MondoService(repo))
    try:
        yield create_mondo_mcp()
    finally:
        set_mondo_service(None)
        repo.close()


@pytest.mark.parametrize(("tool", "arg"), [("resolve_disease", "query"), ("get_disease", "term")])
async def test_aniridia_flags_incomplete_rolled_up_genes_and_suggests_second_source(
    aniridia_facade: Any, structured: Any, tool: str, arg: str
) -> None:
    # Issue #140: Mondo has no gene axiom on aniridia 1 (PAX6), so rolling up
    # aniridia returns only ELP4 and TRIM44; the response must explicitly flag
    # incompleteness and suggest GenCC + ClinGen in next_commands.
    payload = structured(await aniridia_facade.call_tool(tool, {arg: "aniridia"}))
    res = payload["result"]
    assert res["mondo_id"] == "MONDO:0019172"
    assert [g["symbol"] for g in res["causal_genes"]] == ["ELP4", "TRIM44"]
    assert res["causal_genes_incomplete"] is True
    assert res["causal_genes_note"] == nc.INCOMPLETE_GENE_NOTE
    assert "absence_note" not in res
    steps = payload["_meta"]["next_commands"]
    assert {
        "tool": "gencc_get_disease_curations",
        "arguments": {"disease": "MONDO:0019172"},
    } in steps
    assert {"tool": "clingen_search_validity", "arguments": {"mondo": "MONDO:0019172"}} in steps


async def test_aniridia_1_empty_genes_and_aniridia_2_direct_gene(
    aniridia_facade: Any, structured: Any
) -> None:
    an1 = structured(await aniridia_facade.call_tool("resolve_disease", {"query": "aniridia 1"}))
    assert an1["result"]["mondo_id"] == "MONDO:0024507"
    assert an1["result"]["causal_genes"] == []
    assert "causal_genes_incomplete" not in an1["result"]
    assert "causal_genes_note" not in an1["result"]
    assert an1["result"]["absence_note"] == nc.NO_GENE_NOTE_WITH_STEP
    assert _hpo_ids(an1) == ["OMIM:106210"]

    an2 = structured(await aniridia_facade.call_tool("resolve_disease", {"query": "aniridia 2"}))
    assert an2["result"]["mondo_id"] == "MONDO:0014937"
    assert [g["symbol"] for g in an2["result"]["causal_genes"]] == ["ELP4"]
    assert "causal_genes_incomplete" not in an2["result"]
    assert "causal_genes_note" not in an2["result"]
    assert all(
        s["tool"] not in ("gencc_get_disease_curations", "clingen_search_validity")
        for s in an2["_meta"]["next_commands"]
    )


async def test_aniridia_minimal_keeps_incomplete_flag_without_note_and_sparse_omits_it(
    aniridia_facade: Any, structured: Any
) -> None:
    for tool, arg in (("resolve_disease", "query"), ("get_disease", "term")):
        minimal = structured(
            await aniridia_facade.call_tool(tool, {arg: "aniridia", "response_mode": "minimal"})
        )
        assert minimal["result"]["causal_genes_incomplete"] is True
        assert "causal_genes_note" not in minimal["result"]

    sparse = structured(
        await aniridia_facade.call_tool("get_disease", {"term": "aniridia", "fields": ["parents"]})
    )
    assert "causal_genes" not in sparse["result"]
    assert "causal_genes_incomplete" not in sparse["result"]
    assert "causal_genes_note" not in sparse["result"]
    assert all(
        s["tool"] not in ("gencc_get_disease_curations", "clingen_search_validity")
        for s in sparse["_meta"]["next_commands"]
    )
