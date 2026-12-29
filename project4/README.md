# Project 4 — LMS Knowledge Assistant (local, no paid services)

This is an extension of the supplied Project 3 repository. Keep the original six Java/Spring Boot business services, configuration server, API gateway, React frontend, MySQL, MongoDB, Kafka, Java 25 and existing authentication workflow. Do not run the legacy Project 2 monolith.

## Quick start (one laptop, Windows or macOS)

Each teammate runs their **own independent** environment, just as in Project 3. No AWS account, OpenAI key, paid model, vector database service, or remote hosting is needed. Internet access is needed for the initial dependency/model downloads, not for providing local inference after installation.

### 1. Start Project 3

The recommended way to start everything is now the [main README](../README.md), which includes numbered scripts and a one-command launcher. The following is the older manual setup for developers who need it. Complete the Docker, build and launch steps in the [Project 3 reference](../docs/Project3-Reference.md). The gateway must be healthy at `http://127.0.0.1:8080`. The LMS identity service must have its ordinary local RSA key pair and P3 user records. Use JDK 25, Java/Maven wrapper and Docker Desktop/Engine as in P3.

If P3 was already running from before this change, rebuild and restart its **gateway** so the new route is registered. Re-run the normal verification with the actual Project 3 dependencies.

### 2. Install Python 3.12 and the new requirements

Run from the repository root (the folder containing `pom.xml`, `frontend`, and `project4`).

macOS (Terminal):

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r project4/requirements.txt
```

Windows (PowerShell; use the Python installer/launcher if not installed):

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r project4/requirements.txt
```

You do not need to activate the virtual environment. Do not add the virtual environment to Git.

### 3. Choose an answer mode

**Recommended: fully local neural RAG.** Install the free Ollama desktop application for your OS, start Ollama (its local API should be listening on port 11434), then run:

```text
ollama pull qwen2.5:1.5b
ollama pull nomic-embed-text
```

These models require disk space and RAM; performance is hardware-dependent. You can use a larger local chat model if your laptop supports it. No hosted API/model credentials are used.

Start Project 4 in another terminal.

macOS:

```bash
.venv/bin/python scripts/start-project4.py
```

Windows PowerShell:

```powershell
.\.venv\Scripts\python.exe scripts/start-project4.py
```

**Lightweight offline mode (no Ollama or model download).** Add `--offline` to either start command. This mode uses deterministic stemmed feature-hash embeddings and extractive source quotes, not a neural LLM. It is the mode used by the reproducible 41-question evaluation. It is useful for developing/testing the pipeline on resource-constrained teammates' laptops.

Start with a different local model using `--llm-model MODEL_NAME --embedding-model MODEL_NAME` after pulling those models. Model names do not point to a hosted service. If changing the embedding model or switching between modes, **reindex manually uploaded documents** already added. Published lessons refresh automatically. Their original content is retained, but vectors from incompatible models are never searched together. The app does not silently pretend to use Ollama if the model is unavailable.

The new application binds **only** to `127.0.0.1:8087`. Stop with Ctrl+C. The health endpoint is `http://127.0.0.1:8087/health` (liveness and configured model/mode). Swagger is at `http://127.0.0.1:8087/docs`. Do not expose these development endpoints to the public internet.

### 4. Start the existing React frontend

Use the original P3 instructions with `VITE_USE_MOCK=false`, so requests go to the real gateway and not P3's old demonstration data. For example, in Git Bash or macOS:

```bash
cd frontend
npm ci
VITE_USE_MOCK=false VITE_API_URL=/api npm run dev -- --strictPort
```

PowerShell equivalent:

```powershell
cd frontend
npm ci
$env:VITE_USE_MOCK = "false"
$env:VITE_API_URL = "/api"
npm run dev -- --strictPort
```

Visit `http://localhost:5173`, sign in using an existing P3 account and click the robot button in the bottom-right corner. The assistant opens in a sidebar and is hidden on assessment pages.

### 5. Demonstrate the system

