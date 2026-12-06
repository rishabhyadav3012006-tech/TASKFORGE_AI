# API Reference

Base URL: `http://localhost:8000` (interactive OpenAPI docs available at `/docs`).

## Authentication

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/auth/register` | Register a user (`email`, `full_name`, `password`) and return bearer token |
| `POST` | `/api/auth/login` | Authenticate user and return bearer token |
| `GET` | `/api/auth/me` | Return authenticated user profile (requires `Authorization: Bearer <token>`) |

## Repositories & Opportunities

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/repositories/analyze` | Analyze a local repository path and persist analysis |
| `POST` | `/api/repositories/upload` | Upload and extract a `.zip` repository archive safely, analyze, and persist |
| `POST` | `/api/repositories/github` | Shallow-clone a public GitHub URL, analyze, and persist |
| `GET` | `/api/repositories/{id}/report` | Retrieve persisted Phase 1 architecture report |
| `POST` | `/api/opportunities/detect` | Run Phase 2 AST & architectural opportunity detection |

## Tasks, Solutions, Tests & Validation

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/tasks/generate` | Generate & validate coding tasks (`count`, `difficulties`, `categories`) and persist |
| `GET` | `/api/tasks` | List persisted tasks (supports `difficulty`, `category`, `repository_id`, `search`) |
| `GET` | `/api/tasks/{id}` | Retrieve a single persisted task |
| `POST` | `/api/tasks/{id}/reference-solution` | Generate, verify, and persist reference solution for task `{id}` |
| `POST` | `/api/tasks/{id}/generate-tests` | Generate & persist automated test suite and traceability report for task `{id}` |
| `POST` | `/api/tasks/{id}/validate` | Execute isolated validation for task `{id}` and persist result |
| `GET` | `/api/tasks/{id}/results` | Retrieve persisted solution, test suite, and validation results for task `{id}` |

## Analytics & Execution History

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/analytics/overview` | Live KPI overview computed from database records |
| `GET` | `/api/analytics/diversity` | Evaluate & persist diversity, quality, and reliability metrics across persisted tasks |
| `POST` | `/api/analytics/evaluate` | Stateless evaluation of a provided task/solution/validation batch |
| `GET` | `/api/executions/history` | Chronological history of isolated validation runs |
