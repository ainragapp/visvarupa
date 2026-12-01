# audit/: interpretation checks and researched decisions

The sources (Sanskrit, public-domain Indian English) are fixed. What can go wrong is how the pipeline
**interprets** them: which figure a name is matched to, what kind of being a node is, which figures a hub says
are one, where an event is anchored, what a derived label says. This folder holds the two files that keep that
layer honest.

| File | What |
| --- | --- |
| `conflicts-baseline.json` | output of `uv run visvarupa conflicts --write-baseline`: every finding at the last accepted state |
| `decisions.jsonl` | researched decisions, one per line, each with its verses (`loci`), a reason (`why`) and, where used, `research` links |

## The loop

1. `uv run visvarupa conflicts` reads only committed `packs/` and `bridges/`, so it runs anywhere, CI included.
   - `hard:` findings are contradictions that must not ship (a hub whose members are kin of each other, an
     upaparvan name carried into the next book). They fail the command.
   - `soft:` findings need a rule, a decision or research before they are trusted. They are the research queue.
2. A case the rules cannot settle is researched from the Sanskrit context, the aligned Ganguli/Dutt English and
   published scholarship, and written to `decisions.jsonl` with `status: open`.
3. A curator sets `status: decided`. The stages then apply it on their next run:
   - `split` → `expand-itihasa` sends mentions inside the ranges to the decided figure (Alarka the worm, 12.3;
     King Alarka, 14.30)
   - `kind` → `expand-itihasa` uses the decided kind instead of the English-context guess
   - `alias-scope` → `tag` resolves the epithet only inside the ranges (Vaidehī → Sītā in the Rāmopākhyāna only)
   - `hub-exclude` → `build-bridges` never adds that node to that hub (Vasudeva, Kṛṣṇa's father, ≠ Vāsudeva)
   - `note` → read by the extraction workqueue and by curators; no code applies it
   A decision needing a new kind or predicate waits for its proposal in `packs/<slug>/proposals.jsonl`.
4. `uv run visvarupa conflicts --diff` fails when a hard finding is new or any count rises above the baseline,
   so every fix shows as a measured drop and nothing regresses silently. Re-write the baseline when a drop is
   accepted.

Never edit generated `nodes/`, `edges/`, `alias_registry.json` or `bridges/*.json` by hand to fix a finding:
change the rule or record the decision, then rebuild.