1. Sign in as a P3 administrator. Select **General LMS knowledge**, select an approved training document, check the approval box, then **Index document**.
2. For a safe example, upload `project4/examples/training-policy.md` (synthetic demonstration content, NOT actual Revature policy). Ask "Java prerequisites?" and open the citation.
3. Ask "Who discovered quantum entanglement?" The offline mode should abstain. In neural mode the model must select real retrieved excerpts; fabricated chunk IDs and quotes are discarded.
4. Sign in as a course-owning teacher or administrator and select a course. Published lessons are indexed by default. Open **Assistant settings** to exclude or re-enable individual lessons, or upload approved course documents. The sample `project4/examples/java-course.txt` can be used for a controlled demo.
5. A student enrolled in that published course can ask course-specific questions and open citations. A student not enrolled in, or a teacher not owning, the course cannot access that course's evidence. Global documents remain available to authenticated users.
6. When publishing, choose whether the assistant may index the lesson. Existing published lessons are indexed by step 11 of startup. Publishing schedules indexing, and asking refreshes the selected course’s published snapshots, excluding disabled lessons. Old or inaccessible citations are rejected. A manager may change the preference independently in Assistant settings; only published teaching material can be used.
7. Start a new conversation when switching courses/accounts, or when a session expires. Documents are local to this laptop; the same sample content must be indexed on each teammate's machine.

## Six module folders and ownership

All new Python business code is in six independently replaceable packages, with shared types in `project4/contracts.py`. Imports are intentionally explicit: a teammate can replace their module folder and implement the documented public interfaces. Other packages will import those interfaces; they will not work while the required folder is missing.

| Owner | Folder | Public interface / responsibility |
|---|---|---|
| M1 | `module1_ingestion/` | `extract(name, raw)`; `Ingestion.upload(...)`, `reindex(...)`. Validate PDF/Markdown/TXT/HTML, extract pages, content checksum, duplicate/version management, approved upload indexing. |
| M2 | `module2_embeddings/` | `chunk_pages`, `terms`, `HashEmbedder`, `OllamaEmbedder`. Stable chunk IDs, overlap, embeddings and versioned model identity. |
| M3 | `module3_retrieval/` | `Store` and `search(vector, model, course_id, ...)`. SQLite persistence; scope/model/version filters in SQL before scoring, similarity ranking, current-source lookup, audit records. |
| M4 | `module4_rag/` | `RAG.ask`, `Sessions`, `ExtractiveAnswer`, `OllamaAnswer`. LangChain prompt/runnable for local Ollama, context, exact quote verification, source citations, abstention and controlled history. |
| M5 | `module5_api/` | `create_app`, `local_app`, rate limit, request validation, endpoints, error mapping, authentication header/cookie boundary and Swagger. React integration lives in P3's established `frontend/src/features/knowledgeAssistant/` feature folder; the route and publishing attachments are in `App.tsx`, `ProtectedRoute.tsx`, `DashboardPage.tsx` and the existing lesson editor. |
| M6 | `module6_evaluation/` | `P3Client`, metrics, `questions.json`, Prometheus/Grafana configs. Real HTTP contracts, signed identity, current course authorization, published lesson extraction, evaluation cases. |

Shared automated integration tests are in `project4/tests`. To replace one module, preserve these contracts and run the shared tests after replacement. A teammate replacing M5's UI as well should replace the React feature folder; the P3 route and lesson editor attachments remain the integration points. The Python application deliberately does not share domain classes or read/write Java service databases.

## Data, permissions and endpoints

