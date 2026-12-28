# Project 4 — Learning Management System (LMS)

**Team 5:** Sam Kauffman, Taylor Brannon, Nicholas Castelluzzo, Ethan Mouri, Krishna Shivkumar, Ryan Chan.

Project 4 builds on our Project 3 LMS. Students can enroll in courses, study lessons, complete assessments and ask the new **Knowledge Assistant** questions. Teachers manage courses and learning materials, and administrators manage users and reports.

The assistant searches approved training material before answering and links to the sources it uses. This is called RAG (retrieval-augmented generation). All six existing Java microservices, their databases, and the React frontend still work together. The AI runs locally, too — no paid API, cloud account or hosting required.

## 1. Before you start

Install these once on your computer. You can keep using the tools you installed for Project 3.

| Tool | What you need |
| --- | --- |
| [Git](https://git-scm.com/) | Windows: install Git for Windows, which includes Git Bash. |
| [Java JDK 25](https://adoptium.net/) | Select Java 25, not an older JDK. |
| [Docker Desktop](https://www.docker.com/products/docker-desktop/) | Start the app and wait for Docker to be ready. |
| [Node.js 24 LTS](https://nodejs.org/) | Includes npm, used for the frontend. |
| [Python 3.12](https://www.python.org/downloads/) | macOS: install the python3.12 command. Windows: install Python with the launcher (py) and add it to PATH. |
| [Ollama](https://ollama.com/download) | Free local AI model runner. Install the desktop app and make sure the ollama command is available. Optional for offline mode. |

16 GB of system RAM is recommended (AI models also require disk space). The first setup needs internet access for dependencies, Docker images and models. Subsequent runs reuse what is installed unless something is missing or has changed. You do **not** need to install Maven separately.

**Which terminal?**

- **macOS:** use the built-in **Terminal** app (zsh or Bash is fine).
- **Windows:** use **Git Bash** for every Bash command below. In VS Code, open Terminal → New Terminal → select the Git Bash profile. Do not use PowerShell, Command Prompt or WSL for these launchers.

Open the project root (the folder containing this README, pom.xml, frontend and scripts). If you do not have the repository yet, open a terminal in the parent directory and run:

**macOS — Terminal / Windows — Git Bash (same commands)**

```bash
git clone https://github.com/EthanMouri/p4-t5-lms.git
cd p4-t5-lms
```

If you already have a clone, pull the latest code instead. Use your existing SSH URL/account if you configured SSH for GitHub. Do not reclone just to update.

**If you have Project 3 data:** stop its running Java applications and frontend first. Project 4 intentionally uses the same Docker volume names. If those database volumes already exist, copy your own original Project 3 `infrastructure/docker/.env` into the matching Project 4 folder **if it is missing**. This keeps the existing database passwords correct. If this is a fresh installation, the new setup creates random local database passwords for you. Never commit this file.

## 2. Choose how to start

### Option A — Quick setup (recommended)

Open Docker Desktop. From the project root:

**macOS — Terminal**
```bash
bash "scripts/project 4/quick_set_up.sh"
```

**Windows — Git Bash**
```bash
bash "scripts/project 4/quick_set_up.sh"
```

Keep this terminal open. The script:

1. Creates or reuses your database settings, starts MySQL, MongoDB and Kafka and prepares local keys/topics.
2. Builds the Java services and installs Python and frontend dependencies as needed.
3. Starts all eight Java applications (six business services, the configuration server and the API gateway).
4. Starts Ollama if necessary and downloads the two free local models **only if missing**.
5. Starts the Knowledge Assistant and the React frontend.
6. Runs live checks against the actual LMS, including real logins and database-backed features, Kafka, and a chatbot question with a citation. Adds a bundled synthetic training document so you can try the assistant immediately.

Wait for **Project 4 is ready!**. If a live check fails, the script reports the failure and keeps the running applications open for troubleshooting. Open [http://localhost:5173](http://localhost:5173).

The first AI download can take a while. On later runs, the setup skips unchanged installed Python/npm packages, reuses Maven and Docker caches, and skips models that are already installed. Java is rebuilt to include your latest code. Empty databases receive Project 3's existing seed data; existing records are kept.

### Option B — Individual scripts (for development or a demonstration)

Use this if you want to stop and restart individual services independently. Do not run it alongside quick setup.

Run the preparation script first and wait for it to finish.

**macOS — Terminal**
```bash
bash "scripts/project 4/00_prepare.sh"
```

**Windows — Git Bash**
```bash
bash "scripts/project 4/00_prepare.sh"
```

Then open a separate terminal in the project root for each numbered script below. Start them **in order**, waiting for the previous application's startup message before moving on. Keep every service terminal open.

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

Open one more terminal after the frontend starts and run the live checks. This also indexes the sample document.

**macOS — Terminal / Windows — Git Bash**
```bash
bash "scripts/project 4/11_verify_live.sh"
```

The check exits when it finishes; the application terminals remain running.

### Optional: lightweight offline mode

For a laptop with limited memory, the assistant can search documents and return exact excerpts without running an AI model. This is not the full neural AI mode, but is useful for development and testing.

**macOS — Terminal / Windows — Git Bash**

For quick setup:
```bash
bash "scripts/project 4/quick_set_up.sh" --offline
```

For separate terminals, add `--offline` to scripts 00 and 09 only. The other commands stay the same.

The normal mode downloads `qwen2.5:1.5b` for answers and `nomic-embed-text` for document search. They run on your own computer. If you switch modes, reindex your other documents from the assistant; the setup refreshes only its bundled sample.

## 3. Try the chatbot and the LMS

Open [http://localhost:5173](http://localhost:5173) and log in using the existing seeded accounts. These are for local demonstrations only.

| Role | Email |
| --- | --- |
| Student | student@example.com |
| Teacher | teacher@example.com |
| Administrator | admin@example.com |

The original test password is `SecureBank123!` for these three accounts. If you changed the demo passwords, use your current passwords. For automatic live checks, set the corresponding `LMS_STUDENT_PASSWORD`, `LMS_TEACHER_PASSWORD`, or `LMS_ADMIN_PASSWORD` environment variable in your terminal before launching/verifying. Do not put personal passwords in Git.

1. Log in as the student. Open a course, look at its published lessons, assessments, reviews, and notifications.
2. Open **Knowledge Assistant** from the dashboard. Select **General LMS knowledge**, then ask **Java prerequisites?**
3. It should cite the sample training policy and explain that Java requires programming fundamentals and a working JDK. Click the citation to read its source. The sample is fictional training material, not official Revature policy.
4. Ask an unrelated question, such as **Who discovered quantum entanglement?** It should decline if its approved sources do not answer it.
5. Log in as a teacher or administrator. Select one of your courses in the assistant and import a published lesson, or upload an approved PDF, TXT, Markdown or HTML document. Ask questions about that material as a student enrolled in the course.
6. Check that teachers can still manage courses and administrators can still view reports. Students should not be able to upload global training documents or read restricted course material.

Only approved documents are indexed. Existing LMS lessons are not automatically copied; a course owner or admin must select the published lessons to import. That keeps private learner records and assessments out of the chatbot.

## 4. Run the automated tests and coverage

The live checks in step 2 prove the services can communicate with real local data. The coverage tests are separate.

To run **all** tests, stop quick setup or all the individual application terminals with Ctrl+C. Leave Docker Desktop running. Use a terminal at the project root:

**macOS — Terminal / Windows — Git Bash**
```bash
bash "scripts/project 4/12_run_tests.sh"
```

This uses the existing Java/Docker integration verification and measures line and branch coverage for the six business services, the whole React frontend, and Project 4 Python modules. It also checks that the frontend builds. Both line and branch gates require at least 95%. It can take several minutes.

For only the full frontend and AI Python tests (no real Java/Docker integration):

**macOS — Terminal / Windows — Git Bash**
```bash
bash "scripts/project 4/12_run_tests.sh" --frontend-ai-only
```

The latest measured application results are:

| Area | Line coverage | Branch coverage |
| --- | ---: | ---: |
| Entire frontend | 98.69% | 95.97% |
| Project 4 Python | 99.86% | 98.73% |

See [verification results](project4/verification/RESULTS.md), including the new launcher and chatbot checks. The original Java coverage gate and live Ollama checks still need to be run on a real configured laptop. Test logs go to `.local-development/project4-verification/` and `.local-development/final-integration-verification/`. The frontend HTML report is `frontend/coverage/index.html`.

## 5. Stop the app or fix common issues

- **Stop quick setup:** press Ctrl+C in its terminal. It stops the applications it started. For separate terminals, stop each with Ctrl+C. Docker and saved data are kept.
- **Stop Docker without deleting data:**

  **macOS — Terminal / Windows — Git Bash**
  ```bash
  cd infrastructure/docker
  docker compose down
  cd ../..
  ```

- **A port is already in use:** stop the earlier Project 3 or 4 process, then retry.
- **Database passwords are missing or incorrect:** reuse the original `infrastructure/docker/.env` for existing volumes. Never delete volumes to fix a password issue.
- **Service does not start:** check `.local-development/logs/` (quick setup) or the service's own terminal (individual scripts). Make sure Docker and the configuration server are running.
- **Chatbot does not answer:** check that Ollama is running, the models are downloaded and the selected course has indexed documents. A small local model may abstain even on relevant material. Try the question again or use the offline mode to isolate model issues.
- **Live verification fails:** read the failing check. If you changed or removed the original seed accounts/courses, tests based on those records may fail even when the services are healthy. Use the individual scripts to debug.
- **On Windows:** use Git Bash, not WSL, and install Python 3.12 with the Windows launcher. The new scripts handle the known Git Bash container-path and Python-command issues.

The setup never removes database volumes, local keys or assistant documents. Do not run the old Project 2 monolith on port 8080.

## 6. Project 4 team modules

| Folder | Responsibility |
| --- | --- |
| `project4/module1_ingestion/` | Read and index approved documents |
| `project4/module2_embeddings/` | Break documents into searchable pieces and create embeddings |
| `project4/module3_retrieval/` | Store documents and find relevant evidence |
| `project4/module4_rag/` | Create grounded answers and citations |
| `project4/module5_api/` | Chatbot API and frontend connection |
| `project4/module6_evaluation/` | LMS permissions, evaluation and monitoring |

Each module remains in its own folder. For deeper technical details, see the [Project 4 developer guide](project4/README.md) and the [Project 3 reference](docs/Project3-Reference.md).
