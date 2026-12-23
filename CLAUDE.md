# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

PTIT course project: a Vietnamese legal QA assistant (GraphRAG) for cybersecurity law in banking. Scope, experiments and acceptance targets are in `LegalRAG_Requirement.md`. `Kế hoạch dự án.docx` and `Báo cáo dự án.docx` are the lecturer's templates (replaced on 23/12/2026; no Excel WBS any more); do not edit them. See Office files below.

Built so far: law ingestion (`src/legalrag/ingest`), hybrid retrieval (`src/legalrag/retrieval`), cited question answering on the command line (`src/legalrag/qa.py`; quality still below target, see `experiments/README.md`), a local web page (`src/legalrag/web.py`) with a version comparison tab (`src/legalrag/compare.py`), experiments TN1 to TN4 (`experiments/`, results in `experiments/README.md`), an input filter (`src/legalrag/guard.py`), summary and case analysis tabs (`src/legalrag/summary.py`, `src/legalrag/case.py`), a Docker image with CI, MLflow tracking of experiments (`src/legalrag/tracking.py`), and a per-question regression check against real Qwen (`experiments/regression.py`, run by hand; GitHub runners have no model). The team's 100-question test set ran once on 13/12/2026 and was graded on 17/12/2026 by the whole team together, not by two independent graders, so there is no agreement rate to report (`experiments/results/qa_test.xlsx`; official scores in `experiments/README.md`, far below the dev scores). Do not rerun it or tune on it. The team's 20 cases (`data/eval/tinh_huong.xlsx`) also ran once and were graded by the team together, on 17/12/2026 (`experiments/results/case_test.xlsx`, scores in `experiments/README.md`); the same rule applies: no rerun, no tuning on them. The LLM runs locally in LM Studio; see Local LLM below.

`TIEN_DO.md` (Vietnamese, for the team) holds current status, metrics, next tasks with owners, settled decisions and setup. Read it first when resuming; update it in the same commit when a task there is done or a decision is made.

## Working rules

- Reply to the user in Vietnamese; code comments, warnings and test names are in Vietnamese too.
- Keep all scripts and intermediate files inside this folder, not in a temp/scratchpad directory. `tools/build/` is git-ignored and disposable.
- Never silently change legal wording. Suspected errors in source files are reported in `data/processed/can_duyet.md` for a human to decide.

## Commands

Windows, PowerShell 5.1. Use Python 3.12 through `.venv`; plain `py` is 3.15 on the main machine.

