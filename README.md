# Natural Language to SQL with Semantic Caching

Ask questions about a student database in plain English. Gemini converts each question to SQL, and a two-level semantic cache reuses earlier results for repeated or similar questions, so those questions skip the LLM call entirely.

**Stack:** FastAPI, React (Vite), SQLite, Google Gemini, sentence-transformers

## Features

- **Natural language to SQL** using Gemini, with the results shown in a table.
- **Two-level cache** that maps questions to SQL:
  1. **Exact match** on the normalized question (lowercased, punctuation removed).
  2. **Semantic match** using local sentence embeddings (`all-MiniLM-L6-v2`) and cosine similarity.
- **Intent and entity guard** that stops embedding similarity from returning wrong answers (see below).
- **Safe SQL execution:** only a single `SELECT` is allowed, and the database is opened read-only.
- **Live metrics dashboard:** hit rate, per-query latency, Gemini calls avoided and time saved, refreshed after every query.

## How the cache works

```
question
   |
   v
exact match? ---- yes ----> cached SQL
   | no
   v
embed question locally
   |
   v
similar cached question (score >= threshold)
AND same intent AND same entities? ---- yes ----> cached SQL
   | no
   v
call Gemini -> validate and run SQL -> store in cache
```

- The cache stores the **SQL, not the result rows**. The SQL is re-run on every hit, so answers stay correct when the data changes, and running a `SELECT` on SQLite costs nothing.
- Embeddings are computed **on your machine**, so a cache lookup makes no paid API call.
- SQL is cached only after it has passed validation and run successfully.

### Why there is a guard

Embedding similarity alone gave wrong cache hits. In testing, sentence embeddings scored these pairs as very similar:

| Question pair | Similarity |
|---|---|
| "highest marks" vs "lowest marks" | 0.92 |
| "average marks" vs "total marks" | 0.90 |
| "section A" vs "section B" | 0.95 |

A real paraphrase scored lower (0.81), so no threshold could separate them. After the embedding finds a candidate, `cache.py` now requires both questions to have:

- the **same intent**: highest, lowest, average, sum or count, with synonyms such as "top" for highest and "mean" for average;
- the **same entities**: numbers, names and capitalized values, and whatever follows "section", "class" or "grade".

## Benchmark

`backend/benchmark.py` sends a labeled set of 16 questions (new questions, paraphrases and look-alike questions that must not match) and reports the results.

| Metric | Result |
|---|---|
| Cache hit rate | 44% (7 of 16 requests) |
| Correct hit/miss decisions | 94% (15 of 16) |
| Incorrect cache hits | 0 |
| Avg latency, Gemini call | 3004 ms |
| Avg latency, cache hit | 17 ms |

Notes on these numbers:

- They come from a small, hand-built test set, not production traffic. Only 8 of the 16 questions were meant to hit the cache.
- Gemini latency varies a lot between runs (roughly 1 to 7 seconds per call), so the speedup varies too. Rerun the benchmark to get your own figures.
- The one wrong decision is a safe miss: "How many records are present?" does not match "how many students are there" (similarity 0.25). It costs an extra Gemini call but never returns a wrong answer.

## Project structure

```
nl2sql/
├── backend/
│   ├── main.py            # FastAPI app and endpoints
│   ├── cache.py           # exact + semantic cache with the guard
│   ├── llm.py             # Gemini prompt and call
│   ├── db.py              # SQL validation and read-only execution
│   ├── seed_db.py         # creates student.db with sample data
│   ├── benchmark.py       # measures hit rate, latency and accuracy
│   ├── requirements.txt
│   └── .env.example
└── frontend/
    └── src/
        ├── App.jsx        # UI, metrics dashboard, query history
        └── App.css
```

## Setup

You need Python 3.11 or newer, Node.js, and a Gemini API key from Google AI Studio.

### Backend

```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
Copy-Item .env.example .env     # macOS/Linux: cp .env.example .env
```

Open `.env` and set your key:

```
GOOGLE_API_KEY=your_key_here
GEMINI_MODEL=gemini-3.5-flash-lite
SIMILARITY_THRESHOLD=0.65
```

Create the sample database and start the server:

```powershell
python seed_db.py
uvicorn main:app --reload
```

The API runs at http://127.0.0.1:8000, with interactive docs at http://127.0.0.1:8000/docs. The first start downloads the embedding model (about 90 MB).

### Frontend

```powershell
npm create vite@latest frontend -- --template react
cd frontend
npm install
```

Replace `src/App.jsx` and `src/App.css` with the versions from this repository, then:

```powershell
npm run dev
```

Open http://localhost:5173. To point the UI at a different backend, set `VITE_API_URL`.

## API

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/ask` | Body: `{"question": "..."}`. Returns the SQL, columns, rows, `source` (`llm`, `exact` or `semantic`), `similarity` and `latency_ms`. |
| GET | `/api/metrics` | Request count, hit rate, calls avoided and average latency per source. Kept in memory and reset when the server restarts. |
| GET | `/api/stats` | Number of cache entries and total hits. |
| POST | `/api/reset` | Clears the cache and the metrics. For local testing only, so remove or protect it before deploying. |

## Running the benchmark

Start from an empty cache, or the first questions will hit leftover entries and the results will be invalid.

1. Stop the server, delete `backend/cache.db`, and start it again. (Or call `/api/reset`.)
2. In a second terminal, from `backend`, run:

```powershell
python benchmark.py
```

The first row of the output should show `llm` as the source.

## Tuning

- **`SIMILARITY_THRESHOLD`** controls how close two questions must be to share SQL. Lower values give more hits and more risk. The guard blocks the dangerous matches, but avoid going below about 0.5.
- **`INTENTS`** in `cache.py` lists the keywords the guard recognizes. Add words there when you support new kinds of questions, such as a median.
- **Schema:** the table definition and examples live in the prompt in `llm.py`. Update it if you change the database.

## Limitations

- The guard is keyword-based and tuned for this schema. Questions with new kinds of intent rely on embeddings alone until you extend `INTENTS`.
- The guard is strict by design. For example, a lowercase "software engineer" will not match a capitalized "Software Engineer" cache entry. This costs an extra Gemini call but never returns a wrong answer.
- Paraphrases that use different nouns for the same thing, such as "records" and "students", are not matched.
- The cache is a single in-memory matrix backed by SQLite. For many thousands of entries, use a vector store such as Redis, pgvector or FAISS, and add expiry or eviction.
- `google-generativeai` is deprecated in favor of `google-genai`. Check that your model name is valid for your account.

## Security

- Never commit `.env` or share your API key. Add this to `.gitignore`:

  ```
  .env
  cache.db
  student.db
  .venv/
  node_modules/
  __pycache__/
  ```

- Generated SQL runs only if it is a single `SELECT`, and the database connection is read-only, so nothing can be written even if validation is bypassed.
- The CORS origin in `main.py` is set to `http://localhost:5173`. Change it to your real frontend URL when deploying.
