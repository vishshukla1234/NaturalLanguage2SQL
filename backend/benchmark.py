"""
Run against a fresh cache (delete cache.db, restart the server first):
    python benchmark.py
Uses only the standard library.
"""
import json
import urllib.request

URL = "http://127.0.0.1:8000/api/ask"
COST_PER_CALL_USD = 0.0005  # set this from your model's pricing; it is an assumption

# (question, should_hit_cache)
WORKLOAD = [
    ("What is the average marks of the students?", False),
    ("What is the total mean of the marks?", True),
    ("how many students are there", False),
    ("How many students are there?", True),
    ("Show all students in Software Engineer class", False),
    ("List every student studying Software Engineer", True),
    ("Who scored the highest marks?", False),
    ("Which student has the top score?", True),
    ("Who scored the lowest marks?", False),   # must NOT match "highest"
    ("What is the total marks of all students?", False),  # must NOT match "average"
    ("Show students in section B", False),
    ("Which students belong to section B?", True),
    ("Show students in section A", False),     # must NOT match section B
    ("What is the average marks of the students?", True),
    ("Who scored the highest marks?", True),
    ("How many records are present?", True),   # similar to "how many students"
]


def ask(question):
    req = urllib.request.Request(
        URL,
        data=json.dumps({"question": question}).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req) as res:
        return json.load(res)


def avg(xs):
    return sum(xs) / len(xs) if xs else 0.0


lat = {"llm": [], "hit": []}
correct = 0
rows = []

for question, should_hit in WORKLOAD:
    r = ask(question)
    is_hit = r["source"] in ("exact", "semantic")
    lat["hit" if is_hit else "llm"].append(r["latency_ms"])
    correct += is_hit == should_hit
    rows.append((question, r["source"], r.get("similarity"), r["latency_ms"], is_hit == should_hit))

print(f"{'question':55} {'source':9} {'sim':>5} {'ms':>8}  ok")
for q, src, sim, ms, ok in rows:
    print(f"{q[:54]:55} {src:9} {sim if sim is None else round(sim, 2)!s:>5} {ms:>8}  {'Y' if ok else 'N'}")

total = len(WORKLOAD)
hits = len(lat["hit"])
print("\n--- Summary ---")
print(f"Requests:             {total}")
print(f"Cache hit rate:       {hits / total:.0%}")
print(f"Decision accuracy:    {correct / total:.0%}  (hit/miss matched expectation)")
print(f"Avg latency, Gemini:  {avg(lat['llm']):.0f} ms")
print(f"Avg latency, cache:   {avg(lat['hit']):.0f} ms")
if lat["hit"] and avg(lat["hit"]) > 0:
    print(f"Speedup on hits:      {avg(lat['llm']) / avg(lat['hit']):.1f}x")
print(f"Gemini calls avoided: {hits} of {total}")
print(f"Est. cost avoided:    ${hits * COST_PER_CALL_USD:.4f} per {total} requests")