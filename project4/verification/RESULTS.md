# Project 4 verification results

## Latest — frontend design refresh (December 29, 2026)

The design refresh preserves all routes, content, permissions, assessment and chatbot behavior. Changes are scoped to styles, presentation markup and documentation. No new runtime dependency or paid service was added.

| Verification | Result | Line coverage | Branch coverage |
| --- | --- | ---: | ---: |
| Entire React frontend (187 passed, 2 live-only skipped) | PASS | 98.71% | 95.94% |
| Project 4 React feature gate (38 tests) | PASS | 100% | 97.57% |
| Project 4 Python (107 tests) | PASS | 100% | 100% |
| TypeScript/Vite production build | PASS | — | — |
| Desktop/mobile rendered-browser check, Java/Docker integration and real Ollama | Not run here | — | — |

All application CSS references to shared LMS design tokens resolve to defined tokens. The full automated verification command was `bash "scripts/project 4/12_run_tests.sh" --frontend-ai-only`. Two tests require live services, and the local Chromium executable was unavailable for a visual browser check. Verify the new layouts with the running application on your laptop. Vite emitted the existing large-bundle size warning but the build completed.

Evidence: [verification log](frontend-design-verification.log), [full frontend coverage](frontend-design-frontend-all-coverage.json), [Project 4 React coverage](frontend-design-frontend-p4-coverage.json), [Python coverage](frontend-design-python-coverage.json).

---

## Chatbot sidebar and automatic lesson indexing (December 29, 2026)

The full frontend and Project 4 Python verification completed successfully. The production TypeScript/Vite build also passed. No existing Java business-service code or coverage thresholds changed.

| Verification | Result | Line coverage | Branch coverage |
| --- | --- | ---: | ---: |
| Project 4 Python (107 tests) | PASS | 100% | 100% |
| New/modified React feature and route/editor files (38 tests) | PASS | 100% | 97.57% |
| Entire frontend (187 passed, 2 live-only skipped) | PASS | 98.71% | 95.94% |
| New startup indexing helper (3 mocked startup tests) | PASS | 100% | 100% |
| Production frontend build | PASS | — | — |
| Java 25/Docker integration and real Ollama on a laptop | Not run here | — | — |

New regression tests cover the floating launcher, assessment route exclusion, automatic selection of a course, originally published lesson indexing, republished lesson refresh, lesson opt-out and re-enable, current source access, manager-only preferences, interrupted indexing, draft-first opt-out before publication, and repeated startup indexing. Every Project 4 Python runtime file passed both 95% gates individually. One legacy assessment test's polling mock was corrected to reflect the most recently saved server revision, eliminating an intermittent false failure without modifying assessment runtime behavior.

The startup checks process existing published lessons through the LMS API and reuse identical embeddings. Lesson preferences remain in the local SQLite database; no preindexed live database is bundled. The chatbot launcher is absent on assessment routes, but this is not a lockdown browser or system-wide anti-cheating control. Real Java/Docker integration and actual Ollama performance require a configured laptop and should be verified with the numbered scripts.

Latest evidence: [full verification output](assistant-sidebar-verification.log), [Python coverage](assistant-sidebar-python-coverage.json), [modified React coverage](assistant-sidebar-frontend-p4-coverage.json), [full React coverage](assistant-sidebar-frontend-all-coverage.json).

---

## Earlier verification history (December 28, 2026)

Measured on December 28, 2026 using Python 3.12, Node 24 / npm 11, and the pinned dependencies in an isolated Linux workspace. All verification commands completed successfully except the explicitly unrun live service checks noted below. No paid API calls or cloud infrastructure were used.

