import os
import sqlite3
import time

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from cache import SemanticCache
from db import run_query
from llm import generate_sql

load_dotenv()

app = FastAPI(title="Natural language to SQL")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

cache = SemanticCache(threshold=float(os.getenv("SIMILARITY_THRESHOLD", "0.85")))
metrics = {"llm": [], "exact": [], "semantic": []}  # latency in ms


class AskRequest(BaseModel):
    question: str


@app.post("/api/ask")
def ask(req: AskRequest):
    start = time.perf_counter()
    question = req.question.strip()
    if not question:
        raise HTTPException(400, "Question is empty.")

    hit = cache.get(question)
    if hit:
        sql, source, score = hit
    else:
        sql, source, score = generate_sql(question), "llm", None

    try:
        columns, rows = run_query(sql)
    except (ValueError, sqlite3.Error) as e:
        # Bad SQL is never cached.
        raise HTTPException(400, f"Could not run the generated query: {e}")

    if source == "llm":
        cache.put(question, sql)  # only cache SQL that validated and ran

    latency_ms = round((time.perf_counter() - start) * 1000, 1)
    metrics[source].append(latency_ms)

    return {
        "sql": sql,
        "columns": columns,
        "rows": rows,
        "source": source,  # "llm" | "exact" | "semantic"
        "similarity": score,
        "latency_ms": latency_ms,
    }


@app.get("/api/stats")
def stats():
    return cache.stats()


@app.get("/api/metrics")
def get_metrics():
    avg = lambda xs: round(sum(xs) / len(xs), 1) if xs else None
    hits = len(metrics["exact"]) + len(metrics["semantic"])
    total = hits + len(metrics["llm"])
    return {
        "requests": total,
        "hit_rate": round(hits / total, 3) if total else 0,
        "gemini_calls_avoided": hits,
        "avg_ms_llm": avg(metrics["llm"]),
        "avg_ms_exact": avg(metrics["exact"]),
        "avg_ms_semantic": avg(metrics["semantic"]),
    }

@app.post("/api/metrics/reset")
def reset_metrics():
    for v in metrics.values():
        v.clear()