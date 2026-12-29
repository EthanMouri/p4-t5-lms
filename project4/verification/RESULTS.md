# Project 4 verification results

## Latest — comparison subject continuity, table formatting and timed study plans (December 29, 2026)

Named comparisons now retrieve each subject separately, including Java HashSet and ArrayList from their actual published lessons. Authorized comparison-source references are stored server-side alongside the saved conversation and revalidated before follow-up retrieval; they are not displayed as citations unless used. Ordinary references and requests to transform the previous answer stay on the current topic, while explicitly named new lessons can start a new topic. Comparison drafts that omit an available subject or cite only material for the other subject are retried, then fall back to directly relevant complete excerpts when possible. The frontend renders Markdown comparison tables safely, including escaped vertical bars. Earliest upcoming assessments are selected by actual deadline, and numbered requests for time-budgeted study priorities reuse the selected module. Generated study help uses published lessons only.

| Verification | Result | Line coverage | Branch coverage |
| --- | --- | ---: | ---: |
| Python application (169 tests) | PASS | 99.78% | 98.80% |
| Project 4 React feature gate (46 tests) | PASS | 100.00% | 98.08% |
| Entire React frontend (195 passed, 2 live-only skipped) | PASS | 98.75% | 96.05% |
| TypeScript/Vite production build | PASS | — | — |
| Actual local Ollama output and real Java/Docker integration | Not run here | — | — |

Every Python runtime file individually passed both 95% gates. New regressions index the complete published Java seed corpus with competing Python, statistics and SQL material, check HashSet/ArrayList source retrieval and selective citations, follow-up variants, separate topic changes, source revocation, actual comparison-table formatting, deadline ordering and two-hour study priorities. Model responses are controlled fixtures; these tests cannot establish the accuracy of the real local model. No paid service, new dependencies, model downloads, database reset or reindex are required. Start a new conversation after updating; old saved messages are not rewritten.

Evidence: [verification output and individual gates](assistant-conversation-verification.log), [Python coverage](assistant-conversation-python-coverage.json), [P4 frontend coverage](assistant-conversation-frontend-p4-coverage.json), [full frontend coverage](assistant-conversation-frontend-all-coverage.json).

## Previous — startup citation regression, follow-up continuity and deadline accuracy (December 29, 2026)

Direct matches from approved global policy documents remain available even when a student is enrolled in a named course. The startup check still requires the actual indexed sample's citation and source; its integration test now also uses an enrolled student with published course material. Context-dependent questions (including comparisons, adding another element, and requests for code) stay on the last supported topic and use those authorized sources. The model retries cut-off JSON, incomplete code and clearly off-topic drafts; if it cannot produce a supported answer, the assistant supplies complete relevant excerpts when available or acknowledges the limitation. Alternative wording for overdue assessments is filtered against actual deadlines. Next-assessment study plans fit the available days, and guide outlines exclude additional generic seed filler.

| Verification | Result | Line coverage | Branch coverage |
| --- | --- | ---: | ---: |
| Python application (164 tests) | PASS | 99.83% | 98.67% |
| Project 4 React feature gate (44 tests, unchanged) | PASS | 100.00% | 97.98% |
| Entire React frontend (193 passed, 2 live-only skipped, unchanged) | PASS | 98.74% | 96.02% |
| TypeScript/Vite production build (unchanged) | PASS | — | — |
| Actual local Ollama output and real Java/Docker integration | Not run here | — | — |

All Python runtime files pass the separate 95% line and branch gates. Tests use actual seeded Java array/ArrayList lessons, competing cross-course material, controlled model responses, actual SQLite and HTTP API routes, authenticated authorization with simulated P3 gateway, and the unmodified startup verifier. They do not establish real Ollama answer quality. No new models, dependencies, reindex or database reset required; start a fresh chat to test.

Evidence: [Python test output and individual coverage gates](assistant-continuity-verification.log), [Python coverage](assistant-continuity-python-coverage.json), [prior unchanged full frontend coverage](assistant-quality-frontend-all-coverage.json).

## Previous — cross-course relevance, conversation continuity and deadline-aware study planning (December 29, 2026)

The assistant prioritizes authorized course names and matching lesson titles, avoids blending unrelated courses for a single-topic request, recognizes contextual scenarios/comparisons, carries small tables and code examples forward, and produces requested-length recaps from its saved supported conversation. Deadlines, overdue items, earliest-deadline ties and next-assessment study plans use actual authenticated LMS metadata. Clearly negated assessment-answer requests can still receive study help; direct assessment-question/answer requests remain refused. Lesson ingestion removes remaining embedded answer-choice comparison sections and cross-out prompts, requiring a one-time refresh of affected indexes. Basic draft guards retry obvious topic drift and SQL language/syntax mistakes; this is not a comprehensive fact-checker.

