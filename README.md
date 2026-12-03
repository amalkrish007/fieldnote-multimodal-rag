# Fieldnote

Advanced RAG engineering platform for grounded, citation-backed technical question answering.

## Features

### Phase 1 – Shared RAG foundation
- PDF and TXT/MD ingestion (PyMuPDF for PDFs)
- Configurable chunking (~500 tokens, overlapping windows)
- Text embeddings via Sentence Transformers (`BAAI/bge-small-en-v1.5`)
- Vector storage through Qdrant (`local` / `server`) or in-memory fallback
- Top-K semantic retrieval (default 5)
- Grounded answers via LiteLLM when configured, otherwise extractive fallback
- Citations with document, page number, and chunk ID
- Explicit insufficient-evidence responses

### Phase 2 – Evaluation framework
- Verified HVAC evaluation dataset (55 questions)
- Retrieval metrics: Hit Rate, Recall@K, Precision@K, MRR
- Answer metrics: correctness, faithfulness, citation accuracy, insufficient-evidence accuracy
- Optional LLM-as-a-judge (configurable; disabled by default)
- Latency + token/cost reporting (null when unavailable)
- Timestamped CSV/JSON reports and durable Phase 2 baseline

## Quick start

```powershell
cd d:\2026_myProjects\fieldnote
python -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

API docs: http://127.0.0.1:8000/docs

## Phase 1 API

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/health` | Liveness |
| POST | `/documents/upload` | Upload PDF/TXT/MD files |
| POST | `/documents/ingest` | Chunk, embed, upsert to vector store |
| GET | `/documents` | List ingested documents |
| POST | `/query` | Retrieve + grounded answer |
| POST | `/ingest` | Legacy multimodal folder ingest |

## Evaluation (Phase 2)

### Architecture

```text
questions.jsonl
    → EvaluationRunner
        → existing QueryService (retrieve + generate)
        → deterministic metrics (+ optional LLM judge)
        → timestamped results/ + optional baseline/
```

### Dataset format (`data/evaluation/questions.jsonl`)

Each line is one JSON object with:

- `question_id`, `question`, `reference_answer`
- `expected_document_id`, `expected_filename`
- `expected_page_numbers`, `expected_chunk_ids`
- `category`, `difficulty`, `answerable`

Rebuild from verified manual extracts:

```powershell
python scripts/build_evaluation_dataset.py
```

### Metric definitions

| Metric | Type | Meaning |
|--------|------|---------|
| Hit Rate | Deterministic | At least one expected page/chunk retrieved |
| Recall@K | Deterministic | Fraction of expected pages found in top K |
| Precision@K | Deterministic | Fraction of top K hits that are relevant |
| MRR | Deterministic | Reciprocal rank of first relevant hit |
| Answer correctness | Deterministic token-F1 | Overlap vs reference answer |
| Faithfulness | Deterministic | Generated tokens supported by retrieved context |
| Citation accuracy | Deterministic | Cited chunk/page/doc consistency checks |
| Insufficient-evidence accuracy | Deterministic | Refusal matches answerability label |
| LLM judge scores | Optional | Only when `--llm-judge` and API key configured |

### Run evaluation

```powershell
python scripts/run_evaluation.py --ingest --save-baseline --label phase2_baseline --top-k 5
```

Useful filters:

```powershell
python scripts/run_evaluation.py --category troubleshooting --difficulty easy
python scripts/run_evaluation.py --question-id Q001 --question-id Q002
```

Outputs (never overwrites prior runs):

- `data/evaluation/results/<timestamp>_<label>/evaluation_results.csv`
- `.../evaluation_summary.json`
- `.../evaluation_config.json`
- Baseline copy: `data/evaluation/baseline/`

### Phase 2 baseline results (measured)

Run: `20261202T164054Z_phase2_baseline`  
Corpus: Daikin service manual PDF + sample high-pressure TXT (125 chunks)  
Embedding model: `BAAI/bge-small-en-v1.5`  
Generation: extractive fallback (no LLM API key configured)  
Judge: disabled

| Metric | Value |
|--------|------:|
| Questions | 55 (53 answerable, 2 unanswerable) |
| Hit Rate | 0.887 |
| Recall@1 | 0.642 |
| Recall@3 | 0.849 |
| Recall@5 | 0.887 |
| Precision@5 | 0.211 |
| MRR | 0.752 |
| Answer correctness (token F1) | 0.136 |
| Faithfulness | 0.759 |
| Citation accuracy | 0.830 |
| Insufficient-evidence accuracy | 0.964 |
| Avg latency | 72.1 ms |
| P50 latency | 70.0 ms |
| P95 latency | 86.6 ms |
| Total eval wall time | 26.4 s |
| Estimated LLM cost | 0.0 (extractive) |

Interpretation notes:
- Retrieval quality is already usable for this corpus.
- Answer correctness is low under extractive fallback because answers copy retrieved spans rather than paraphrase the reference. This is expected and is a Phase 5/LLM improvement target.
- Token usage is `null` when no LLM is used.

## Configuration

See `.env.example`. Important variables:

- `QDRANT_MODE` = `memory` | `local` | `server`
- `CHUNK_SIZE_TOKENS` / `CHUNK_OVERLAP_TOKENS`
- `TOP_K` / `MIN_RETRIEVAL_SCORE`
- `LLM_API_KEY` / `LLM_MODEL` for LiteLLM-backed generation
- `EVAL_JUDGE_MODEL`, `LLM_INPUT_COST_PER_1K`, `LLM_OUTPUT_COST_PER_1K`

