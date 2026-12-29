# Evaluation and P3 integration

Replace p3_client.py and metrics.py; keep P3Client.authenticate, courses, require_course, published_lessons, published_lesson and Metrics interface. Use existing P3 APIs, not database access, and fail closed. Preserve fenced code/indentation from published lesson text. Course-module metadata may contain the viewer's assessment availability and deadline summaries only; do not load question banks or correct answers. questions.json is the shared offline evaluation fixture; monitoring config is optional local tooling.

See [Project 4 README](../README.md) for the team contracts. Shared tests are under project4/tests. Run the P4-only coverage gate after replacement.
