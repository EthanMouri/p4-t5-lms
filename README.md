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

For individual scripts, add `--offline` to steps 00 and 09 only. Normal mode uses the free local `qwen2.5:1.5b` and `nomic-embed-text` models. Switching modes refreshes lesson embeddings automatically; reindex any manually uploaded documents in the assistant.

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
2. Ask something about your lesson in the sidebar. The correct course is selected automatically from a course or lesson page.
3. Click a citation to read the source. Multi-part questions are supported; questions without supporting material are declined.
4. Select **General LMS knowledge** and ask **Java prerequisites?** to test the bundled fictional training policy.
5. Open an assessment. The chatbot button and sidebar are not available on assessment pages.

**Teachers and administrators**

- Existing published lessons are automatically indexed during setup.
- When publishing a lesson, **Include this lesson in the AI assistant when published** is checked by default. Uncheck it to exclude the lesson.
- To change the decision later, open the assistant, select the course and expand **Assistant settings**. Check or uncheck a published lesson without editing or republishing it.
- Drafts, assessments, practice solutions and private learner records are not indexed. Excluding a lesson removes its indexed content, not the lesson itself.
- Approved PDF, TXT, Markdown and HTML documents can still be added in Assistant settings. Only admins manage general LMS documents.

Newly published or updated lessons are indexed automatically. Indexing preferences and the assistant's data are stored locally on each teammate's laptop.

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

Both line and branch coverage must reach at least 95%. Latest results: frontend **98.71% lines / 95.94% branches**; AI Python **100% lines / 100% branches**. The Java/Docker live checks must still be run on a configured laptop. See [verification results](project4/verification/RESULTS.md) for the latest measurements. Test reports are saved under `.local-development/project4-verification/`; the frontend HTML report is `frontend/coverage/index.html`.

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