| Verification | Result | Lines | Branches |
| --- | --- | ---: | ---: |
| Project 4 Python, every module and shared contract | PASS: 96 tests (including 16 startup verification tests) | 694/695 = 99.86% | 156/158 = 98.73% |
| New/modified React runtime: assistant + App + DashboardPage | PASS: 24 targeted tests | 115/115 = 100.00% | 103/104 = 99.03% |
| **Full frontend (every production TS/TSX file)** | **PASS: 177 tests; 2 existing live-service tests skipped** | **2495/2528 = 98.69%** | **2241/2335 = 95.97%** |
| Existing frontend excluding the new assistant feature (includes App/dashboard changes) | PASS, measured from the same full-source report | 2389/2422 = 98.64% | 2143/2236 = 95.84% |
| React production TypeScript + Vite build | PASS (existing large bundle warning) | — | — |
| P4 offline HTTP process smoke, real Uvicorn on loopback | PASS (previous implementation verification) | — | — |
| Existing six Java service JaCoCo gates and real P3 integration | NOT RUN in this environment: JDK 25 and Docker unavailable | — | — |
| Real Ollama neural-model inference and Grafana UI | NOT RUN: optional tools/models not installed | — | — |

The strict full-frontend gate now passes without weakening the threshold, changing production coverage exclusions, or modifying original Java business logic. The previous full-source measurement had 105 frontend tests passing and 2 live tests skipped, 39.79% line coverage and 33.40% branch coverage. The follow-up adds 72 passing frontend tests, across 15 newly added spec files, and keeps the same denominator of 2,528 executable lines and 2,335 branch paths. The coverage configuration includes all TS/TSX production files, even those not imported by tests. Tests, type declaration files and test-only setup code are not production code and are excluded as before. Percentages represent aggregate full-source coverage, not a claim that every individual legacy file reaches 95%. The Python verification additionally enforces the 95% thresholds for each Project 4 Python source file.

The original supplied frontend tests had 39 passing tests plus 2 live tests skipped; their default coverage only counted certain loaded files and reported 71.09% lines and 55.62% branches. These scopes differ from current explicit full-source coverage.

## Follow-up regression coverage

- Dashboard, role permissions, course filters and draft creation/publishing/archiving, admin monitoring, API and error paths.
- Notifications inbox, sent items, audience validation, marking read, delete confirmation, bell and course catalog.
- Course module creation and rename, empty and permission-restricted content, drag/drop reorder, transfers and deletion, student and teacher views, progress and failed persistence.
- Lesson lists, student/teacher sorting, archived/completed records, feedback and scoring, partial course loads and stale responses.
- Assessment editor/question bank, question choices, safe student previews, draft generation and publication, timed attempts, request ordering, polling, errors, roster, and enrollment.
- Rich lesson editor metadata, optional content, practice questions, real Tiptap formatting, insertion safety, syntax highlighting, toolbar overflow, published lesson pages and legacy demos.
- Curriculum paths, syllabus previews, review reactions, pagination and review-refresh behavior, browser storage and demo adapters.

## Other verification notes

The 80 Python tests include 41 evaluation cases: 33 expected supported answers with source and required evidence phrase, and 8 expected abstentions including unauthorized scope. All 41 passed in deterministic offline mode. The dataset is synthetic, not measured model quality against the actual LMS. Other Python tests exercise document formats, duplicates, reindexing, rollback, P3 signed identity, role/course/session isolation, P3 lesson import/currentness, citation validation, prompt assembly, local provider failures, throttling and API contracts. Every Python source file passes 95% lines and 95% branches separately.

Local service smoke from the previous implementation: GET /health -> 200 with status UP, offline mode; unauthorized GET /api/v1/documents -> 401; GET /openapi.json and /metrics -> 200. That smoke did not start any actual Java service.

The original P3 Java business services, database schemas, seed data, Maven tests, and Docker startup scripts remain unchanged. Some original legacy demo pages are retained for compatibility and their behaviors are tested rather than rewritten. The original Java checks and live browser/service integration require the team's actual configured local environment. No Git commit, push, account creation, repo creation or merge was performed.

## Reproduce

Run the virtual-environment Python with `scripts/verify-project4.py` from the repository root; this enforces Python, P4 React, production build, and the strict entire-frontend gate. Use `--p4-only` to verify just new code and the production build. Use `--p3-live` on a configured laptop for the existing Spring integration verification. See the Project 4 README for OS-specific setup. To run just the frontend gate:

