"""The interpretation layer: Sanskrit-aware name keys, curated decisions (split / kind / alias-scope / hub-exclude),
event anchors, the hub kinship check and the `conflicts` audit. Regression cases come from audited errors:

* Vāsudeva (Kṛṣṇa) vs Vasudeva (his father) – one folded key, two people
* Alarka the worm (Mbh 12.3) vs King Alarka (Mbh 14.30) – one name, two beings
* Vaidehī at Mbh 1.90.22 – a "Videha princess" in a genealogy, not Sītā
* Karṇa's death – first mentioned in the curse (8.29.7), happens in 8.67

No network, no corpora: the committed packs and bridges are read where needed."""

from __future__ import annotations

import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


# ---- name keys ------------------------------------------------------------------------------------------
def test_iast_key_distinguishes_vasudeva_from_vasudeva_long():
    from visvarupa.bridges import hub_key
    from visvarupa.translit import iast_key

    assert hub_key("Vāsudeva") == hub_key("Vasudeva")  # the fold may only PROPOSE
    assert iast_key("Vāsudeva") != iast_key("Vasudeva")  # identity is decided on the IAST spelling


def test_normalize_anusvara_homorganic():
    from visvarupa.translit import iast_key, normalize_anusvara

    assert normalize_anusvara("Aṃgada") == "Aṅgada"
    assert normalize_anusvara("Skaṃda") == "Skanda"
    assert normalize_anusvara("Kāṃboja") == "Kāmboja"
    assert normalize_anusvara("Viṃdhya") == "Vindhya"
    assert normalize_anusvara("Saṃnyāsa") == "Saṃnyāsa"  # before a nasal the anusvāra stays
    assert normalize_anusvara("Siṃha") == "Siṃha"
    assert iast_key("Aṃgada") == iast_key("Aṅgada")


def test_canonical_label_meets_seed_spelling():
    from visvarupa.interpret import canonical_label

    assert canonical_label("aṃgada") == "Aṅgada"
    assert canonical_label("alarka") == "Alarka"


# ---- curated decisions ----------------------------------------------------------------------------------
def _decisions(tmp_path: Path, rows: list[dict]) -> str:
    (tmp_path / "audit").mkdir()
    (tmp_path / "audit/decisions.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows),
                                                    encoding="utf-8")
    from visvarupa.interpret import decisions
    decisions.cache_clear()
    return str(tmp_path)


def test_split_sends_each_mention_to_its_figure(tmp_path):
    from visvarupa.interpret import split_target

    root = _decisions(tmp_path, [{
        "id": "d", "type": "split", "status": "decided", "pack": "mbh", "name": "Alarka",
        "into": [{"id": "mbh:person/alarka-rajarshi", "kind": "person", "label": "Alarka",
                  "ranges": [["mbh:14.30.1", "mbh:14.30.31"]]}],
        "default": {"id": "mbh:person/alarka-krmi", "kind": "person", "class": "animal", "label": "Alarka"}}])
    assert split_target("mbh", "Alarka", "mbh:14.30.2", root)["id"] == "mbh:person/alarka-rajarshi"
    assert split_target("mbh", "Alarka", "mbh:12.3.13", root)["id"] == "mbh:person/alarka-krmi"
    assert split_target("mbh", "Arjuna", "mbh:12.3.13", root) is None
    assert split_target("ram", "Alarka", "vr:1.1.1", root) is None


def test_open_decisions_are_not_applied(tmp_path):
    from visvarupa.interpret import curated_kind

    root = _decisions(tmp_path, [{"id": "d", "type": "kind", "status": "open", "pack": "mbh", "name": "Arghya",
                                  "kind": "concept"}])
    assert curated_kind("mbh", "Arghya", root) is None


def test_curated_kind_matches_any_anusvara_spelling(tmp_path):
    from visvarupa.interpret import curated_kind

    root = _decisions(tmp_path, [{"id": "d", "type": "kind", "status": "decided", "pack": "mbh",
                                  "name": "Kāmboja", "kind": "group"}])
    assert curated_kind("mbh", "Kāṃboja", root) == ("group", None)


def test_alias_scope_leaves_vaidehi_unresolved_outside_the_ramopakhyana(tmp_path, monkeypatch):
    _decisions(tmp_path, [{"id": "d", "type": "alias-scope", "status": "decided", "pack": "mbh",
                           "node": "mbh:person/sita", "alias": "Vaidehī",
                           "ranges": [["mbh:3.258.1", "mbh:3.276.13"]]}])
    monkeypatch.chdir(tmp_path)
    (tmp_path / "pyproject.toml").write_text("[project]\nname='sandbox'\n", encoding="utf-8")
    from visvarupa.itihasa.tag import Matcher

    m = Matcher([{"id": "mbh:person/sita", "kind": "person", "label": "Sītā",
                  "aliases": [{"a": "Vaidehī", "t": "epithet"}]}])
    tokens = "vaidehīm upayeme"
    inside = m.apply_scopes(m.match_tokens(tokens), "mbh:3.258.9")
    outside = m.apply_scopes(m.match_tokens(tokens), "mbh:1.90.22")
    hit_in = [x for x in inside if "mbh:person/sita" in x["ids"]]
    hit_out = [x for x in outside if "mbh:person/sita" in x["ids"]]
    assert hit_in and hit_in[0]["status"] == "resolved"
    assert hit_out and hit_out[0]["status"] == "ambiguous" and hit_out[0]["method"] == "alias-scope"
    # the label itself is never scoped
    lab = m.apply_scopes(m.match_tokens("sītām"), "mbh:1.90.22")
    assert [x["status"] for x in lab if "mbh:person/sita" in x["ids"]] == ["resolved"]


