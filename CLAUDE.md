# CLAUDE.md: Viśvarūpa agent guide

Viśvarūpa is an open-source, federated knowledge graph of classical Indian texts. Each tradition is a self-contained **Tradition Pack** (`packs/<slug>/`). Packs are joined only through `bridges/` and rendered by one fast static web app (`web/`, Phase 2).

This file is for you, the AI coding agent (Claude Code, Cursor, Codex, OpenCode; `AGENTS.md` points here), and for the human driving you. Read it fully before touching anything. Design rationale is in `docs/ARCHITECTURE.md`; evidence is in `docs/REPO_AUDIT.md`.

**Status:** Phase 1 is built.
- Contract, gates, compiler and the four adapters are working.
- Both epics are fetched, staged, aligned and tagged.
- Extraction workqueues are ready.

**Since built:** `promote`, `expand-itihasa`, `new-pack`, the bridge validator and the `web/` explorer (Phases 2–6); the
Navaratna (Phase 9): nine Sacred Texts, with `new-text`, `queue` and `promote` working for any text pack.

## 0. Locked decisions

- **Licence:** code is **MIT** (`LICENSE`); graph data is **CC BY 4.0** (`DATA_LICENSE.md`). Each source text keeps its own licence (see `manifest.sources[]`).
- **Ownership:** the owner holds the rights to GitaGraph, Upasarathi, VedaGraph, Trikakosh, RamayanaGraph and KumoKG. Their code and logic may be ported into this repo under MIT.
- **No external LLM APIs in the pipeline.** Extraction runs **inside coding agents**, using local chunked workqueues and subagents. Never add API clients, API keys or batch-API scripts to `pipeline/`.
  - **One exception:** the web Scholar (`web/src/views/Scholar.tsx`) is a reader-side, bring-your-own-key tool. A visitor's Groq or OpenRouter key stays in their browser's localStorage and is never proxied, stored or committed. It never writes to packs.
- **The BORI CE e-text is © BORI.** It lives only in gitignored `data/raw/` and `workqueue/`. Packs ship verse addresses, short quotes and public-domain Indian English (Ganguli, Dutt).

## 1. Non-negotiable rules

