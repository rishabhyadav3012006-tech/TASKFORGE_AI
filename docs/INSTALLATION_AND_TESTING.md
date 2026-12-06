# Installation, Environment & Testing Guide

## Environment Variables

Copy `.env.example` to `.env` and configure as needed:

| Variable | Default | Description |
|---|---|---|
| `APP_ENV` | `development` | Environment name (`development` \| `production`) |
| `LOG_LEVEL` | `INFO` | Python logging verbosity |
| `SECRET_KEY` | `change-this...` | HMAC secret for signing bearer tokens |
| `DATABASE_URL` | `sqlite:///./taskforge.db` | SQLAlchemy connection string (SQLite or PostgreSQL) |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis URL for background queues/caching |
| `LLM_PROVIDER` | `auto` | `auto`, `openai`, `anthropic`, `gemini`, or `local` |
| `LLM_MODEL` | `gpt-4o-mini` | Target model identifier |
| `LLM_TEMPERATURE` | `0.2` | Sampling temperature |
| `LLM_SEED` | `42` | Deterministic seed where supported |
| `OPENAI_API_KEY` | *(empty)* | Optional OpenAI API key |
| `ANTHROPIC_API_KEY` | *(empty)* | Optional Anthropic API key |
| `GEMINI_API_KEY` | *(empty)* | Optional Google Gemini API key |
| `NEXT_PUBLIC_API_BASE_URL` | `http://localhost:8000` | Public backend URL used by the Next.js frontend |

## Running Tests & Quality Checks

### Backend

```bash
cd backend
python -m ruff check app tests
python -m pytest -v
```

### Benchmark Suite

```bash
cd backend
python -m app.benchmark
```

### Frontend

```bash
cd frontend
npm run lint
npm run build
```
