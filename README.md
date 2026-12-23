# System Design Tutor

A Streamlit application that guides people learning system design: how large systems such as online shops, chat
apps and video platforms stay fast and reliable for millions of users. It **checks** what you know before teaching,
teaches from approved books with **cited sources**, and when you get something wrong it **walks the prerequisite
graph** to find the earlier topic you are actually missing (a caching mistake whose real cause is latency vs
throughput), then teaches that first.

- **Quiz sessions** run as a LangGraph workflow: Planner, Content, Quizzer and Diagnoser agents, with an
  Orchestrator that pauses the graph while waiting for the learner and resumes it on their answer.
- **Check first, then teach**: each new topic starts with one question; a lesson follows only after a miss.
- **Mastery** per topic is updated after every answer (Bayesian Knowledge Tracing); 80% counts as mastered.
- **Diagnosis**: after a wrong answer, probe questions test the earlier topics (skipping those at 95% or more) and
  the earliest one failed is named as the root gap and taught next.
- **Questions with difficulty**: every question is EASY, MEDIUM or HARD, and every wrong option names the
  misconception it reveals. Grading is deterministic (the chosen option against the stored answer).
- **Question generation**: the Quizzer writes new questions from the books when a topic runs low, or when an admin
  asks; they wait as *pending* and are only asked once an admin approves them.
- **Validated library** of at most 15 books. Each upload is checked by title, content hash, passage overlap with the
  loaded books and coverage of the curriculum, then split into passages and embedded by a background worker.
  Tables of contents and reference lists are left out.
- **Hybrid search**: Postgres full-text search and pgvector similarity, merged with reciprocal rank fusion. With no
  matching passage the tutor says the topic is not covered instead of guessing.
- **Chat**: ask questions inside a quiz session or on the Chat page, answered from the books with citations.
- **Progress and History** pages; **Curriculum review** and **Library** pages for the admin.
- **Model factory**: Groq, Gemini, AWS Bedrock or any OpenAI-compatible server (Ollama) for the LLM; FastEmbed
  (local), Gemini, Bedrock or OpenAI-compatible for embeddings. Switching is configuration only.
- JWT sign-in with bcrypt passwords and Learner / Admin roles; Langfuse tracing when its keys are set.

## Quick start (Docker)

Step-by-step commands for Windows, macOS and Linux, with troubleshooting: **[docs/RUN_GUIDE.md](docs/RUN_GUIDE.md)**.

```bash
cp .env.example .env
# Put GROQ_API_KEY=... in .env (free tier works), or set LLM_PROVIDER=offline to run without a key.
# Set BOOTSTRAP_ADMIN_PASSWORD=... : the admin account is created with it at the first start.
docker compose up --build
```

Open **<http://localhost:8501>** and sign in as `admin`. The first start runs `init` once: it creates the tables and
loads the curriculum (10 topics, 6 prerequisite links, 50 questions). Then upload a book on the **Library** page:
lessons and chat are grounded in it. API docs: <http://localhost:8000/docs>.

Services: `db` (Postgres 16 + pgvector, published on 127.0.0.1:5433), `init` (one-shot setup, safe to re-run),
`api` (FastAPI), `ui` (Streamlit). Ports are bound to 127.0.0.1 only.

## Choosing models

| `LLM_PROVIDER` | Needs | Default model (`LLM_MODEL` overrides) |
| --- | --- | --- |
| `groq` | `GROQ_API_KEY` | `openai/gpt-oss-120b` |
| `gemini` | `GEMINI_API_KEY` | `gemini-3.8-flash` |
| `bedrock` | AWS credentials (keys or the default chain) | `amazon.nova-lite-v1:0` |
| `openai_compatible` | `OPENAI_COMPATIBLE_BASE_URL` (Ollama, vLLM, LM Studio, OpenAI) | `llama3.1:8b` |
| `offline` | nothing | lessons are quoted from the sources; no question generation |

`FALLBACK_LLM_PROVIDER` / `FALLBACK_LLM_MODEL` name a second provider used when the main one fails. Failed calls are
retried; after that the tutor shows the relevant source passages so the session can continue.

| `EMBEDDING_PROVIDER` | Notes |
| --- | --- |
| `fastembed` (default) | Local CPU, no key, `BAAI/bge-small-en-v1.5`, downloaded once into `data/models` |
| `gemini` | uses `GEMINI_API_KEY` |
| `bedrock` | Amazon Titan embeddings |
| `openai_compatible` | e.g. `nomic-embed-text` on Ollama |
| `hashing` | deterministic, for tests only |