- Project 3 remains the source of identity and authorization. P4 uses current P3 JWTs, verifies RS256 signatures via the actual gateway JWKS, issuer `http://127.0.0.1:8081`, audience `lms-api`, numeric user ID and the same STUDENT / TEACHER / ADMIN role claims. Cookie-based requests use the exact P3 local Origin/Referer policy. Browser code continues to use the original cookie-authenticated Axios client and refresh interceptor.
- Course scope is checked through P3's actual published course-modules endpoint, which checks ownership, enrollment and published status. The browser can select a course but cannot assign its permissions. Administrators can index global content. Course-owning teachers and administrators can approve course-scoped sources. All readers must have current P3 access. Learner-private data, assessments, correct-answer keys, practice solutions, draft lessons, grades, rosters and completion data are not imported.
- Published P3 lessons are synchronized against live authorized content before retrieval. Automatic indexing is enabled unless an authorized teacher or admin explicitly opts out. Opting out deletes the indexed lesson and prevents concurrent indexing from restoring it. The SQLite preference also applies to future publications. A new lesson with indexing disabled is saved as a draft before the preference is stored and the lesson published; a failed opt-out does not expose the new lesson.
- Local SQLite database: `.local-development/project4/rag.sqlite3` (not committed). Tables: documents (source/version/checksum/content/model), chunks (page/text/normalized vectors), sessions (bound to user and course, last 3 questions, 30-minute expiry), audit (actor/action/resource), lesson_indexing (course/lesson preference). Original uploaded bytes are private within this P4 database; no direct object keys or raw download routes. SQLite exact similarity search is adequate for a classroom-sized corpus; not a distributed vector database. User questions are not written to request logs, but bounded local conversation history is saved, with expired rows cleaned on new requests.
- Only explicitly approved 5 MB or smaller PDF (text layer, not OCR), Markdown, TXT and HTML sources are accepted. HTML is reduced to visible text; no scripts run, no links fetched, no original content executed. File type/signature and size limits are checked; there is no antivirus integration, so upload only trusted teaching documents and keep the laptop's own antivirus enabled. Processing is synchronous in a request, with atomic activation after successful extraction and embedding. It does not require a queue or separate worker process. Duplicate same-name/scope unchanged documents skip re-embedding. A failed reindex preserves the previous active version.
- Both modes split explicit multi-part questions (up to five parts) and retrieve each part independently. Retrieval combines vector similarity with targeted word matches over authorized chunks. Relevant complete excerpts are shortlisted before the local model sees them. The model may select only those excerpts, and source IDs and exact wording are checked against the stored lesson. If the model omits the best matching fact or selects irrelevant text, the app uses the highest-ranked verified excerpt rather than returning an unrelated quote. Unanswered parts explicitly abstain. A course source takes priority over an equally relevant global source; global policy remains usable for relevant policy questions. The system is still extractive and conservative: it can abstain when a question is phrased very differently from its sources. The offline mode uses the same passage gate but no neural model. Neither mode is an agent that changes LMS records.
- Local API has per-user request limits (30 asks/min, 15 document operations/min), schema and status validation, request identifiers and generic internal errors. All protected routes authenticate independently even behind the gateway. No provider API keys or secrets in the browser. Localhost is the only deployment target.

| Method | Route | Description |
|---|---|---|
| GET | `/health` | Direct P4 liveness |
| GET | `/api/v1/knowledge/health` | Authenticated P4 health via P3 |
| GET | `/api/v1/knowledge/courses` | Actual P3 course choices |
| GET | `/api/v1/knowledge/courses/{course_id}/lessons` | Published lessons visible to manager |
| GET/PUT | `/api/v1/knowledge/courses/{course_id}/lessons/{lesson_id}/indexing` | Manager reads/changes saved indexing preference, including drafts |
| POST | `/api/v1/knowledge/courses/{course_id}/lessons/{lesson_id}/sync` | Manager refreshes a published enabled lesson; unchanged versions are reused |
| POST | `/api/v1/knowledge/import-lesson` | Legacy manual import, respects opt-outs |
| POST | `/api/v1/ask` | Question, optional course/session; answer, citations, grounded, mode |
| POST | `/api/v1/documents` | Multipart file, optional course ID, explicit approval |
| GET | `/api/v1/documents` | Authorized documents in general/selected course scope |
| GET | `/api/v1/documents/{id}` | Authorized metadata, indexed version and chunk count |
| GET | `/api/v1/documents/{id}/source/{chunk_id}` | Current authorized source excerpt |
| POST | `/api/v1/reindex` | Authorized list of document IDs |
| DELETE | `/api/v1/documents/{id}` | Authorized removal, also removes vectors |
| GET | `/metrics` | Direct localhost Prometheus metrics |