```powershell
# Set up
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install torch --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r tools\requirements.txt -e ".[dev,mlflow]"
$env:HF_HOME = "$PWD\models"   # then download the embedding model once
.\.venv\Scripts\python.exe -c "from huggingface_hub import snapshot_download; snapshot_download('bkai-foundation-models/vietnamese-bi-encoder')"

# Rebuild data/processed/ from the law files
.\.venv\Scripts\python.exe -m legalrag.ingest

# Tests (they parse the real files in data/, not the generated JSON)
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pytest tests/test_ingest.py::test_dieu_bi_bai_bo

# Ask a question (needs LM Studio; --date picks the law in force that day, --no-embedding saves memory)
.\.venv\Scripts\python.exe -m legalrag.ask "câu hỏi" --date 2026-12-11

# Web page at http://127.0.0.1:8000 (needs LM Studio; same --no-embedding option)
.\.venv\Scripts\python.exe -m legalrag.web
# Or start everything (LM Studio server, load Qwen after a free-memory check, web, browser); -NoBrowser, -Port
powershell -ExecutionPolicy Bypass -File .\runlegalrag.ps1

# Same page in Docker (keyword search only unless models/ is mounted; LM Studio stays on the host, see docker-compose.yml)
docker compose up --build

# Inspect a new law .docx before adding it
.\.venv\Scripts\python.exe tools\check_raw.py data\raw\<file>.docx

# Check the local LLM on real articles (LM Studio server must be running)
.\.venv\Scripts\python.exe tools\check_llm.py

# Retrieval experiments (embeddings are cached in models/cache; first run takes about 8 minutes)
.\.venv\Scripts\python.exe experiments\tn1_chunking.py
.\.venv\Scripts\python.exe experiments\tn2_embedding.py
.\.venv\Scripts\python.exe experiments\tn3_retrieval.py

# TN4: three ways of prompting Qwen on the same sources (about 25 minutes, needs LM Studio)
.\.venv\Scripts\python.exe experiments\tn4_qwen.py

# Final test set (data/eval/test.xlsx, filled in by the team; create it with tools\test_template.py)
.\.venv\Scripts\python.exe experiments\qa_test.py kiem-tra   # check the sheet, no LM Studio
.\.venv\Scripts\python.exe experiments\qa_test.py chay       # run once, writes experiments\results\qa_test.xlsx for two graders
.\.venv\Scripts\python.exe experiments\qa_test.py tong-hop   # scores against the targets after grading

# Case set (data/eval/tinh_huong.xlsx, created by tools\case_template.py): same three steps for the case analysis tab
.\.venv\Scripts\python.exe experiments\case_test.py kiem-tra

# MLflow: every experiment script also records its CSV there (mlflow.db, git-ignored). Load existing CSVs, then browse
.\.venv\Scripts\python.exe experiments\mlflow_import.py
.\.venv\Scripts\mlflow.exe ui --backend-store-uri sqlite:///mlflow.db     # http://127.0.0.1:5000

# Score question answering end to end (about 10 minutes, needs LM Studio; overwrites experiments\results\qa_dev.csv)
.\.venv\Scripts\python.exe experiments\qa_dev.py

# Regression check after changing prompts, checks or retrieval (needs LM Studio; exit 1 if any dev question got worse)
.\.venv\Scripts\python.exe experiments\regression.py chay               # full dev set vs qa_dev.csv; --so-cau 12 for a quick spread
.\.venv\Scripts\python.exe experiments\regression.py so-sanh A.csv B.csv  # compare two result files, no LM Studio
.\.venv\Scripts\python.exe experiments\regression.py chap-nhan          # make the last full run the new qa_dev.csv
```

No linter is configured. `tracking.record(name)` turns `experiments/results/<name>.csv` into MLflow runs (one per configuration; TN3 and qa_dev are aggregated from per-question rows) and skips a CSV it has already recorded (tag `csv_sha`). The CSVs stay the source of truth in Git; MLflow is optional and experiments still run without it. `.github/workflows/ci.yml` runs pytest on every push (tests use fake chat functions, no LM Studio), then builds the Docker image and checks the page answers inside the container. `LEGALRAG_LLM_URL` overrides `base_url` from `config/llm.json`; Docker sets it to `host.docker.internal`.

## Local LLM

LM Studio serves `qwen3.5-2b` (`unsloth/Qwen3.5-2B-GGUF`, Q4_K_M) at `http://localhost:1234/v1`. All settings live in `config/llm.json`; read them from there rather than hardcoding. If nothing answers on port 1234, run `& "$env:USERPROFILE\.lmstudio\bin\lms.exe" server start --port 1234` (`lms ps` shows whether the model is loaded; if not, `lms load qwen3.5-2b --context-length 3011 --gpu 0.42`).

- The team keeps Qwen3.5-2B because of hardware limits (decided 12/12/2026). Improve retrieval, prompting and checks in code instead of proposing a larger model.
- Send `"reasoning_effort": "none"` (in `extra_body`) with every request. Otherwise the model spends the whole token budget on reasoning and returns an empty answer.
- `runlegalrag.ps1` loads the model with `context_length` (3011) and `gpu_layers`/`model_layers` (10 of 24 layers on the GPU; `lms load --gpu` takes a ratio) from the file; the Python code does not read them. llama.cpp rounds the context up to a multiple of 256, so the model actually holds 3072 tokens and everything sent to it must fit: `qa.Index.search()` enforces `MAX_CONTEXT_WORDS`.
- The model finds the right facts but gets citations wrong (e.g. "khoản 11, mục d" for khoản 11). Build citations in code from node IDs with `versions.citation()`, never from model output.
- The machine has 8 GB RAM and a GTX 1050 3 GB, and often runs out of memory. Check free commit memory before loading the LLM or the embedding model, and ask the user to close apps rather than closing them yourself. Embedding load failure shows as OS error 1455.