## Tests

```powershell
$env:FIELDNOTE_DISABLE_MODEL_LOAD="1"
python -m pytest tests -v
```

## Architecture

```text
Upload/Ingest → load PDF/TXT → chunk → embed → vector store
Query → embed question → similarity search → grounded generation → citations
Eval → dataset → QueryService → metrics/report → baseline comparison
```

## Database foundation (Phase 3 Step 1)

Relational models are available for multi-tenant development. **Authentication, JWT, and Qdrant ACL are not implemented yet** (later Step 2+). The existing JSON `DocumentRegistry` remains the active document catalog for Phase 1 APIs.

### Models

| Table | Purpose |
|-------|---------|
| `tenants` | Organization boundary (`id`, `name`, `slug`, `status`) |
| `users` | Tenant-scoped users with `role` **and** explicit `classification_clearance` |
| `documents` | Tenant-owned document metadata + ACL fields |
| `audit_logs` | Append-oriented audit records |

Notes:
- Email uniqueness is **tenant-scoped** (`uq_users_tenant_email`).
- Admin privileges are **tenant-scoped** via `users.tenant_id` (no cross-tenant admin).
- `classification_clearance` is independent of `role`.

### Configure database

```powershell
# .env
DATABASE_URL=postgresql+psycopg://fieldnote:fieldnote@localhost:5432/fieldnote
# or local file SQLite while Postgres is unavailable:
# DATABASE_URL=sqlite:///./data/fieldnote.db
```

### Run Alembic migrations

```powershell
pip install -r requirements.txt
$env:DATABASE_URL="postgresql+psycopg://fieldnote:fieldnote@localhost:5432/fieldnote"
alembic upgrade head
alembic current
```

SQLite migration smoke test (used in CI/pytest):

```powershell
$env:DATABASE_URL="sqlite:///./data/fieldnote.db"
alembic upgrade head
```

### Verify Phase 2 baseline preserved

Baseline artifacts remain at `data/evaluation/baseline/` and are not modified by Step 1.

## Authentication (Phase 3 Step 2)

Password hashing uses **Argon2id**. Access tokens are signed JWTs. Role and clearance are always reloaded from the database after token validation.

### Bootstrap first tenant admin

```powershell
$env:DATABASE_URL="sqlite:///./data/fieldnote.db"
$env:JWT_SECRET="replace-with-a-long-random-secret-at-least-32-chars"
alembic upgrade head
# or: python -c "from app.db.session import init_db; init_db()"

$env:BOOTSTRAP_TENANT_NAME="Acme HVAC"
$env:BOOTSTRAP_TENANT_SLUG="acme-hvac"
$env:BOOTSTRAP_ADMIN_EMAIL="admin@acme.test"
# Prefer interactive password entry (omit BOOTSTRAP_ADMIN_PASSWORD)
python scripts/bootstrap_admin.py
```

### Auth endpoints

| Method | Path | Auth | Notes |
|--------|------|------|-------|
| POST | `/auth/register` | Public | Creates **technician** with clearance `0` only |
| POST | `/auth/login` | Public | Returns bearer access token |
| GET | `/auth/me` | Bearer | Current user profile |
| GET | `/tenants/me` | Bearer | Current tenant profile |
| POST | `/auth/admin/users` | Admin | Provision users in admin's tenant |

Public registration cannot create admins or raise clearance. Privileged accounts come from bootstrap or `/auth/admin/users`.

### Example login (PowerShell)

```powershell
$body = @{ tenant_slug="acme-hvac"; email="admin@acme.test"; password="your-password" } | ConvertTo-Json
$login = Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/auth/login -ContentType "application/json" -Body $body
$headers = @{ Authorization = "Bearer $($login.access_token)" }
Invoke-RestMethod -Uri http://127.0.0.1:8000/auth/me -Headers $headers
```

### Remaining security gaps after Step 2

`/documents/*`, `/query`, and legacy ingest/query routes are still unauthenticated. Fieldnote is **not** fully secured yet; Step 3+ will enforce document ACL and protect those endpoints.

## Current limitations

- Phase 3 auth/JWT/Qdrant ACL not implemented yet (Step 1 is schema/migrations only).
- Semantic cache, model routing, GraphRAG, and Docker Compose arrive in later phases.
- `QDRANT_MODE=local` can conflict with `uvicorn --reload` on Windows; use `memory` or a Qdrant server for durable local storage.
- Baseline answer generation used extractive fallback (no paid LLM calls).
- Dataset covers the available manuals (55 verified questions), not a 50–200 document synthetic corpus yet.

## Phase status

- [x] Phase 1 – Shared RAG foundation
- [x] Phase 2 – Evaluation framework
- [~] Phase 3 – Multi-tenant permissions (**Steps 1–2 complete**: DB + auth/JWT; document ACL pending)
- [ ] Phase 4 – Semantic caching
- [ ] Phase 5 – Cost-aware routing
- [ ] Phase 6 – GraphRAG
- [ ] Phase 7 – Analytics dashboard
- [ ] Phase 8 – Expanded automated testing
- [ ] Phase 9 – Docker deployment
- [ ] Phase 10 – Final documentation
