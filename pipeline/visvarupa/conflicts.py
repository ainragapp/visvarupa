"""`visvarupa conflicts` – analyse how the packs INTERPRET the sources before the graph is trusted.

The sources (Sanskrit, public-domain English) are fixed; what can be wrong is the interpretation layered on them:
which name a token was matched to, what kind of being a node is, which figures a hub says are one, where an
event is anchored, what a derived label says. This audit reads only committed files (packs/, bridges/), so it
runs anywhere, in CI too, without the local corpora.

Severity:
  hard   a contradiction the graph must never ship (a hub whose members are kin of each other)
  soft   an interpretation that needs a rule, a curated decision or research before it is trusted

`--write-baseline` stores the current findings; `--diff` fails (exit 1) when a hard finding is new, or any
check's count rises above the baseline – so every fix shows as a measured drop and nothing regresses silently.
Unresolved soft findings are the research queue: each is a case with its verses, decided by a curator with a
verse and a reason, and applied through the curated inputs (alias priors, hub keys, ontology proposals),
never by editing generated files.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from itertools import pairwise
from pathlib import Path

from .interpret import OCCURRENCE_PREDICATES, decisions, event_anchor, hub_excluded, in_summary_span
from .translit import has_iast_marks, iast_key, normalize_anusvara
from .util import read_json, read_jsonl, repo_root

EPIC_PACKS = {"mbh", "ram"}  # where one epithet has many bearers
KIN = {"FATHER_OF", "MOTHER_OF", "SIBLING_OF", "SPOUSE_OF", "DIVINE_FATHER_OF", "FOSTER_PARENT_OF"}
_ANUSVARA_BEFORE_STOP = re.compile(r"ṃ[kgcjṭḍtdpb]")
_LOCUS = re.compile(r"^([a-z-]+):(\d+)\.(\d+)\.(\d+)$")

# Epithets that name a lineage, a country or a mother rather than one person (taddhita derivatives). As an
# alias they are ambiguous by rule: they may resolve only through a curated prior with a scope.
DERIVATIVE_EPITHET = re.compile(
    r"^(vaideh|jānak|maithil|pāñcāl|kaunteya|pārth|mādr|gāṅgeya|saumitr|rāghav|bhārat|kaurav|pāṇḍav|vārṣṇeya|"
    r"yādav|dāśārh|kauśik|bhārgav|āṅgiras|vāsiṣṭh|jāmadagny|sauvīr|gāndhār|kaikey|kauśaly)", re.IGNORECASE)

# Sanskrit words whose referent is not a person; a node of kind `person` carrying one of these as its label is
# a kind conflict (each entry: suggested kind, reason). Curated, short, and extended only with a reason.
NOT_A_PERSON = {
    "arghya": ("concept", "the guest-offering of water, a ritual act"),
    "pādya": ("concept", "water for the feet, a ritual act"),
    "kṛmi": ("creature", "worm"),
    "kīṭa": ("creature", "insect"),
    "niṣāda": ("group", "a people"),
    "kāmboja": ("group", "a people"),
    "sādhya": ("group", "a class of gods"),
}
# Words that, as a node label, often name a creature in the epics (Alarka the kṛmi, 12.3.13): flag for review
# when the node is typed person and its first quote sits beside a creature word.
CREATURE_WORDS = ("kṛmi", "kīṭa", "kṛmim", "kṛmiḥ", "kīṭasya")


def _loc(s: str | None):
    m = _LOCUS.match(s or "")
    return (m[1], int(m[2]), int(m[3]), int(m[4])) if m else None


def _load(root: Path):
    nodes: dict[str, dict] = {}
    edges: list[dict] = []
    aliases: dict[str, list] = {}
    for pack in sorted((root / "packs").iterdir()):
        if not (pack / "manifest.json").exists():
            continue
        for f in sorted((pack / "nodes").glob("*.jsonl")):
            for r in read_jsonl(f):
                r["_file"] = f"{pack.name}/nodes/{f.name}"
                nodes[r["id"]] = r
        for f in sorted((pack / "edges").glob("*.jsonl")):
            edges.extend(read_jsonl(f))
        ar = pack / "alias_registry.json"
        if ar.exists():
            for e in read_json(ar).get("entities", []):
                aliases[e["id"]] = e.get("aliases", [])
    return nodes, edges, aliases


def run_conflicts(root: Path | None = None) -> dict:
    root = root or repo_root()
    nodes, edges, aliases = _load(root)
    items: dict[str, list] = defaultdict(list)

    # ---- hubs ------------------------------------------------------------------------------------------
    from .bridges import HUBS, hub_key

    links = read_json(root / "bridges/links.json")["links"]
    hub_mem: dict[str, set] = defaultdict(set)
    for lk in links:
        if lk.get("kind") == "hub":
            hub_mem[lk["t"]].add(lk["s"])
    kin = {(e["s"], e["t"]): e["p"] for e in edges if e["p"] in KIN}
    for h, mem in sorted(hub_mem.items()):
        for a in sorted(mem):
            for b in sorted(mem):
                if (a, b) in kin:
                    items["hard:hub-kin"].append({"hub": h, "a": a, "p": kin[(a, b)], "b": b})
        kinds = Counter(nodes[m]["kind"] for m in mem if m in nodes)
        if len(kinds) > 1:
            items["soft:hub-mixed-kinds"].append({"hub": h, "kinds": dict(kinds)})
    for kind, slug, _label, keys, _mk in HUBS:
        hid = f"canon:{kind}/{slug}"
        exact = {iast_key(k) for k in keys if has_iast_marks(k)}
        folded = {hub_key(k) for k in keys}
        for nid, n in nodes.items():
            if nid in hub_mem.get(hid, ()) or n["kind"] != kind or hub_excluded(hid, nid):
                continue
            lab = n.get("label") or ""
            if exact and hub_key(lab) in folded and iast_key(lab) not in exact:
                items["soft:hub-fold-only"].append({"hub": hid, "node": nid, "label": lab,
                                                    "why": "same name only once vowel length is folded away"})

    # ---- names -----------------------------------------------------------------------------------------
    by_pack_label: dict[tuple, list] = defaultdict(list)
    for nid, n in nodes.items():
        lab = n.get("label") or ""
        if _ANUSVARA_BEFORE_STOP.search(lab):
            items["soft:anusvara-label"].append({"node": nid, "label": lab, "as_written": normalize_anusvara(lab)})
        by_pack_label[(nid.split(":")[0], n["kind"], iast_key(lab))].append(nid)
    for (pid, kind, _k), ids in sorted(by_pack_label.items()):
        if len(ids) > 1:
            items["soft:duplicate-name"].append({"pack": pid, "kind": kind, "nodes": sorted(ids)})
    for nid, als in sorted(aliases.items()):
        if nid.split(":")[0] not in EPIC_PACKS:  # inside one text (the Gītā) Pārtha has one bearer
            continue
        for a in als:
            if DERIVATIVE_EPITHET.match(a.get("a", "")) and not a.get("ambiguous"):
                items["soft:epithet-unscoped"].append({"node": nid, "alias": a["a"],
                                                       "why": "lineage/country/mother epithet resolved without scope"})

    # ---- identity by name --------------------------------------------------------------------------------
    books: dict[str, set] = defaultdict(set)
    for e in edges:
        if e["p"] == "MENTIONS":
            lc = _loc(e["s"])
            if lc:
                books[e["t"]].add(lc[1])
    for nid, n in sorted(nodes.items()):
        if n["kind"] == "person" and (n.get("props") or {}).get("identity") == "by-name" and \
                len(books.get(nid, ())) >= 2:
            items["soft:by-name-multi-book"].append({"node": nid, "label": n.get("label"),
                                                     "books": sorted(books[nid])})

    # ---- kind of being -----------------------------------------------------------------------------------
    for nid, n in sorted(nodes.items()):
        if n["kind"] != "person":
            continue
        key = iast_key(n.get("label") or "")
        hit = next(((w, v) for w, v in NOT_A_PERSON.items() if iast_key(w) == key), None)
        if hit:
            items["soft:kind-not-person"].append({"node": nid, "label": n["label"], "suggest": hit[1][0],
                                                  "why": hit[1][1]})
        quotes = " ".join(p.get("quote") or "" for p in n.get("prov", []))
        if any(w in quotes for w in CREATURE_WORDS):
            items["soft:kind-creature-cue"].append({"node": nid, "label": n["label"], "quote": quotes[:80]})

    # ---- event anchors -------------------------------------------------------------------------------
    # what `compile` will anchor each event at (interpret.event_anchor); flagged only where that is still a
    # summary or a foretelling verse – those need occurrence edges from the extraction workqueue
    occ: dict[str, list[str]] = defaultdict(list)
    foretold: dict[str, set[str]] = defaultdict(set)
    for e in edges:
        if e["p"] in OCCURRENCE_PREDICATES:
            for x in (e["s"], e["t"]):
                if x in nodes and nodes[x]["kind"] == "event":
                    occ[x].extend(p["locus"] for p in e.get("prov", []) if p.get("locus"))
        elif e["p"] in ("FULFILLED_IN", "PROPHECY_ABOUT") and nodes.get(e["t"], {}).get("kind") == "event":
            foretold[e["t"]].update(p["locus"] for p in e.get("prov", []) if p.get("locus"))
    for nid, n in sorted(nodes.items()):
        if n["kind"] != "event":
            continue
        own = (n.get("prov") or [{}])[0].get("locus")
        if not _loc(own):
            continue
        a = event_anchor(own, occ.get(nid, []), foretold.get(nid, set()))
        why = []
        if in_summary_span(a):
            why.append("anchored in a summary span and no occurrence edge to move it")
        if a in foretold.get(nid, set()):
            why.append("anchored at the verse that foretells it and no occurrence edge to move it")
        if why:
            items["soft:event-anchor"].append({"node": nid, "anchored": a, "why": why})
        elif a != own:
            items["info:event-reanchored"].append({"node": nid, "first_mention": own, "anchored": a})

    # ---- derived labels ----------------------------------------------------------------------------------
    upa_books: dict[str, set] = defaultdict(set)
    for f in sorted((root / "packs/mahabharata/gloss/kmg").glob("*.jsonl")):
        for r in read_jsonl(f):
            if r.get("upaparvan"):
                upa_books[r["upaparvan"]].add(int(f.stem))
    for name, bs in sorted(upa_books.items()):
        # a name in two CONSECUTIVE books is a carried-forward label (Book 7's last upaparvan run on through
        # Book 8); the same name in distant books can be real (the Vaivāhika of Books 1 and 4)
        s = sorted(bs)
        if any(b2 == b1 + 1 for b1, b2 in pairwise(s)):
            items["hard:upaparvan-label-leak"].append({"upaparvan": name, "books": s})

    # ---- researched decisions (audit/decisions.jsonl): a finding a decision covers is marked with it ---------
    by_node: dict[str, str] = {}
    by_name: dict[tuple, str] = {}
    by_alias: dict[tuple, str] = {}
    for d in decisions(str(root)):
        tag = f"{d['id']} ({d.get('status')})"
        if d.get("alias"):
            by_alias[(d.get("node"), iast_key(d["alias"]))] = tag
            continue
        for k in ("node", "subject"):
            if d.get(k):
                by_node[d[k]] = tag
        if d.get("name"):
            by_name[(d.get("pack"), iast_key(d["name"]))] = tag
    for lst in items.values():
        for it in lst:
            nid = it.get("node")
            if it.get("alias"):
                dec = by_alias.get((nid, iast_key(it["alias"])))
            else:
                dec = by_node.get(nid) or (by_name.get((nid.split(":")[0], iast_key(it.get("label") or "")))
                                           if nid else None)
            if dec:
                it["decision"] = dec

    summary = {k: len(v) for k, v in sorted(items.items()) if not k.startswith("info:")}
    return {"summary": summary, "hard": sum(v for k, v in summary.items() if k.startswith("hard:")),
            "items": {k: v for k, v in sorted(items.items())}}


def diff(current: dict, baseline: dict) -> dict:
    """New hard findings, and checks whose count rose. Empty `regressions` = no regression."""
    reg = []
    for k, n in current["summary"].items():
        b = baseline.get("summary", {}).get(k, 0)
        if n > b:
            reg.append({"check": k, "baseline": b, "now": n})
    improved = {k: {"baseline": b, "now": current["summary"].get(k, 0)}
                for k, b in baseline.get("summary", {}).items() if current["summary"].get(k, 0) < b}
    return {"regressions": reg, "improved": improved}