```bash
cd frontend
npm ci
npm run coverage:strict
```

The HTML coverage report is generated under `frontend/coverage/index.html`; the full-source summarized report and logs from the verification run are included in this directory. The verification script exits nonzero if either measured threshold or a required build/test fails.

## Project 4 startup update

The application source and coverage thresholds were not changed. The new numbered launchers and quick setup scripts reuse installed dependencies and existing Docker data. Verification in the Linux workspace:

| Check | Result |
| --- | --- |
| Bash syntax, new and updated launchers | PASS |
| Simulated quick setup, two consecutive normal-mode starts | PASS: correct startup order, synthetic live-check invocation, private database-password generation and preservation, preinstalled Python/npm reuse, exactly one pull per model, scoped shutdown |
| Python application suite | PASS: 96 tests, 99.86% lines / 98.73% branches |
| New live-chatbot verification helper | PASS: 16 tests, 58/58 lines and 8/8 branches (100% each) |
| Actual offline P4 API in the test client with simulated P3 signed-cookie login, sample indexing, duplicate upload, answer, citation and student write denial | PASS |
| Full React coverage and production build rerun | PASS: 98.69% lines / 95.97% branches |

The quick-setup test replaced Docker, Java, Vite and Ollama with simulated commands. It did not actually download a model or start real P3 services. Complete live checks on macOS and Windows (including actual Ollama inference and Java 25/Docker integration) require a configured laptop. The scripts are written for macOS Terminal and Windows Git Bash; neither physical OS was available for verification here. The live script is designed to report failures instead of claiming success if a real model abstains or the existing seed data was changed. The Bash checks measure behavior/syntax, not a numerical shell-line/branch coverage percentage.

The Python helper has a separate measured coverage report, because it is an operational verification tool rather than the runtime AI application. Logs: `startup-python.log` and `startup-helper-coverage.log`. The full frontend reports remain unchanged.

## RAG relevance and multi-part question correction

This update responds to a real local test of the Java course's **Arithmetic and Percentage Calculations** lesson. Previously, the assistant returned a real but irrelevant password-reset quote and silently omitted the second part of a question.

- The exact original published lesson is read from Project 3's existing seed in the regression tests.
- Each explicit question is retrieved and checked separately. Hybrid lexical/vector search and a fact-bearing excerpt gate reject unrelated global policies; the best verified passage is retained when the local model returns an irrelevant or incomplete selection.
- The neural regression uses simulated dense embeddings and Ollama responses, including the exact erroneous percentage and password-reset excerpts. The offline regression also uses the actual seeded text, SQLite, extraction, retrieval and citation pipeline.
- The manual index button displays progress, success, and errors inline. Published lessons still need to be approved/imported; this update does not automatically index all courses.
- No new packages, model downloads, schema migrations, or reindexing are required for previously indexed documents.

| Latest verification | Result | Line | Branch |
| --- | --- | ---: | ---: |
| Python application (including 7 new RAG regression cases) | PASS — 103 tests | 759/760 = 99.87% | 181/182 = 99.45% |
| New/modified frontend gate | PASS — 25 targeted tests | 120/120 = 100% | 111/112 = 99.1% |
| Entire frontend | PASS — 178 tests, 2 existing live-service tests skipped | 2500/2533 = 98.69% | 2249/2343 = 95.98% |
| React production build | PASS | — | — |

Both changed Python modules individually achieved 100% line and branch coverage. The first full frontend run timed out on three unchanged legacy UI tests under parallel load; the test timeout is now 15 seconds and at most four workers are used. The successful full rerun preserved all existing test assertions and coverage thresholds. Real Ollama inference and P3 live integration must still be checked on the actual laptop; the local verification environment simulated those external services. Passage ranking is conservative and can still abstain on highly indirect or ambiguous questions; it is not a general-purpose language-model benchmark.

See the measured JSON files and `rag-relevance-verification.log`.
