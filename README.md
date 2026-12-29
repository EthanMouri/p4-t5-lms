# Project 4 — Learning Management System (LMS)

**Team 5:** Sam Kauffman, Taylor Brannon, Nicholas Castelluzzo, Ethan Mouri, Krishna Shivkumar, Ryan Chan.

Project 4 builds on Project 3's LMS. Students can enroll in courses, study lessons, complete assessments and ask the **Knowledge Assistant** questions. Teachers manage course content, and administrators manage users and reports.

The assistant uses RAG: it searches approved course material and cites the sources used in its answers. All six Java microservices, the React frontend, and the AI run locally. No paid API, cloud account or hosting is required.

## 1. Before you start

Install these tools once. Reuse the ones you already installed for Project 3.

| Tool | Requirement |
| --- | --- |
| [Git](https://git-scm.com/) | On Windows, install Git for Windows (includes Git Bash). |
| [Java](https://adoptium.net/) | JDK 25 |
| [Docker Desktop](https://www.docker.com/products/docker-desktop/) | Open it before starting the LMS. |
| [Node.js](https://nodejs.org/) | 24 LTS (includes npm) |
| [Python](https://www.python.org/downloads/) | 3.12; on Windows, include the Python launcher and PATH option. |
| [Ollama](https://ollama.com/download) | Free local AI runner (optional in offline mode). |

16 GB of RAM is recommended. The first run needs internet to download missing dependencies and models. Later runs reuse them. Maven is included in the project.

**Which terminal?** Use **Terminal** on macOS and **Git Bash** on Windows for every command in this README. In VS Code on Windows, select Git Bash as the terminal profile, not PowerShell, Command Prompt or WSL.

Open a terminal in the project root (the folder containing `pom.xml`, `frontend` and `scripts`). If you haven't cloned it yet:

**macOS — Terminal / Windows — Git Bash**
```bash
git clone https://github.com/EthanMouri/p4-t5-lms.git
cd p4-t5-lms
```

If you already cloned the repository, use that copy and pull updates instead. Your existing SSH remote also works.

**Already have Project 3 data?** Stop its running applications. If the Docker database volumes already exist, keep the original database passwords: copy your Project 3 `infrastructure/docker/.env` to the same location in Project 4 if it is missing. Never commit this file or delete database volumes to fix a password problem.

## 2. Start the application

### Option A: Quick setup (recommended)

Open Docker Desktop, then run one command from the project root.

**macOS — Terminal**
```bash
bash "scripts/project 4/quick_set_up.sh"
```

**Windows — Git Bash**
```bash
bash "scripts/project 4/quick_set_up.sh"
```

The script prepares the databases, starts the six services, configuration server, gateway, AI and frontend. It indexes existing published lessons, loads the sample training policy, and checks that everything works together.

The first model download and initial lesson indexing may take a few minutes. Later runs reuse installed packages, Docker images, local models and unchanged lesson embeddings.

Wait for **Project 4 is ready!**, then visit [http://localhost:5173](http://localhost:5173). Keep the terminal open.

### Option B: Individual scripts

Use this option if you want to restart or debug individual services. Do not run it alongside quick setup.

Start Docker Desktop. Run preparation first and wait for it to finish.

**macOS — Terminal / Windows — Git Bash**
```bash
bash "scripts/project 4/00_prepare.sh"
```

Open a separate terminal at the project root for each numbered command. Start them in order and wait for each service to start before continuing. Keep the service terminals open.

**macOS — Terminal / Windows — Git Bash (same commands)**

| Order | Command | Port |
| --- | --- | ---: |
| 1 | `bash "scripts/project 4/01_configuration_server.sh"` | 8888 |
| 2 | `bash "scripts/project 4/02_identity_service.sh"` | 8081 |
| 3 | `bash "scripts/project 4/03_course_service.sh"` | 8082 |
| 4 | `bash "scripts/project 4/04_content_service.sh"` | 8083 |
| 5 | `bash "scripts/project 4/05_enrollment_assessment_service.sh"` | 8084 |
| 6 | `bash "scripts/project 4/06_review_service.sh"` | 8085 |
| 7 | `bash "scripts/project 4/07_notification_reporting_service.sh"` | 8086 |
| 8 | `bash "scripts/project 4/08_api_gateway.sh"` | 8080 |
| 9 | `bash "scripts/project 4/09_knowledge_assistant.sh"` | 8087 |
| 10 | `bash "scripts/project 4/10_frontend.sh"` | 5173 |

Run the last script in another terminal. It indexes existing published lessons and checks the LMS and chatbot.

**macOS — Terminal / Windows — Git Bash**
```bash
bash "scripts/project 4/11_verify_live.sh"
```

Visit [http://localhost:5173](http://localhost:5173).

### Optional: Offline mode

On laptops with less memory, offline mode searches and quotes documents without loading Ollama. It is not the full AI mode.

**macOS — Terminal / Windows — Git Bash**
```bash
bash "scripts/project 4/quick_set_up.sh" --offline
```

For individual scripts, add `--offline` to steps 00 and 09 only. Normal mode uses the free local **`qwen2.5:7b`** and `nomic-embed-text`. The stronger chat model is downloaded once. Existing models and dependencies are reused on later runs. If the 7B model is too slow or your laptop runs out of memory, use the smaller 3B model instead:

**macOS — Terminal / Windows — Git Bash**
```bash
P4_LLM_MODEL=qwen2.5:3b bash "scripts/project 4/quick_set_up.sh"
```

Switching embedding modes refreshes lesson embeddings automatically; reindex manually uploaded documents when changing embedding mode. Changing only the chat model does not require new embeddings.

## 3. Try the LMS and chatbot

Sign in with the existing local demo accounts:

| Role | Email |
| --- | --- |
| Student | student@example.com |
| Teacher | teacher@example.com |
| Administrator | admin@example.com |

Original demo password: `SecureBank123!`. If you changed the demo passwords, use your current ones. For the startup checks, set `LMS_ADMIN_PASSWORD`, `LMS_TEACHER_PASSWORD` or `LMS_STUDENT_PASSWORD` as needed in your launching terminal. Never commit passwords.

**Students**

1. Open a published course or lesson. Click the circular **robot button** at the bottom right.
2. Ask a question. No course or lesson selection is required: the assistant searches published material you have access to. Follow-up questions keep the active topic. Named comparisons look for material about both subjects. Ask for examples, explanations, code or a comparison table.
3. Try: “Explain integer division and why it matters,” “Give me an example,” “List the key points of this module,” or “What assessments do I have coming up?” Try “Create a study guide for Filtering and Missing Values — Module Challenge.” You can also ask which assessments have passed their deadline or are due in the next seven days, whether deadlines are tied, or request a study plan for your earliest upcoming assessment. Plans shorten to fit the deadline. Ask what to study in two hours to get a focused review of that same assessment's module. Guides use the module's published teaching material, never assessment questions or answer keys. Study guides are checked for repeated sections, question/answer pairs, and incomplete source excerpts. Ask a new named topic or say “Switch topics” to change subjects. Incomplete or clearly unsupported responses are retried.
4. Click a citation to read its source. Click **Chat history** to reopen or delete a saved conversation; **New conversation** starts a fresh chat. Ask “Summarize everything we just discussed” for distinct key takeaways of actual previous supported replies, not a new lesson search. Existing saved replies stay as originally written; try a new conversation when testing fixes.
5. Assessment recommendations show the next five items by default; ask “List all upcoming assessments” to see the complete list. Relevant approved global LMS documents, such as prerequisites and policies, are searched automatically. Unsupported topics may be declined. The assistant is hidden on assessment pages.

**Teachers and administrators**

- Existing published lessons are automatically indexed during setup.
- When publishing a lesson, **Include this lesson in the AI assistant when published** is checked by default. Uncheck it to exclude the lesson.
- To change the decision later, open the assistant, expand **Assistant settings**, and select the course to manage. Check or uncheck a published lesson without editing or republishing it.
- Drafts, assessments, practice questions, self-check answers, practice solutions and private learner records are not indexed. Excluding a lesson removes its indexed content, not the lesson itself.
- Approved PDF, TXT, Markdown and HTML documents can still be added in Assistant settings. Only admins manage general LMS documents. Never upload assessment questions, keys or private learner data.

Newly published or updated lessons are indexed automatically. Indexing preferences, indexed documents and new chat history are stored locally on each teammate's laptop. Old versions did not save full conversations, so those cannot be recovered. The first startup after this update refreshes affected lesson indexes to remove practice questions, self-check answers and answer-choice comparison tables. Old chat citations to changed lessons may become unavailable; start a new chat to test. No database reset or new model download is required.

## 4. Run tests and check coverage

Stop application terminals with Ctrl+C. Keep Docker Desktop running.

**macOS — Terminal / Windows — Git Bash**

Run all tests, including Java/Docker integration:
```bash
bash "scripts/project 4/12_run_tests.sh"
```

Run just the complete frontend and Python assistant tests:
```bash
bash "scripts/project 4/12_run_tests.sh" --frontend-ai-only
```

Both line and branch coverage must reach at least 95%. Latest results: frontend **98.75% lines / 96.05% branches**; AI Python **99.78% lines / 98.80% branches**. The Java/Docker live checks must still be run on a configured laptop. See [verification results](project4/verification/RESULTS.md) for the latest measurements. Test reports are saved under `.local-development/project4-verification/`; the frontend HTML report is `frontend/coverage/index.html`.

## 5. Stop or troubleshoot

- **Stop:** Ctrl+C in the quick setup terminal or each service terminal. Saved data stays.
- **Stop Docker:** From the project root, run (macOS Terminal or Windows Git Bash):
  ```bash
  cd infrastructure/docker
  docker compose down
  cd ../..
  ```
- **Port already in use:** stop the old Project 3/4 process.
- **Existing database error:** reuse the original Docker `.env`. Do not delete volumes.
- **Service failed:** check its terminal or `.local-development/logs/` during quick setup.
- **Assistant failed:** check that Ollama is running and the lesson is published and enabled. Try offline mode if the local model is struggling.
- **Live check failed:** read the reported failure, then rerun step 11 after fixing the issue.

## 6. Project 4 modules

| Folder | Responsibility |
| --- | --- |
| `project4/module1_ingestion/` | Read and index approved material |
| `project4/module2_embeddings/` | Split and convert text into searchable vectors |
| `project4/module3_retrieval/` | Store documents, lesson preferences and find relevant material |
| `project4/module4_rag/` | Answer questions using evidence and citations |
| `project4/module5_api/` | Chatbot API and frontend connection |
| `project4/module6_evaluation/` | LMS permissions, testing and monitoring |

**Frontend styling:** Shared colors, spacing, typography and control sizes are defined in `frontend/src/styles/design-tokens.css`. Reuse these values when styling pages so the LMS remains consistent.

The six modules remain separate. See the [developer guide](project4/README.md) for more detail and the [Project 3 reference](docs/Project3-Reference.md) for the original application.