| Verification | Result | Line coverage | Branch coverage |
| --- | --- | ---: | ---: |
| Python application (157 tests) | PASS | 99.70% | 98.40% |
| Project 4 React feature gate (44 tests, unchanged) | PASS | 100.00% | 97.98% |
| Entire React frontend (193 passed, 2 live-only skipped, unchanged) | PASS | 98.74% | 96.02% |
| TypeScript/Vite production build (unchanged) | PASS | — | — |
| Actual local Ollama model and real Java/Docker integration | Not run here | — | — |

Every Python runtime file passes the separate 95% line and branch gates. Tests include the real seeded SQL NULL and LEFT JOIN lessons, competing cross-course documents, SQL-to-photography topic changes, example continuity, three-bullet recaps, filtered deadlines, study plans, and denied content access. Model replies use controlled fixtures, not the actual local model. No paid provider, model download, new dependency or database reset is required. Start a new conversation after the automatic refresh; saved references to older affected lesson versions can become unavailable.

Evidence: [Python test output](assistant-context-verification.log), [Python coverage](assistant-context-python-coverage.json), [prior unchanged full frontend coverage](assistant-quality-frontend-all-coverage.json).


## Previous — source-safe study guides and verified arithmetic (December 29, 2026)

Published-lesson imports retain teaching and worked examples but omit practice activities and embedded self-check question/answer blocks. Affected indexes refresh automatically; previous chat citations to refreshed lesson versions can become unavailable. Study-guide outlines use complete sentences from the full approved lesson and cite matching chunks. Quiz-style drafts, duplicate headings and reference lists are rejected. When the approved material specifically supports Java integer division, short original calculations and corrective examples are computed directly; other tutoring remains RAG-based. Conversation summaries skip incomplete and context-dependent filler. Schedule ties explicitly identify equally urgent deadlines.

| Verification | Result | Line coverage | Branch coverage |
| --- | --- | ---: | ---: |
| Python application (149 tests) | PASS | 99.80% | 98.48% |
| Project 4 React feature gate (44 tests, unchanged from prior run) | PASS | 100.00% | 97.98% |
| Entire React frontend (193 passed, 2 live-only skipped, unchanged from prior run) | PASS | 98.74% | 96.02% |
| TypeScript/Vite production build (unchanged from prior run) | PASS | — | — |
| Actual local Ollama output and real Java/Docker integration | Not run here | — | — |

All Python runtime files passed both coverage thresholds. Tests use actual seeded SQL lesson content plus controlled model responses, including formatted question/answer labels, original Java calculations, repeated sections, incomplete guide statements and assessment refusal. Tests cannot guarantee all generated answers are accurate or that a paraphrased assessment question can always be recognized. No model download, paid service, new dependency or database reset is required. Start a new chat after the automatic index refresh.

Evidence: [Python test output](assistant-accuracy-python.log), [Python coverage](assistant-accuracy-python-coverage.json), [prior full frontend coverage](assistant-quality-frontend-all-coverage.json).


## Previous — focused tutoring and concise study guidance (December 29, 2026)

Selects response goals for examples, causal explanations, fixes and guides. The local model receives compact previous context and candidate causal excerpts; clearly repeated model drafts are retried once, then a supported fallback or honest limitation is returned. Study guides deduplicate shared lesson paragraphs and no longer append the entire outline after a generated guide. Recaps extract distinct substantive statements from saved authorized replies. Multiple cited chunks of the same page are grouped in the frontend without discarding any source permission checks. Upcoming assessments default to the first five and explain tied deadlines; a request for all shows the complete list.

| Verification | Result | Line coverage | Branch coverage |
| --- | --- | ---: | ---: |
| Python application (145 tests) | PASS | 99.86% | 98.77% |
| Project 4 React feature gate (44 tests) | PASS | 100.00% | 97.98% |
| Entire React frontend (193 passed, 2 live-only skipped) | PASS | 98.74% | 96.02% |
| TypeScript/Vite production build | PASS | — | — |
| Actual local Ollama output and real Java/Docker integration | Not run here | — | — |

All Python runtime files pass the individual 95% line and branch gates. Regression tests simulate a model returning the same code twice, check a causal fallback, a distinct numeric example, source grouping, duplicate study material, a concise schedule, explicit full-list requests, and non-repetitive recaps. The complete frontend suite initially encountered a race in an existing review test; the test now waits for the reaction button to become enabled before clicking again. The rerun passes and application review logic is unchanged. The real local model was not available in this environment, and controlled model replies do not establish real-model quality. Start a new conversation to test the updated model behavior. No new download, database migration, or reindex is required.

