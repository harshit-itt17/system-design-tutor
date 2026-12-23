# Run guide

How to run the System Design Tutor on your own machine, from a fresh copy of the code to a working UI at
<http://localhost:8501>. Every step has the command for **Windows (PowerShell)** and **macOS / Linux (bash)**. Run
all commands from the project folder (the one with `requirements.txt`).

There are two ways to run it:

- **[Option A: Docker only](#option-a-docker-only)**: one command, nothing else to install. Best if you only want to
  use the app.
- **[Option B: local Python](#option-b-local-python-development)**: a virtual environment on your machine, with
  Postgres in Docker. Best for development, debugging and running the tests.

## What you need

| Tool | Needed for | Check it with |
| --- | --- | --- |
| Docker Desktop (with Compose v2) | Postgres + pgvector (both options), the whole app (option A) | `docker --version` and `docker compose version` |
| Python 3.12 | Option B | Windows: `py -3.12 --version`, macOS/Linux: `python3.12 --version` |
| Graphviz | Option B: draws the topic map as an image (the page falls back to an in-browser drawing without it) | `dot -V` |
| An LLM | Lessons, chat and question generation | see [Choose an LLM](#choose-an-llm) |

Install Graphviz with `winget install graphviz` (Windows), `brew install graphviz` (macOS) or
`sudo apt install graphviz` (Debian/Ubuntu). Open a new terminal afterwards so `dot` is on your PATH.

## Choose an LLM

Pick one and put its settings in `.env` (created in the steps below).

| Provider | Put in `.env` | Notes |
| --- | --- | --- |
| **Groq** (recommended, free tier) | `LLM_PROVIDER=groq` and `GROQ_API_KEY=gsk_...` | Get a key at <https://console.groq.com/keys>. Uses `openai/gpt-oss-120b`. |
| **No LLM** | `LLM_PROVIDER=offline` | Runs without a key: lessons and chat replies are passages quoted from the books; no questions are generated. |
| **Ollama** (local) | `LLM_PROVIDER=openai_compatible`, `LLM_MODEL=llama3.1:8b` | Needs a GPU in practice. From Docker use `OPENAI_COMPATIBLE_BASE_URL=http://host.docker.internal:11434/v1`; from option B use `http://localhost:11434/v1`. |
| Gemini / AWS Bedrock | `LLM_PROVIDER=gemini` + `GEMINI_API_KEY`, or `LLM_PROVIDER=bedrock` + AWS credentials | See the README's model table. |

Also set **`BOOTSTRAP_ADMIN_PASSWORD`** in `.env`: the `admin` account is created with it the first time the API
starts. Sign-in is always required.

`.env` holds only secrets and per-machine values. Fixed behaviour (mastery threshold, session length, library
limits, timeouts, default models) lives in `app/constants/`; see [Configuration](#configuration).

---

## Option A: Docker only

```powershell
# Windows (PowerShell)
Copy-Item .env.example .env
notepad .env                      # LLM settings and BOOTSTRAP_ADMIN_PASSWORD
docker compose up --build
```

```bash
# macOS / Linux
cp .env.example .env
nano .env                         # LLM settings and BOOTSTRAP_ADMIN_PASSWORD
docker compose up --build
```

The first start takes a few minutes: it builds the image, starts Postgres, then a one-shot `init` service creates
the tables and loads the curriculum (10 topics, 6 prerequisite links, 50 questions). When the logs settle, open
**<http://localhost:8501>** (UI) and <http://localhost:8000/docs> (API), sign in as `admin`, and upload a book on the
**Library** page (see [Add your books](#add-your-books)).

Stop with `Ctrl+C`, or `docker compose down` from another terminal. Your data is kept in a Docker volume;
`docker compose down -v` deletes it and the next start seeds a fresh database.

Postgres is published on `127.0.0.1:5433`, the API on 8000 and the UI on 8501. If one of those ports is taken,
stop whatever holds it or change the left-hand port in `docker-compose.yml`.

---

## Option B: local Python (development)

### 1. Create the virtual environment and install dependencies

```powershell
# Windows (PowerShell)
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
```

```bash
# macOS / Linux
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
```

`requirements-dev.txt` installs the pinned runtime set from `requirements.txt` plus the test and lint tools. If
PowerShell refuses to run `Activate.ps1`, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once.

### 2. Start Postgres with pgvector

```bash
docker compose up -d db
```

This publishes Postgres on `127.0.0.1:5433`.

### 3. Create `.env`

```powershell
Copy-Item .env.example .env       # Windows
```

```bash
cp .env.example .env              # macOS / Linux
```

Then edit `.env`:

- `DATABASE_URL=postgresql+psycopg://tutor:tutor@127.0.0.1:5433/tutor` (the example value). Keep `127.0.0.1`: on
  Windows `localhost` resolves to IPv6 first, Docker listens on IPv4 only, and every connection then hangs for about
  30 seconds before falling back.
- The LLM settings from [Choose an LLM](#choose-an-llm), and `BOOTSTRAP_ADMIN_PASSWORD`.
- For Ollama, set `OPENAI_COMPATIBLE_BASE_URL=http://localhost:11434/v1` (the example value is for Docker).

### 4. Initialise the database (once; safe to re-run)

```bash
python -m scripts.init_app
```

This creates the tables and loads the curriculum. It ends with a line like
`Seed: {'concepts': 10, 'edges': 6, 'questions': 50}`. The local embedding model (about 130 MB) is downloaded into
`data/models` the first time a book is embedded.

### 5. Start the API (terminal 1)

```bash
python -m uvicorn app.main:app --port 8000
```

Wait for `Tutor ready: llm=... embeddings=...`. Check it from another terminal:

```bash
curl http://127.0.0.1:8000/api/v1/health          # prints {"status":"ok"}
```

### 6. Start the UI (terminal 2, with the venv activated)

```powershell
# Windows (PowerShell)
$env:TUTOR_API_BASE_URL = "http://127.0.0.1:8000"
$env:PYTHONPATH = "."
python -m streamlit run ui/streamlit_app.py --server.port 8501
```

```bash
# macOS / Linux
TUTOR_API_BASE_URL=http://127.0.0.1:8000 PYTHONPATH=. python -m streamlit run ui/streamlit_app.py --server.port 8501
```

Open **<http://localhost:8501>**. In VS Code you can view it in a tab: `Ctrl+Shift+P` -> **Simple Browser: Show** ->
`http://localhost:8501`.

### Run from VS Code instead (steps 5-6 in one click)

Open the **project folder** in VS Code (`File` -> `Open Folder`), then in **Run and Debug** (`Ctrl+Shift+D`) pick
**Tutor: API + UI** and press **F5**. The launch config uses `.venv\Scripts\python.exe` (Windows); on macOS/Linux
change it to `.venv/bin/python` in `.vscode/launch.json` and `.vscode/settings.json`.

---

## Add your books

Lessons and chat are grounded only in books in the library: at most 5, each a PDF, Markdown or text file up to
100 MB. Sign in as `admin`, open **Library**, choose the file and type its title **as it appears in the book**.

The upload is checked in two steps:

1. **At once**: file type, size, empty file, a free slot, and whether the same title or the same file is already
   loaded. A problem here is shown straight away.
2. **In the background**: the book is read, its typed title is compared with the PDF's metadata title or first
   pages, it is compared with the loaded books (80% of passages the same means the same book), and it must mention
   at least 3 curriculum topics. Then it is split into passages and embedded. Press **Refresh** to follow it from
   *queued* and *processing* to **ready**, or to **rejected** with the reason.

Tables of contents, copyright and index pages, and the reference lists at the end of chapters are not stored.
**Remove** deletes a book and its passages (after a confirmation); **Dismiss** clears a rejected upload.

From the terminal, with the same checks (processed straight away):

```powershell
python -m scripts.ingest_book "C:\books\ddia.pdf" --title "Designing Data-Intensive Applications"
```

## Use it

1. **Sign in** as `admin`, upload a book (above), then open **Curriculum review**: retire or re-activate topics and
   prerequisite links, approve or reject questions, and use **Generate questions with the Quizzer** to write new
   ones for a topic (they appear under *Waiting for review*).
2. **Sign out** and **Create account** as a learner.
3. **Learn**: click **Start learning**. Each question shows its difficulty. A new topic starts with a question; a
   wrong answer leads to feedback naming the misconception, a lesson with citations and, if needed, probe questions
   on earlier topics that end in a diagnosis of the root gap. Ask questions in the chat box at any time.
4. **Chat** (questions answered from the books), **Progress** (mastery, attempts, mastered count, topic map) and
   **History** (past sessions; resume an unfinished one).

---

## Tests and checks

```bash
pytest -m "not integration"       # unit tests, no services needed
```

Integration tests need a Postgres with pgvector; they create and drop a separate `tutor_test` database on it:

```powershell
$env:TEST_DATABASE_URL = "postgresql+psycopg://tutor:tutor@127.0.0.1:5433/tutor_test"; pytest     # Windows
```

```bash
TEST_DATABASE_URL=postgresql+psycopg://tutor:tutor@127.0.0.1:5433/tutor_test pytest                # macOS / Linux
```

Lint, format and types (the same checks pre-commit runs):

```bash
ruff check . ; black --check app ui scripts tests ; isort --check app ui scripts tests ; mypy app ui scripts
```

## Configuration

| Where | What | Example |
| --- | --- | --- |
| `.env` | Secrets and per-machine values | `GROQ_API_KEY`, `DATABASE_URL`, `LLM_PROVIDER`, `BOOTSTRAP_ADMIN_PASSWORD` |
| `app/constants/tutoring.py` | Learning policy | `MASTERY_THRESHOLD`, `PROBE_SKIP_CONFIDENCE`, `SESSION_TURN_BUDGET`, `MAX_QUESTIONS_PER_CONCEPT` |
| `app/constants/content.py` | Library rules and chunking | `MAX_BOOKS`, `MAX_BOOK_UPLOAD_MB`, `PASSAGE_OVERLAP_LIMIT`, `MIN_TOPICS_COVERED` |
| `app/constants/curriculum.py` | Question generation | `LOW_QUESTION_BANK`, `QUESTIONS_PER_GENERATION`, `MAX_PENDING_QUESTIONS_PER_CONCEPT` |
| `app/constants/retrieval.py` | Search | `CANDIDATES_PER_RETRIEVER`, `RRF_K` |
| `app/constants/auth.py` | Sign-in | `JWT_ACCESS_TOKEN_MINUTES`, `LOGIN_MAX_FAILURES`, password and username limits |
| `app/constants/model_providers.py` | LLM timeouts, retries, default models | `LLM_TIMEOUT_SECONDS` |
| `app/seed/curriculum.yaml` | Topics, links, questions | each topic's `keywords`, each question's `difficulty` |
| `ui/constants.py` | Numbers the UI needs up front | mirrors of the backend settings named in each comment |

Restart the API after changing any of these.

## Reset or stop

```bash
docker compose down -v            # deletes the database; the next start seeds a fresh one
```

Stop the API and UI with `Ctrl+C` in their terminals. After a reset, upload your books again.

## Troubleshooting

| Symptom | Cause and fix |
| --- | --- |
| API exits with `PoolTimeout: couldn't get a connection after 30.00 sec` | `DATABASE_URL` uses `localhost` on Windows. Use `127.0.0.1`. Also check the database is up: `docker ps`. |
| `ports are not available` / address in use | Something holds 5433, 8000 or 8501. Stop it, or change the left-hand port in `docker-compose.yml`. |
| "Incorrect username or password" for `admin` | `BOOTSTRAP_ADMIN_PASSWORD` was blank at the first start, or there is a space in the username box. After 5 failures wait 5 minutes. |
| A book is **rejected** | The reason is shown on the Library page: the title does not match the file, it duplicates a loaded book, or it covers too few curriculum topics. |
| A lesson says the topic "isn't covered" | No passage in the library matches the topic. Upload a book that covers it. |
| Generated questions do not appear | They wait under *Waiting for review*; press **Refresh**. If none come, the books may not cover the topic well enough to cite (see the API log). |
| Every reply says "Here is what the sources say..." | The LLM is unreachable or too slow (see the API log). Check the key, or use Groq instead of a CPU-only Ollama. |
| Topic map drawn small or in the browser | Graphviz is not installed or not on PATH. Install it and open a new terminal (`dot -V`). |
| `Activate.ps1 cannot be loaded because running scripts is disabled` | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, then activate again. |
| UI shows "API or database: unreachable" | The API is not running, or `TUTOR_API_BASE_URL` points to the wrong address. |
