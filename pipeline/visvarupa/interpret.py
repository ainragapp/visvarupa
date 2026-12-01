"""Curated interpretation decisions, applied by the deterministic stages (`expand-itihasa`, `build-bridges`).

The sources are fixed. When a rule cannot settle how a token or a name should be read – two figures with one
name, a being that is not a person, an epithet that names a lineage – the case is researched and DECIDED, with
the verses and the reason, in `audit/decisions.jsonl`. The stages read those decisions; nobody edits generated
packs by hand. A decision whose `status` is `awaiting-ontology` waits for its ontology proposal to be accepted
(packs/<slug>/proposals.jsonl) and is not applied until then.

Decision types used by code:
  split        one name, several figures: mentions inside `ranges` go to that figure's id, the rest to `default`
  kind         a name that is not the kind the English context suggested (arghya is a ritual, not a person)
  hub-exclude  a node that must never join a curated hub, whatever its spelling
  alias-scope  an ambiguous epithet that may resolve to one figure only inside the listed ranges
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from .ids import parse_locus
from .translit import iast_key, normalize_anusvara
from .util import read_jsonl, repo_root

APPLIED = {"decided", "applied"}


@lru_cache(maxsize=4)
def decisions(root: str | None = None) -> tuple[dict, ...]:
    p = Path(root) if root else repo_root()
    f = p / "audit/decisions.jsonl"
    return tuple(read_jsonl(f)) if f.exists() else ()


def active(kind: str, root: str | None = None) -> list[dict]:
    return [d for d in decisions(root) if d.get("type") == kind and d.get("status") in APPLIED]


def canonical_label(stem: str) -> str:
    """The label a discovered name gets: its Sanskrit stem with the anusvāra written as the homorganic nasal
    (Aṃgada → Aṅgada), so it meets the seed node of the same figure instead of minting a twin."""
    s = normalize_anusvara(stem)
    return s[:1].upper() + s[1:]


def _in(locus: str, rng: list[str]) -> bool:
    k = parse_locus(locus).sort_key
    return parse_locus(rng[0]).sort_key <= k <= parse_locus(rng[1]).sort_key


def split_target(pack: str, label: str, locus: str, root: str | None = None) -> dict | None:
    """For a name under a `split` decision: the figure (id, kind, label, class) a mention at `locus` belongs to."""
    key = iast_key(label)
    for d in active("split", root):
        if d.get("pack") != pack or iast_key(d.get("name", "")) != key:
            continue
        for fig in d.get("into", []):
            if any(_in(locus, r) for r in fig.get("ranges", [])):
                return fig
        return d.get("default")
    return None


def curated_kind(pack: str, label: str, root: str | None = None) -> tuple[str, str | None] | None:
    key = iast_key(label)
    for d in active("kind", root):
        if d.get("pack") == pack and iast_key(d.get("name", "")) == key:
            return d["kind"], d.get("class")
    return None


# Spans that MENTION events without narrating them (summaries, tables of contents): an event may be cited there,
# never anchored there. Chapter ranges, inclusive.
NON_ANCHORING = {
    "vr": [((1, 1), (1, 4))],   # Rāmāyaṇa: Nārada's Saṃkṣepa and the frame sargas
    "mbh": [((1, 1), (1, 2))],  # Mahābhārata: Anukramaṇikā and Parvasaṃgraha
}
# edges that place an event where it HAPPENS (not where it is foretold, cursed or summarised)
OCCURRENCE_PREDICATES = {"PARTICIPATES_IN", "KILLS", "OCCURS_AT", "DEFEATS"}


def in_summary_span(locus: str) -> bool:
    L = parse_locus(locus)
    if len(L.path) < 2:
        return False
    try:
        bc = (int(L.path[0]), int(L.path[1]))
    except ValueError:
        return False
    return any(a <= bc <= b for a, b in NON_ANCHORING.get(L.corpus, []))


def event_anchor(own_first: str | None, occurrence_loci: list[str], foretold_at: set[str]) -> str | None:
    """Where an event is anchored. The first mention stays the anchor unless it is a mention, not the telling:
      * it lies in a summary span (Saṃkṣepa, Anukramaṇikā), or
      * it is the verse of a curse / boon / prophecy link that foretells the event (FULFILLED_IN, PROPHECY_ABOUT)
        and none of the event's own occurrence edges sits in that chapter.
    Then the anchor moves to the earliest occurrence verse outside summary spans. Karṇa's death is first mentioned
    in Paraśurāma's curse (8.29.7) but happens in 8.67, where its PARTICIPATES_IN edges stand. A recollection is
    never mistaken for a foretelling: without such a link the first mention is kept."""
    if not own_first:
        return own_first
    occ = sorted((x for x in occurrence_loci if not in_summary_span(x)), key=lambda x: parse_locus(x).sort_key)
    if not occ:
        return own_first
    if in_summary_span(own_first):
        return occ[0]
    ch = tuple(parse_locus(own_first).path[:2])
    if own_first in foretold_at and not any(tuple(parse_locus(x).path[:2]) == ch for x in occ):
        return occ[0]
    return own_first


def hub_excluded(hub: str, node: str, root: str | None = None) -> bool:
    return any(d.get("hub") == hub and d.get("node") == node for d in active("hub-exclude", root))
