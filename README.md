# TASKFORGE AI — Intelligent Coding Task Generation & Validation Platform

**TASKFORGE AI** transforms existing software repositories into realistic, self-contained coding challenges complete with structured requirements, verified reference implementations, automated test suites, isolated execution validation, and transparent quality, diversity, and reliability analytics.

---

## Key Capabilities

1. **Repository Inspection & Architecture Mapping** — Read-only scanning of files, languages, dependencies, entry points, API endpoints, database models, existing tests, and extension points (`RepositoryAnalyzer`, `FileScanner`, `DependencyAnalyzer`, `ArchitectureMapper`, `CodebaseReportGenerator`).
2. **Intelligent Coding Opportunity Detection** — AST-based & structural detection across 8 categories: missing functionality, incomplete implementations, repeated patterns, error-handling gaps, missing validation, performance opportunities, missing test coverage, and refactoring candidates.
3. **AI Coding Task Generator** — Generates 14-field structured coding challenges across 9 categories and 3 difficulty levels (`easy`, `medium`, `hard`) with strict completeness and contradiction validation (`TaskValidator`).
4. **Reference Solution Generator** — Produces working reference implementations verified in an isolated temporary copy for compilation, import resolution, scope compliance, and symbol preservation.
5. **Automated Test Generation** — Generates `pytest`, `vitest`, and `playwright` tests with full requirement-to-test traceability coverage reports.
6. **Isolated Execution & Validation Engine** — Executes static analysis (`ruff`), compilation (`compileall`), and tests (`pytest`) inside an isolated workspace (Docker container or sanitized subprocess) and always destroys the temporary workspace afterward.
7. **Task Quality & Diversity Engine** — Evaluates TF-IDF semantic similarity, duplicate detection, file/category/difficulty variation, per-task quality, and execution-evidence-backed reliability.
8. **Glassmorphism Developer Dashboard** — Next.js App Router + TypeScript + Tailwind CSS + Framer Motion + Recharts UI with 8 interactive sections backed by live FastAPI & SQLAlchemy APIs.

---

## Quickstart

### 1. Backend (FastAPI)

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend (Next.js)

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000` in your browser.

### 3. Docker Compose

```bash
cp .env.example .env
docker compose up --build
```

---

## Demo Workflow

1. Open **Repository Analyzer** in the dashboard and connect a local path (e.g., `./examples/ecommerce-app`), a GitHub URL, or upload a `.zip` archive.
2. Open **Task Generator**, choose quantity, difficulty, and category, and generate validated tasks.
3. Inspect requirements, acceptance criteria, and edge cases in **Task Explorer**.
4. Generate and diff the reference implementation in **Reference Solutions**.
5. Generate automated tests and execute them in an isolated sandbox in **Testing Center**.
6. Review diversity, duplication, and execution-backed reliability in **Quality Analytics** and **Execution History**.

---

## Recorded Benchmark Summary (`python -m app.benchmark`)

Across 3 distinct repository types (`ecommerce-app`, `task-manager-app`, `rest-api-service`) with 3 tasks each and 2 repeated validation runs per task:
- **Total Tasks Generated:** 9 (0 duplicates)
- **Reference Solution Acceptance Rate:** 100.0% (9/9)
- **Isolated Validation Pass Rate:** 100.0% (18/18 runs)
- **Repeated Execution Reproducibility:** 100.0%

See [benchmarks/benchmark_report.md](benchmarks/benchmark_report.md) for full details.

---

## Documentation

- [Architecture Documentation](docs/ARCHITECTURE.md)
- [API Reference](docs/API.md)
- [Installation, Environment & Testing Guide](docs/INSTALLATION_AND_TESTING.md)

---

## Known Limitations

- **Deterministic Local Fallback vs. External LLMs:** When no `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, or `GEMINI_API_KEY` is configured, TASKFORGE AI uses deterministic AST-based synthesis; complex multi-file feature synthesis is richer with a live LLM key configured.
- **Language Depth in Isolated Runner:** Static analysis and isolated test execution currently execute Python (`ruff`, `compileall`, `pytest`) directly; generated JS/TS (`vitest`, `playwright`) test files are generated and syntax-checked, while full Node container test execution requires Docker/Node test runner setup in the target repo.
- **Database Migrations:** Local development auto-creates tables via SQLAlchemy `Base.metadata.create_all`; production deployments using PostgreSQL should pair this with Alembic migrations for schema evolution.
