"""Measure real latency on your machine.  Usage: python scripts/benchmark.py [url] [runs]"""
import json
import statistics
import sys
import time
import urllib.request

url = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"
runs = int(sys.argv[2]) if len(sys.argv) > 2 else 8
FARMS = [("MP", "black", "rabi"), ("PB", "alluvial", "rabi"), ("RJ", "sandy", "kharif"), ("AP", "red", "kharif"),
         ("WB", "alluvial", "kharif"), ("KA", "red", "kharif"), ("GJ", "black", "kharif"), ("UP", "alluvial", "zaid")]
GOALS = ["max_yield", "low_water", "low_cost", "high_value"]


def post(path, body):
    req = urllib.request.Request(url + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    start = time.perf_counter()
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r), (time.perf_counter() - start) * 1000


rank, llm, fallback = [], [], 0
for i in range(runs):
    st, so, se = FARMS[i % len(FARMS)]
    body = dict(state=st, soil=so, season=se, irrigation="limited", goal=GOALS[(i // len(FARMS)) % 4])
    rank.append(post("/api/recommend", body)[1])
    data, ms = post("/api/insight", body)
    if data["source"] == "llm" and not data["cached"]:
        llm.append(ms)
    elif data["source"] == "rules":
        fallback += 1
    print(f"{st} {so} {se}: {data['source']}{' (cached)' if data['cached'] else ''} {ms:.0f} ms")

print(f"\nRanking median: {statistics.median(rank):.0f} ms")
if llm:
    print(f"Qwen median: {statistics.median(llm) / 1000:.1f} s, slowest: {max(llm) / 1000:.1f} s ({len(llm)} fresh answers)")
print(f"Fell back to rules: {fallback} of {runs}")