Every vector stores the model that produced it. After switching models run
`docker compose run --rm api python -m scripts.reindex`.

## The library

- PDF, Markdown or text, up to 100 MB; at most 15 books (rejected uploads take no slot).
- Type the book's title as it appears in the file: it is compared with the PDF's metadata title or first pages.
- A book is refused if its title or file is already loaded, or if 80% or more of its passages match a loaded book.
- It must mention at least 3 curriculum topics (each topic's `keywords` in `app/seed/curriculum.yaml`).
- The upload request only runs the quick checks and returns *202 queued*; a background worker reads, checks and
  embeds the book and marks it **ready** or **rejected** (with the reason). Search only uses ready books. Jobs
  interrupted by a restart are resumed at start-up.

From the command line (same checks, processed straight away):

```bash
docker compose run --rm api python -m scripts.ingest_book data/books/ddia.pdf --title "Designing Data-Intensive Applications"
```

## The curriculum

`app/seed/curriculum.yaml` holds the topics (name, level, description, keywords), the prerequisite links and the
question bank (each with a difficulty). `init` loads only entries that are not in the database yet. Admins retire or
re-activate topics and links, and approve or reject questions, on **Curriculum review**.

## API

Swagger at <http://localhost:8000/docs> (off when `ENVIRONMENT=production`). Every route is under `/api/v1`.

| Area | Endpoints |
| --- | --- |
| Health | `GET /health` |
| Auth | `POST /auth/register`, `POST /auth/login`, `GET /auth/me` |
| Learners | `GET /learners` (admin), `GET/PATCH /learners/{id}`, `GET /learners/{id}/mastery` |
| Topics | `GET /concepts`, `GET /concepts/graph` |
| Quiz sessions | `POST /learners/{id}/sessions`, `GET .../sessions`, `GET .../{sid}`, `POST .../{sid}/answers`, `POST .../{sid}/messages`, `POST .../{sid}/end`, `GET .../{sid}/history` |
| Chat | `GET/POST /learners/{id}/conversations`, `GET .../{cid}`, `POST .../{cid}/messages`, `POST .../{cid}/messages/stream` (server-sent events) |
| Curriculum review | `GET /admin/curriculum`, `POST /admin/concepts/{id}/status`, `POST /admin/edges/{id}/status`, `GET /admin/questions`, `POST /admin/questions/{id}/status`, `POST /admin/concepts/{id}/generated-questions` |
| Library | `GET /admin/library`, `POST /admin/books` (file + title), `DELETE /admin/books/{id}` |

## Development

```bash
pip install -r requirements-dev.txt && pre-commit install
pytest -m "not integration"                                                          # no services needed
TEST_DATABASE_URL=postgresql+psycopg://tutor:tutor@127.0.0.1:5433/tutor_test pytest   # + integration (Postgres)
ruff check . && black --check . && isort --check . && mypy app ui scripts
```

Integration tests create and drop a separate `tutor_test` database. Use `127.0.0.1`, not `localhost`: on Windows
`localhost` tries IPv6 first, which Docker does not listen on, and each connection then waits about 30 seconds.

## Project layout

```text
app/
  api/v1/          FastAPI routes (auth, learners, concepts, sessions, chat, admin, health); api/deps.py
  agents/          planner, content, quizzer, diagnoser, chat agents; orchestrator; teaching strategies; prompts
  graph/           the quiz session StateGraph and the chat agent's tool loop
  services/        quiz sessions (tutoring), library, content (search), questions, curriculum, learners, chat, auth
  repositories/    the only database layer (SQLAlchemy 2, recursive CTEs, pgvector)
  model_factory/   LLM and embedding providers behind one interface each
  ingestion/       book reading, chunking, teaching-text filter, upload checks
  models/          db/ (ORM), schemas/ (Pydantic API models), state/ (graph state)
  auth/            JWT, permissions, login throttle
  core/            database, container (dependency wiring), background queue, exceptions
  constants/       every threshold and limit, one module per topic
  seed/            curriculum.yaml
ui/                Streamlit app: views/ (pages), components/, api_client.py, constants.py
scripts/           init_app, ingest_book, reindex
tests/             mirrors app/ (integration tests are marked `integration`)
```

## Content and licences

No book text ships with the project. Lessons and chat use only the books you upload, which stay in your local
database. Use copies you are entitled to use.