## Office files

The three `LegalRAG_*` Office files are generated from scripts, and rerunning overwrites whatever the team typed into them. Write to `tools/build` first and ask the user before replacing the copies in the root.

| File | Script |
|---|---|
| `LegalRAG_Kế hoạch dự án.docx` (plan, due 31/12/2026) | `tools/plan.py` |
| `LegalRAG_Báo cáo dự án.docx` (final report, due 17/01/2027; the template has only cover and contents, the script builds the body) | `tools/report.py` |
| `LegalRAG_Huong dan bao ve.docx` (the team's defense guide) | `tools/guide.py` |
| Defense slides, draft only, in `tools/build` (not in the root) | `tools/slides.py` |

```powershell
.\.venv\Scripts\python.exe tools\plan.py "Kế hoạch dự án.docx" tools\build\ke_hoach.docx
.\.venv\Scripts\python.exe tools\report.py "Báo cáo dự án.docx" tools\build\report.docx
.\.venv\Scripts\python.exe tools\guide.py tools\build\guide.docx
```

After a change, export to PDF (Word COM; no LibreOffice on the machine) and look at the pages. Numbers in the report and guide are typed by hand: update them when `experiments/README.md` changes. When scope changes, keep the plan scripts and `LegalRAG_Requirement.md` in step.

## Ingestion architecture

`data/raw/*.docx` + `config/documents.json` → `parser.py` (tree) → `versions.py` (dates, amendments) → `__main__.py` (`data/processed/<doc>.json`, `can_duyet.md`). Everything in `data/processed/` is generated. Nothing reads it back: search, web and tests all call `ingest.__main__.load()`, which parses the `.docx` files again at startup, so restart the web server after changing data, config or code.

**Tree.** Nodes are Chương > Mục > Điều > Khoản > Điểm > Tiết, plus Phụ lục > Mẫu, held as a flat list in document order (parents before children). Every line of the source file belongs to exactly one node or to `Parsed.skipped` (header, signature); a test enforces this, so parser changes must not drop text. A numbered line only opens a new khoản/điểm/tiết if it continues its siblings' sequence; otherwise it is kept as text and a warning is logged.

**IDs.** `luat-116-2025/d15/k4/e` = Luật 116/2025, Điều 15, khoản 4, điểm e. Điều IDs omit the Chương/Mục. `đ` is a distinct letter from `d`. A version created by an amendment gets a suffix: `tt-50-2024/d8/k4@2026-03-01`.

**Effective dates.** `valid_from` is inclusive, `valid_to` exclusive. Both are inherited from the parent and can be overridden per node in `documents.json`. They are entered by hand from the law text, not parsed from it. Retrieval must filter with `in_force(node, date)`; `render(nodes, id, date)` does this. A node can be never in force (`valid_to <= valid_from`).

**Amendments.** A document with `"amends"` (TT 77/2025 → TT 50/2024) has its quoted “...” blocks kept whole in its own tree, then `amend()` re-parses them, inserts the new versions into the base document's node list and closes the old ones. Both versions coexist there, so never read a document's nodes without a date. The amending document's own nodes repeat the same text, so indexing them alongside the base creates duplicates.

**Normative flag.** `normative: false` marks blank-form appendices, which must not be cited as legal basis. Their content can contain "Điều 1, 2, 3" lines that are not articles of the law.

**Adding a document.** Put it in `data/raw/` as `.docx`, add an entry to `documents.json` with its article count, run ingest, then review `can_duyet.md`.

## Retrieval

`chunking.corpus(cfg, docs, date)` is the single source of what may be indexed: in force on `date`, normative, and without the amending document's duplicated text. Every chunking strategy builds from it. Each `Chunk` counts how many characters of each node it holds, so `covers()` can score any strategy against the same gold node IDs (version suffix stripped).

Current choice: `cau_truc` chunks ranked by BM25 and the bi-encoder fused with `rrf()` (`bm25.py`). New experiments should score through `evaluate.py`.

Compare strategies on `recall@600token` as well as `recall@5`: chunk lengths differ, so equal chunk counts are not equal context.

`embed.py` loads `bkai-foundation-models/vietnamese-bi-encoder` offline from `models/` (git-ignored; see Set up). Text must go through `segment()`. It needs about 1 GB of free memory. `encode_cached()` stores one vector per passage, by content hash, in `models/cache`.

`graph.py` reads cross-references ("khoản 2 Điều 5 Nghị định này") out of the law text with regexes and links khoản to khoản, in memory, for one date. TN3 uses `build()`; the web page uses `cited()` to list the provisions a source refers to. Nothing from the graph is sent to the model. Amending articles (Luật 116 Điều 43) are skipped because their numbers refer to other laws.

`data/eval/dev_hai_buoc.jsonl` (18 questions needing two provisions each; both gold IDs required) was written from the graph's own edges, so it favours GraphRAG. `data/eval/dev.jsonl` is a 40-question draft written by Claude and not yet reviewed by the team. Use it only for development; the 100-question test set must be separate. The test set is in `data/eval/test.xlsx`: questions collected from public legal, bank and news sites, provisions and answers looked up by Claude and then checked against the law by the whole team (team statement, 17/12/2026); never describe it as written without AI. It has citations in words ("Khoản 3 Điều 19 Luật 116/2025"); `eval_set.to_id()` turns them into node IDs and rejects provisions that are missing, not in force on the question's date, forms, or TT 77's amending articles. Run it once at the end and do not tune on it; `chay` refuses to overwrite a graded sheet. Never write or change its questions or answers yourself.

## Question answering

`qa.Index(date)` builds the search index for one date; `ask()` retrieves 5 distinct khoản, sends them to the model as numbered sources, and `parse()` checks the reply without any LLM. The model must reply with `TRÍCH [n]: "verbatim quote"` then `TRẢ LỜI: ...`. `parse()` refuses unless the quote really occurs in source n and every number, named Bộ/Cục/Luật/Điều and "cấp độ N" in the answer is backed by the sources. Article names and full text shown to the user always come from the node tree. `ask()` lets the model rewrite once after a failed check.

Keep that check in code: it is what the 100% citation target rests on. It proves the citation is real, not that the answer follows from it; the 2B model still misreads correct sources. Do not ask the model for several quotes: that was tried and made it worse.

TN4 found no significant difference between answering with source numbers only, quoting without the document/article heading, and the current quote-with-heading prompt; results on 40 questions flip between variants mostly by chance. Numbers-only cannot be verified against the text, so the current prompt stays. Do not switch prompts on differences of a few dev questions.

Score changes with `experiments/regression.py chay` (it reruns `qa_dev.run()` into git-ignored `hoi_quy.csv` and lists each question that got worse or better than `qa_dev.csv`; `regression.compare()` holds the logic) and read the answers, since its content grading is only a regex. Prompt and checks were tuned on these questions, so the scores are optimistic. Record results in `experiments/README.md`.

The law text is shown first and the model's answer below it, labelled as an AI summary. `passages()` picks the lines to show; a shown line always comes with its parent lines (`_excerpt`), because "(ii) tối đa 02 phút" without its "d) Thẻ ma trận OTP" misleads the reader. Model quotes only locate lines and are never displayed.

`ask()` takes the chat function as an argument, so tests run without LM Studio.

## Input filter

`guard.check()` runs at the start of `qa.ask()`, before search and before the model: it masks personal numbers (CCCD, account, card, phone, email) to `[đã che]`, and blocks questions that try to steer the model, ask how to attack, or ask for poems, stories or code. Blocked questions return at once with `Answer.blocked`; the page shows `guard.MESSAGES`. It is rules only, chosen by the team instead of NeMo Guardrails (extra model call per question, English intent model, dependency conflict). Every dev question must pass unchanged (a test enforces this); "jailbreak" is not a trigger because the law uses it for rooted phones. Blocking off-topic questions by similarity to the corpus was measured and rejected: the lowest answerable dev question (0.29) scores below "ly hôn" (0.30).

## Web

`web.py` is a FastAPI app plus one static page without a build step (`static/index.html`); React was dropped because the machine has no Node and little RAM. It listens on 127.0.0.1 only and stores no questions. The page must insert text with `textContent`, never `innerHTML`, and load nothing from the Internet.

`Library` shares one index between dates with no change of law in between. The first question for an older period embeds that period's passages and can take minutes. `create_app(lib, chat)` takes the chat function, so tests run without LM Studio.

## Summaries and case analysis

`summary.article()` writes one sentence per in-force khoản of an Điều, in batches that fit the context; `summary.document()` returns the code-built outline plus a short overview written from the article titles. Every sentence goes through `qa.unsupported()` against its own khoản, and `_misplaced()` rejects a sentence that matches another khoản of the batch better (the 2B model shifts item numbers). A rejected sentence is replaced by the start of the law text, never retried silently.

`case.analyze()` searches like `ask()` and summarises each retrieved khoản with the same checks, giving the model the Điều's lead-in sentence ("Đơn vị phải ... các yêu cầu sau:") so it knows the subject. The model never sees the user's situation: when it did, Qwen 2B assigned duties to the wrong party and took 30 to 75 s. Conditions to clarify are verbatim "Trường hợp/Đối với/khi/nếu" phrases from the law (`case.conditions()`), minus those the situation already states; model-written questions were generic. The page says the system does not decide which provision applies. Both take 10 to 40 s and use `guard.check()` like questions do.

## Comparing versions

The page compares two documents of the store, chosen freely: `compare.between(cfg, docs, a, b)` returns `sua_doi` when one amends the other (TT 50 before and after TT 77: `amendment()` diffs the base from the day before the amender takes effect to the last date any of its parts starts, and keeps only changes whose `by` names the amender, counting the rest as `other`) and otherwise `ghep` (`pairs()` plus `unmatched()`, the older document as old side, each document read on `_day()`: today if in force, else its last or first day). An amending document with any third document is refused. `compare.diff(cfg, docs, doc, old, new)` lists each Điều, khoản and Phụ lục whose in-force text differs between two dates, with a word diff and the amending provision (`amended_from`/`amended_by`), or `SCHEDULED` when a provision of the same document simply starts to apply. It needs no LLM. A khoản is compared with its in-force điểm, an Điều with khoản only by its own lines. Amending documents (TT 77) cannot be compared on their own: compare the base. `compare.pairs()` matches articles of two different documents by title only, with a word diff of the article bodies (heading line dropped, since numbers differ); the page labels it a suggestion. The web page links `/#so-sanh-tt77` and `/#so-sanh-luat` run these examples directly.

## Open legal questions

- Settled 13/12/2026 by the team: điểm c khoản 5 Điều 11 TT 50/2024 (as amended by TT 77 Điều 7 khoản 1) applies from 01/07/2026, TT 50's own schedule, not from TT 77's 01/03/2026. Set by the `d7/k1` override of `tt-77-2025`; nothing is in force for that điểm before then.
- `data/raw/tt-77-2025-TT-NHNN.docx` is a downloaded Word file with OCR-style typos (hence `"ocr": true`, which lists suspect words in `can_duyet.md`; most are false alarms). With the team's approval on 13/12/2026, four were fixed in the .docx: chù→chủ (Điều 6 k2), đom→đơn (Điều 6 k3), dich→dịch and tể→tổ (Phụ lục 02 table header). The team then checked the full text against the official one (13/12/2026) and found nothing else; the remaining can_duyet.md suspects for TT 77 are false alarms.
- TT 77 Điều 3 and Điều 10 apply from 01/07/2026, or 01/10/2026 for institutions serving only organisations. The data uses 01/07/2026 and records the exception in `note`.