## Testing and coverage (do not confuse framework coverage with full-source coverage)

Use the same virtual-environment Python as in startup. From the repository root:

macOS:
```bash
.venv/bin/python scripts/verify-project4.py --p4-only
.venv/bin/python scripts/verify-project4.py
```

Windows PowerShell:
```powershell
.\.venv\Scripts\python.exe scripts/verify-project4.py --p4-only
.\.venv\Scripts\python.exe scripts/verify-project4.py
```

- `--p4-only`: enforces **95% line AND 95% branch coverage** on every P4 Python source file and new/modified React runtime files (Knowledge Assistant, App, DashboardPage). Also requires the entire TypeScript/Vite production build. The Python suite includes 41 curated question cases, with known source/evidence and abstention or isolation checks, in addition to the unit/integration/security tests. Model HTTP calls are tested against local simulated responses; no model download is required for tests.
- No flag: also runs all frontend tests with explicit `src/**/*.{ts,tsx}` coverage, so completely untested source files are included. The 95% line AND branch gate measures the entire frontend. See the latest verification results for current numbers. The gate and full-source reporting scope are unchanged. See the measured report shipped in `verification/`.
- Add `--p3-live` to either command to also invoke the unchanged P3 Java/Docker verification for the six Spring business services. It needs the real Java 25, Docker, Git Bash (Windows), Python 3 and P3 database settings. The execution environment used to prepare this implementation lacked Java 25 and Docker; P3's real-JaCoCo gate/live integration must be rerun on a teammate laptop.
- Reports/logs go into `.local-development/project4-verification/`. Existing P3 live integration tests that require real database services are intentionally skipped by ordinary Vitest runs; the original P3 verification invokes them using its temporary credentials.

## Local monitoring (optional)

A local Prometheus installation can use the included `module6_evaluation/monitoring/prometheus.yml` (run it on the laptop, not inside a container unable to reach host loopback), and a local Grafana installation can use the included dashboard JSON. Start Prometheus and Grafana with loopback-only listeners; configure a Prometheus datasource pointing at `http://127.0.0.1:9090` and import the dashboard, selecting that datasource. Directly inspect the free `http://127.0.0.1:8087/metrics` endpoint without installing either tool. It reports request counts/status, latency, retrieval counts, grounded vs abstained responses, document operations and actual token counts when the local model reports them. No sensitive questions or document text are metric labels. Grafana/Prometheus runtime installations are not bundled.

## Why this differs from the proposed enterprise guide

The P4 specification contains proposed platform choices, not finalized contracts. To honor the explicit local/no-paid-services constraint, the implementation uses SQLite + exact vector scoring, a local Python virtual environment, synchronous atomic indexing, and optional free local monitoring instead of deploying AWS EKS, Terraform, cloud object storage, managed PostgreSQL/pgvector, or an async cloud worker. It never purchases or provisions cloud services. The P3 architecture remains authoritative, including local JWT claims and `enrollment` spelling. There is no tenant claim in P3; this implementation uses P3's existing course ownership/enrollment and user-scoped sessions, not fabricated tenants. Advanced LangGraph/MCP and production deployment infrastructure are intentionally out of scope under the local requirement.

Live model quality depends on the laptop/model and indexed documents; the supplied evaluation uses synthetic training examples (not a real course's ground truth). Before presenting the project as production ready, run the real model and P3 integration against your team's laptops, add course-specific evaluation cases, and keep the passing full 95% frontend coverage gate enforced. The local development application has not been hardened for internet exposure.

## Publish to a new GitHub repository

Open the [illustrated GitHub setup guide](../docs/Project4-GitHub-Setup.html) in your browser. It walks through creating a free private repository, uploading the full project and inviting the other five teammates.