Evidence: [verification output](assistant-quality-verification.log), [Python coverage](assistant-quality-python-coverage.json), [P4 frontend coverage](assistant-quality-frontend-p4-coverage.json), [full frontend coverage](assistant-quality-frontend-all-coverage.json).

## Previous — conversation grounding and named study guides (December 29, 2026)

Follow-up questions are resolved against the original supported topic, rather than embedded by themselves across all courses. The model sees a narrower set of relevant evidence. Conversation recaps use actual authorized saved replies without a new search or model call, and omit previously saved off-topic citations. Study-guide requests recognize exact published assessment titles, including the seeded Filtering and Missing Values — Module Challenge, and can resolve the assessment just recommended in the schedule. Assessment questions and answers remain excluded.

| Verification | Result | Line coverage | Branch coverage |
| --- | --- | ---: | ---: |
| Python application (139 tests) | PASS | 99.84% | 98.97% |
| Project 4 React feature gate (43 tests) | PASS | 100% | 97.97% |
| Entire React frontend (192 passed, 2 live-only skipped) | PASS | 98.73% | 96.02% |
| TypeScript/Vite production build | PASS | — | — |
| Actual local Ollama model quality and real Java/Docker integration | Not run here | — | — |

All Python runtime files meet both 95% coverage thresholds. Regression tests use the reported integer division follow-ups, unrelated JavaScript/statistics/photography material, conversation recaps (including reopened chats and access revocation), exact assessment titles, and assessment refusal. The tests use controlled model responses and verify retrieval scope and backend behavior; they do not guarantee that the real language model never hallucinates. A fresh conversation is recommended for trying the fixes because the contents of older saved messages are not rewritten.

Ran the full frontend/AI gate, then reran Python after the final saved-chat refinements. No new model, paid service, dependency, database migration or index rebuild was introduced. Evidence: [verification log](assistant-grounding-verification.log), [Python coverage](assistant-grounding-python-coverage.json), [P4 frontend coverage](assistant-grounding-frontend-p4-coverage.json), [full frontend coverage](assistant-grounding-frontend-all-coverage.json).

## Previous — contextual tutoring, assessment planning and conversations (December 29, 2026)

The normal setup now selects a free local Qwen 2.5 7B chat model, with a configurable smaller model. Automatic authorized multi-course retrieval, generated Markdown explanations, schedule sorting, published-lesson study guides and durable user-owned chats are implemented. The prior scoped extractive API is retained for existing integrations.

| Verification | Result | Line coverage | Branch coverage |
| --- | --- | ---: | ---: |
| Python application (131 tests) | PASS | 100% | 99.70% |
| Project 4 React feature gate (43 tests) | PASS | 100% | 97.97% |
| Entire React frontend (192 passed, 2 live-only skipped) | PASS | 98.73% | 96.02% |
| TypeScript/Vite production build | PASS | — | — |
| Bash startup script syntax and Python compilation | PASS | — | — |
| Actual local Ollama model quality, real Java/Docker integration, rendered browser review | Not run here | — | — |

Each Python runtime file passes both 95% thresholds. The tests simulate semantic retrieval and local chat responses, check actual SQLite and HTTP API permissions and persistence, and cover paraphrased requests, multi-part questions, code whitespace, assessment ordering, study guides, cross-user/course isolation, access revocation and invalid citations. Model replies in these tests are controlled fixtures, not a benchmark of real Qwen output. The existing seeded arithmetic regression also passes in the legacy scoped mode. The startup smoke check now exercises automatic retrieval and removes only its own synthetic conversation.

Full gate: `bash "scripts/project 4/12_run_tests.sh" --frontend-ai-only`. The Python suite was rerun after the final retrieval/intent adjustments. No real Ollama runtime or Java/Docker stack was available here. The authentic test on a laptop is to start normal mode, ask the example prompts in the main README, and verify that the answers and citations are correct. The chatbot refuses explicit assessment answer/key/question requests and never retrieves assessment questions; it is not a lockdown browser or a guarantee that a paraphrased copied question is recognizable as an assessment question.

Old sessions saved only a few questions temporarily; new full chat histories are stored locally going forward. Lesson extraction preserves Markdown/code structure, so existing published lesson indexes refresh once. No database volume deletion or paid provider is required.

Evidence: [full verification](contextual-assistant-verification.log), [final Python rerun](contextual-assistant-python-rerun.log), [Python coverage](contextual-assistant-python-coverage.json), [P4 frontend coverage](contextual-assistant-frontend-p4-coverage.json), [full frontend coverage](contextual-assistant-frontend-all-coverage.json).

---


## Frontend design refresh (December 29, 2026)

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
