# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

PTIT course project: a Vietnamese legal QA assistant (GraphRAG) for cybersecurity law in banking. Scope, experiments and acceptance targets are in `LegalRAG_Requirement.md`. The `Project_*` files are the lecturer's templates used by `tools/build.ps1`; do not edit them.

Only law ingestion (`src/legalrag/ingest`) is built so far. Planned and not yet present: chunking, embeddings, Neo4j retrieval, guardrails, FastAPI + React, MLflow/Docker/CI. The LLM runs locally in LM Studio; see Local LLM below.

## Working rules

- Reply to the user in Vietnamese; code comments, warnings and test names are in Vietnamese too.
- Keep all scripts and intermediate files inside this folder, not in a temp/scratchpad directory. `tools/build/` is git-ignored and disposable.
- Never silently change legal wording. Suspected errors in source files are reported in `data/processed/can_duyet.md` for a human to decide.

## Commands

Windows, PowerShell 5.1. Use Python 3.12 through `.venv`; plain `py` is 3.15 on the main machine.

```powershell
# Set up
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r tools\requirements.txt -e ".[dev]"

# Rebuild data/processed/ from the law files
.venv\Scripts\python.exe -m legalrag.ingest

# Tests (they parse the real files in data/, not the generated JSON)
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe -m pytest tests/test_ingest.py::test_dieu_bi_bai_bo

# Inspect a new law .docx before adding it
.venv\Scripts\python.exe tools\check_raw.py data\raw\<file>.docx

# Check the local LLM on real articles (LM Studio server must be running)
.venv\Scripts\python.exe tools\check_llm.py

# Rebuild the Word/Excel plan drafts into tools\build (needs Word and Excel)
powershell -ExecutionPolicy Bypass -File .\tools\build.ps1
```

`build.ps1 -Publish` overwrites the two `LegalRAG_*` Office files, including manual edits. Check with the user first.

No linter is configured.

## Local LLM

LM Studio serves `qwen3.5-2b` (`unsloth/Qwen3.5-2B-GGUF`, Q4_K_M) at `http://localhost:1234/v1`. All settings live in `config/llm.json`; read them from there rather than hardcoding. If nothing answers on port 1234, run `& "$env:USERPROFILE\.lmstudio\bin\lms.exe" server start --port 1234` (`lms ps` shows whether the model is loaded).

- Send `"reasoning_effort": "none"` (in `extra_body`) with every request. Otherwise the model spends the whole token budget on reasoning and returns an empty answer.
- `context_length` in the file records how the model is loaded in LM Studio (8192); it does not set it. Prompt and answer together must fit.
- The model finds the right facts but gets citations wrong (e.g. "khoản 11, mục d" for khoản 11). Build citations in code from node IDs with `versions.citation()`, never from model output.
- The machine has 8 GB RAM and a GTX 1050 3 GB.

## Ingestion architecture

`data/raw/*.docx` + `config/documents.json` → `parser.py` (tree) → `versions.py` (dates, amendments) → `__main__.py` (`data/processed/<doc>.json`, `can_duyet.md`). Everything in `data/processed/` is generated.

**Tree.** Nodes are Chương > Mục > Điều > Khoản > Điểm > Tiết, plus Phụ lục > Mẫu, held as a flat list in document order (parents before children). Every line of the source file belongs to exactly one node or to `Parsed.skipped` (header, signature); a test enforces this, so parser changes must not drop text. A numbered line only opens a new khoản/điểm/tiết if it continues its siblings' sequence; otherwise it is kept as text and a warning is logged.

**IDs.** `luat-116-2025/d15/k4/e` = Luật 116/2025, Điều 15, khoản 4, điểm e. Điều IDs omit the Chương/Mục. `đ` is a distinct letter from `d`. A version created by an amendment gets a suffix: `tt-50-2024/d8/k4@2026-03-01`.

**Effective dates.** `valid_from` is inclusive, `valid_to` exclusive. Both are inherited from the parent and can be overridden per node in `documents.json`. They are entered by hand from the law text, not parsed from it. Retrieval must filter with `in_force(node, date)`; `render(nodes, id, date)` does this. A node can be never in force (`valid_to <= valid_from`).

**Amendments.** A document with `"amends"` (TT 77/2025 → TT 50/2024) has its quoted “...” blocks kept whole in its own tree, then `amend()` re-parses them, inserts the new versions into the base document's node list and closes the old ones. Both versions coexist there, so never read a document's nodes without a date. The amending document's own nodes repeat the same text, so indexing them alongside the base creates duplicates.

**Normative flag.** `normative: false` marks blank-form appendices, which must not be cited as legal basis. Their content can contain "Điều 1, 2, 3" lines that are not articles of the law.

**Adding a document.** Put it in `data/raw/` as `.docx`, add an entry to `documents.json` with its article count, run ingest, then review `can_duyet.md`.

## Open legal questions

- Điểm c khoản 5 Điều 11 TT 50/2024: deferred to 01/07/2026 by TT 50, but amended by TT 77 from 01/03/2026. Currently treated as in force from 01/03/2026; unconfirmed.
- TT 77 Điều 3 and Điều 10 apply from 01/07/2026, or 01/10/2026 for institutions serving only organisations. The data uses 01/07/2026 and records the exception in `note`.