# ---- event anchors --------------------------------------------------------------------------------------
def test_event_moves_off_the_curse_that_foretells_it():
    from visvarupa.interpret import event_anchor

    occ = ["mbh:8.67.21", "mbh:8.67.27", "mbh:8.67.28"]
    assert event_anchor("mbh:8.29.7", occ, {"mbh:8.29.7"}) == "mbh:8.67.21"


def test_event_keeps_a_first_telling_that_is_not_a_foretelling():
    from visvarupa.interpret import event_anchor

    # Karṇa's birth told at 1.104 and retold at 3.287: no foretelling link → the first telling stays
    assert event_anchor("mbh:1.104.10", ["mbh:3.287.20"], set()) == "mbh:1.104.10"
    # a foretelling verse whose chapter also narrates the event stays too
    assert event_anchor("mbh:1.104.10", ["mbh:1.104.12"], {"mbh:1.104.10"}) == "mbh:1.104.10"


def test_event_moves_out_of_a_summary_span():
    from visvarupa.interpret import event_anchor, in_summary_span

    assert in_summary_span("vr:1.1.50") and not in_summary_span("vr:3.49.1")
    assert event_anchor("vr:1.1.50", ["vr:3.49.20"], set()) == "vr:3.49.20"


# ---- committed bridges -----------------------------------------------------------------------------------
def test_krishna_hub_does_not_hold_his_father():
    links = json.loads((REPO / "bridges/links.json").read_text(encoding="utf-8"))["links"]
    members = {lk["s"] for lk in links if lk.get("kind") == "hub" and lk["t"] == "canon:person/krishna"}
    assert "mbh:person/krishna" in members and "gita:person/krishna" in members
    assert "mbh:person/vasudeva" not in members


def test_kashi_keeps_its_ramayana_member():
    links = json.loads((REPO / "bridges/links.json").read_text(encoding="utf-8"))["links"]
    members = {lk["s"] for lk in links if lk.get("kind") == "hub" and lk["t"] == "canon:place/kashi"}
    assert "ram:place/kashi" in members


def test_validate_bridges_rejects_a_hub_holding_father_and_son(tmp_path, monkeypatch):
    import shutil

    from visvarupa.bridges import validate_bridges

    b = tmp_path / "bridges"
    shutil.copytree(REPO / "bridges", b)
    doc = json.loads((b / "links.json").read_text(encoding="utf-8"))
    loc = next(lk for lk in doc["links"] if lk["s"] == "mbh:person/krishna" and lk.get("kind") == "hub")["prov"]
    doc["links"].append({"s": "mbh:person/vasudeva", "p": "SAME_AS", "t": "canon:person/krishna", "kind": "hub",
                         "basis": "derived", "status": "approved", "prov": loc, "method": "label-key"})
    (b / "links.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    issues, _ = validate_bridges(b)
    assert any(i["code"] == "hub-kin" and i["severity"] == "error" for i in issues)


# ---- the audit ------------------------------------------------------------------------------------------
def test_conflicts_audit_reports_and_marks_decisions():
    from visvarupa.conflicts import run_conflicts
    from visvarupa.interpret import decisions

    decisions.cache_clear()
    res = run_conflicts(REPO)
    s = res["summary"]
    assert "hard:hub-kin" not in s  # fixed: Vasudeva is out of the Kṛṣṇa hub
    by_name = res["items"]["soft:by-name-multi-book"]
    alarka = next(x for x in by_name if x["node"] == "mbh:person/alarka")
    assert alarka["books"] == [12, 14] and alarka["decision"].startswith("dec-002")
    vaidehi = next(x for x in res["items"]["soft:epithet-unscoped"] if x["alias"] == "Vaidehī")
    assert vaidehi["decision"].startswith("dec-003")


def test_conflicts_diff_flags_regressions():
    from visvarupa.conflicts import diff

    base = {"summary": {"soft:anusvara-label": 10}}
    assert diff({"summary": {"soft:anusvara-label": 9}}, base)["regressions"] == []
    assert diff({"summary": {"soft:anusvara-label": 11}}, base)["regressions"][0]["check"] == "soft:anusvara-label"
    assert diff({"summary": {"hard:hub-kin": 1}}, base)["regressions"][0]["check"] == "hard:hub-kin"
