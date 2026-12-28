# Evaluation and P3 integration

Replace p3_client.py and metrics.py; keep P3Client.authenticate, courses, require_course, published_lessons, published_lesson and Metrics interface. Use existing P3 APIs, not database access, and fail closed. questions.json is the shared offline evaluation fixture; monitoring config is optional local tooling.

See [Project 4 README](../README.md) for the team contracts. Shared tests are under project4/tests. Run the P4-only coverage gate after replacement.
