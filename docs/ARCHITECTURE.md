# Architecture Documentation

## Pipeline Overview

```
Repository Input (Local Path / GitHub URL / ZIP Archive)
  │
  ▼
Phase 1: RepositoryAnalyzer (FileScanner + DependencyAnalyzer + ArchitectureMapper + CodebaseReportGenerator)
  │
  ▼
Phase 2: OpportunityDetector (Python AST + JS/TS Structural + Architectural Gap Detectors)
  │
  ▼
Phase 3: TaskGenerator + TaskValidator (LLM Abstraction Layer + Deterministic Fallback + Contradiction Rejection)
  │
  ▼
Phase 4: ReferenceSolutionGenerator + SolutionVerifier (Temp-Workspace Compilation, Imports & Symbol Preservation)
  │
  ▼
Phase 5: AutomatedTestGenerator (pytest / vitest / playwright + Requirement Traceability Matrix)
  │
  ▼
Phase 6: IsolatedExecutionEngine (Temp Workspace -> Patch -> Ruff -> Compile -> Pytest -> Destroy Workspace)
  │
  ▼
Phase 7: QualityDiversityEngine (TF-IDF Cosine Similarity, Shannon Entropy, Execution-Backed Reliability)
  │
  ▼
Phase 8 & 9: Next.js Glassmorphism Dashboard + FastAPI + Normalized SQLAlchemy Database (10 Tables)
```

## Database Schema (Normalized 10-Table Design)

1. `users` — Registered accounts (`id`, `email`, `full_name`, `password_hash`, `role`, `is_active`, `created_at`).
2. `repositories` — Analyzed repositories (`id`, `owner_id` FK, `name`, `source_type`, `source_location`).
3. `repository_analyses` — Phase 1 reports (`id`, `repository_id` FK, `architecture_style`, `total_files`, `total_lines`, `report_json`).
4. `tasks` — Generated challenges (`id`, `repository_id` FK, `title`, `category`, `difficulty`, `estimated_completion_minutes`, `task_json`).
5. `requirements` — Normalized functional, technical, acceptance criteria, edge-case, and testing requirements (`id`, `task_id` FK, `requirement_type`, `description`).
6. `reference_solutions` — Reference implementations (`id`, `task_id` FK, `accepted`, `explanation`, `solution_json`).
7. `test_cases` — Individual test case metadata (`id`, `task_id` FK, `name`, `test_type`, `scenario_category`, `covered_requirements`).
8. `test_executions` — Generated test suites and coverage percentages (`id`, `task_id` FK, `requirement_coverage_pct`, `suite_json`).
9. `validation_results` — Isolated validation outcomes (`id`, `task_id` FK, `solution_id`, `suite_id`, `status`, `pass_rate_pct`, `duration_ms`, `result_json`).
10. `quality_metrics` — Diversity & reliability evaluation snapshots (`id`, `repository_name`, `diversity_score`, `average_quality_score`, `reliability_score`, `duplicate_count`).

## Isolation & Security Model

- **Read-Only Analysis:** `RepositoryAnalyzer` and `OpportunityDetector` never write to the target repository.
- **Isolated Validation:** `IsolatedExecutionEngine` copies the repository into a fresh `tempfile.mkdtemp` workspace, strips host secrets (`OPENAI_API_KEY`, `SECRET_KEY`, etc.) from the subprocess environment, enforces timeouts, supports Docker `--network none --memory <N>m --cpus 1` isolation, and always destroys the temporary workspace in a `finally` block.
- **API Security:** PBKDF2-HMAC-SHA256 password hashing, signed HMAC-SHA256 bearer tokens, ownership authorization checks (`403 Forbidden`), security response headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`), and sanitized 500 error responses.