1. **Stay inside this repo.**
   - Everything outside the repo root is **read-only**, including the sibling projects on `D:\`.
   - Adapters read those projects in place; they never write to them.
2. **Provenance or it doesn't ship.**
   - Every stored edge needs `prov[]` with at least one valid **locus** present in the corpus spine (gate G5).
   - Never invent or "approximate" a locus.
3. **Authentic Indian sources only.**
   - Sanskrit primary text.
   - English glosses only from Indian public-domain translators (K.M. Ganguli, M.N. Dutt, Swami Vivekananda, Swami Swarupananda).
   - **Amended (Phase 11):** where no public-domain Indian translation can be aligned verse by verse, a **study rendering**
     may be shown: English written from the committed Sanskrit by an in-agent subagent through the gloss workqueue
     (`visvarupa gloss …`), labelled *"Study rendering · Viśvarūpa (CC BY 4.0)"*, `status: review`. It sits beside a
     public-domain translation, never replaces one (the translator wins on every verse it covers), and it is never
     presented as a translator's work.
   - Western translations (Griffith, van Buitenen, Goldman, Hume, Whitney…) are rejected by gate G10.
4. **Never retype scripture.**
   - Sanskrit, IAST and Devanāgarī come from fetched sources through deterministic transliteration.
   - Quotes must be verbatim. Gate G6 and `queue complete` verify them.
5. **Deterministic first.** Structure, speakers, aliases, mentions, alignments and triggers are produced by code. An LLM is used only through a workqueue: extraction (§5) or study renderings (`visvarupa gloss build|status|claim|complete|promote <pack>`, spec `workqueue/GLOSS_SPEC.md`).
6. **Never read raw corpora into your context.**
   - Don't `cat` files in `data/raw/`, `data/staged/` or `workqueue/*/batches/` in the main session.
   - **Report numbers only from CLI output.**
7. **No hairballs.** Respect the compile budgets (gate G9). Verses, lemmas, segments and assertions are never drawn as graph dots.
   - Since Phase 4, *entity* graphs may show a whole pack: the 2D studio canvas and the 3D Observatory.
   - They do so only with layouts computed at compile time (`fullgraph.json`, `universe-3d.json`), zoom-adaptive labels and on-demand rendering.
   - The browser never runs a force simulation.
   - `three` is reachable only through dynamic `import()` from `web/src/views/observatory/`.
8. **Ambiguity is never silently merged.** Shared aliases must be flagged `ambiguous: true` (G7). The tagger resolves them only by:
   - discourse context (vocative → addressee);
   - curated priors (marked `prior`);
   - an agent's explicit choice in a batch.
9. **Licences are data.** `redistribute: false` means no passages committed (G10).

## 2. Setup (Windows-first)

```powershell
winget install astral-sh.uv; uv python install 3.12; uv sync
$env:PYTHONUTF8 = "1"            # EVERY shell (cp1252 consoles crash on IAST)
uv run pytest -q                 # 60 tests, no network
```

- **`python -I` ignores `PYTHONUTF8`.** Use `python -I -X utf8`.
- Always pass `encoding="utf-8"` when opening files. Files are NFC with LF line endings (`.gitattributes`).
- **Don't write regexes or escapes through shell heredocs.** Edit `.py` files with the editor tool; a heredoc once turned `\b` into a literal backspace.
- No Docker, no Neo4j and no paid service is needed. Node and pnpm are needed only for `web/`.

## 3. Repo map

| Path | What |
| --- | --- |
| `packs/<slug>/` | Pack **source**: `manifest.json`, `ontology.json`, `corpus/<corpus>.structure.json` (spine), `corpus/<corpus>/*.jsonl` (passages, if licence allows), `nodes/*.jsonl`, `edges/*.jsonl`, `alias_registry.json`, `segments.jsonl`, `TODO_REPAIR.json`, `QUARANTINE.json` |
| `bridges/align/*.tsv` | deterministic alignment tables (CE↔Ganguli, Gītā↔Bhīṣma, vulgate↔Baroda CE, Dutt↔sarga) |
| `bridges/textual/*.jsonl` | cross-pack bridge records (e.g. Rāmopākhyāna RETELLS); `resonances.jsonl` = curated verse ↔ verse **doctrinal resonances** (`RESONATES_WITH`, `relation: doctrinal_resonance`, status review; `build-bridges` refuses any whose endpoint is not a spine verse or whose probe words are not verbatim in its committed verse) |
| `pipeline/visvarupa/` | `contract` · `ids` · `translit` · `gates` · `compile` · `adapters/` · `itihasa/` (fetch, stage, align, tag, workqueue, seed_aliases) |
| `schemas/` | generated by `visvarupa schemas`; never edit by hand |
| `audit/` | `decisions.jsonl` (researched interpretation decisions: split · kind · alias-scope · hub-exclude · note, each with loci + why) and `conflicts-baseline.json` (`visvarupa conflicts --write-baseline`); see `audit/README.md` |
| `workqueue/` | `EXTRACTION_SPEC.md`, `claims.schema.json` (committed); `<epic>/` batches, out, state (**gitignored**) |
| `data/` | `raw/`, `staged/itihasa.duckdb` (**gitignored**) |

Pack ids are short (`gita`, `upan`, `veda`, `trika`, `mbh`, `ram`); folder slugs are long (`bhagavad-gita`…).
- **Entity ids** are `<pack>:<kind>/<slug>`.
- **Loci** are `<corpus>:<path>` and always end in a numeric verse: `mbh:6.24.47`, `vr:2.64.53`, `vr-ce:2.58.1`, `bg:2.47`, `rv:1.164.20`, `up:katha.1.2.19`, `ks:ss.1.1`.

## 4. Commands (all implemented unless marked)

```powershell
uv run visvarupa validate packs                 # G0–G10 on every pack; exit 0 clean · 1 errors · 2 review items
uv run visvarupa validate packs/<slug> --human  # readable report;  --staged grounds quotes against DuckDB
uv run visvarupa build packs --out build/packs  # compile lazy web shards + budget report
uv run visvarupa stats packs                    # counts (use these; never hand-type numbers)
uv run visvarupa adapt gitagraph|upasarathi|vedagraph|trikakosh   # read-only importers → packs/
uv run visvarupa fetch [source…]                # data/raw/<src>/ + FETCH.json (sha256); resumable
uv run visvarupa stage [mbh vr]                 # DuckDB + spines (packs/mahabharata|ramayana/corpus/)
uv run visvarupa align                          # bridges/align/*.tsv + spine sections (Gītā, Rāmopākhyāna)
uv run visvarupa tag [mbh vr]                   # alias registry, mentions, speakers/frames, triggers, pack skeletons
uv run visvarupa queue build|status|claim|complete <epic|pack-slug>   # extraction workqueues (§5); claim --priority causal [--book N | --ids a,b]
uv run visvarupa seed-topology [mahabharata ramayana]       # structural layer: seed nodes + ADDRESSED_TO/NARRATED_BY/CO_OCCURS_WITH
uv run visvarupa promote [mahabharata ramayana | <pack-slug>] # gated outputs → packs (extracted-*), shortcuts, karma_chains.json; text packs also get speakers + rejected tags
uv run visvarupa expand-itihasa [mahabharata ramayana]      # deterministic scale-up (0 LLM tokens): MENTIONS edges, names attested in Sanskrit + aligned PD English, concept lexicon, episodes → expanded-*
uv run visvarupa build-bridges                  # bridges/hubs.json + bridges/links.json (hubs + textual bridges)
uv run visvarupa conflicts [--diff | --write-baseline | --full]   # audit the interpretation layer (audit/README.md); --diff fails on a new hard finding or a rising count
uv run visvarupa validate bridges               # every bridge endpoint resolves to a real node/verse
uv run visvarupa compile                        # packs + bridges + comparator + fullgraph/universe-3d + api-index.json → web/public/data/, llms.txt → web/public/ (budget-enforced)
npm ci; npm test                                # api/ serverless functions (MCP server, OG cards): node --test against the compiled data
uv run visvarupa schemas                        # regenerate schemas/
uv run python pipeline/scripts/process_assets.py   # web/public/images/* (source art, not shipped) → web/public/assets/**.webp
cd web; pnpm dev | pnpm build | pnpm preview     # the Web Explorer (Vite + React; three.js lazy)
uv run visvarupa new-pack <slug> --id <id> --title "<Title>"  # scaffold a new Sacred Text pack that validates from day one
uv run visvarupa new-text <slug> --id <id> --title "<Title>" --from-text <file|url> … [--licence … --redistribute] [--renumber-top] [--gloss <pd-file> …]  # scaffold + ingest + speakers + hub-tag
uv run visvarupa new-text <slug> --refresh       # replay packs/<slug>/ingest.json (keeps every extracted-* file; --retag widens the lexicon)
uv run visvarupa export-gloss | export-passages # PD English glosses / licence-gated Sanskrit (Baroda CE Rāmāyaṇa) → packs/
uv run visvarupa find-parallels                 # verse↔verse parallels found in the Sanskrit → bridges/textual/parallels.jsonl (loci only; needs local corpora)
uv run visvarupa align ram-episodes             # canonical Rāmāyaṇa episodes located in the text → vr spine sections → story nodes
uv run visvarupa fetch-wikisource vedas trika   # Sanskrit Wikisource pages (CC BY-SA 4.0) → data/raw/wikisource/ (title, oldid, sha256); resumable
uv run visvarupa ingest-wikisource vedas trika  # offline: Devanāgarī + IAST for every spine verse that aligns by number AND text; withheld units → TODO_REPAIR.json (re-run after `adapt vedagraph|trikakosh`)
uv run visvarupa gloss swarupananda             # Swami Swarupananda's Gītā (1909, PD) → packs/bhagavad-gita/english/swarupananda-1909/ (verse-aligned overlay)
uv run visvarupa gloss build|status|claim|complete|promote <pack-slug>  # study renderings (workqueue/GLOSS_SPEC.md); build [--loci-file f.json] → claim → one subagent per batch → complete (gate) → promote → packs/<slug>/english/visvarupa-study/
```

**Adding a Sacred Text:** follow [`skills/add-sacred-text/SKILL.md`](skills/add-sacred-text/SKILL.md). One prompt is
enough: *"Use `skills/add-sacred-text/SKILL.md` to add [Text Name] to Viśvarūpa, bridge it into the existing Sacred
Texts, validate all gates, and verify it in the browser."*

## 5. Extraction protocol (in-agent, resumable, no API)

1. `uv run visvarupa queue claim mahabharata --n 4 --agent <name> --priority causal` claims batches in this order:
   - pilot batches;
   - then the batches with curse/boon/vow cues (513 Mahābhārata, 167 Rāmāyaṇa in total);
   - then the rest.

   `queue status <epic>` shows % done per parvan or kāṇḍa.
2. For **each** claimed batch, spawn **one subagent**. It reads only that `batches/<id>.md`, follows `workqueue/EXTRACTION_SPEC.md`, and writes `out/<id>.json`.
3. `uv run visvarupa queue complete mahabharata <id>` gates the result. It checks the schema, that loci are inside the batch, and that every quote is verbatim Sanskrit. Failures become `needs-fix`.
4. State lives in `workqueue/<epic>/state.json`, guarded by a lock file. Re-running `queue build` keeps existing statuses **and the batch files of claimed or done batches**. `complete` snapshots `@handles` to `out/<id>.handles.json`. Stop and resume at any time. **Never run `queue build` while workers are active.**
5. Publish the results:
   - `uv run visvarupa promote <epic>`
   - then `uv run visvarupa expand-itihasa <epic>` (re-run it after every `tag`, which rebuilds the alias registry)
   - then `uv run visvarupa build-bridges`
   - then `uv run visvarupa validate packs bridges`
   - then `uv run visvarupa compile`

   Structural edges (`props.layer = structural`) and extracted edges (`props.layer = causal`) live in separate files (`structural-*`, `extracted-*`, and `expanded-*` from `expand-itihasa`) and never overwrite each other.

## 6. Conventions

- **JSONL:** one record per line, sorted by id, with sorted keys (`util.write_jsonl`), so rebuilds are byte-identical.
- **Edges:**
  - one record per `(s, p, t)`, with loci merged into `prov[]`;
  - `why` is required for editorial and commentary edges;
  - `conf < 0.75` means `status: review`;
  - causal predicates need `props.causal = explicit | implied`, and `implied` is never `auto`.
- **Names:** the IAST label is canonical and IAST labels are unique within a pack. Later-tradition names are aliases with `tradition: "later"`.
- **Python:** 3.12, pydantic v2 (`extra="forbid"`), Typer CLI printing compact JSON to stdout with logs to stderr, ruff, pytest, no network in tests.

## 7. PR checklist

- [ ] `uv run visvarupa validate packs/<slug>` exits 0 or 2. List the review items in the PR.
- [ ] `uv run pytest -q` passes.
- [ ] Every new source has a licence, sha256 and `redistribute` flag, and meets the authenticity rule.
- [ ] No hand-typed counts, no compiled artefacts, and nothing from `data/` or `workqueue/<epic>/` is committed.
- [ ] The pack README states its thesis, scope and known gaps (`TODO_REPAIR.json`).

## 8. When unsure

- **Ontology gap:** add it to `proposals.jsonl`.
- **Ambiguous entity:** keep it separate and flag it `review`.
- **Licence unclear:** set `redistribute: false`.
- **A planned command is missing:** stop and tell the human. Never bypass the gates with ad-hoc scripts.
