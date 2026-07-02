import requests
import json
from collections import Counter

# NOTE: the backend reads device capabilities from `caps` as a {tag: true} dict
# (not a `capabilities` list), and serves on port 8000.
payload = {
    "devices": {
        "dev1": {"type": "rpi_4b", "id": "dev1", "connection": "Gigabit Ethernet",
                 "caps": {"wifi": True, "storage": True, "ml_inference": True}},
        "dev2": {"type": "rpi_5", "id": "dev2", "connection": "Gigabit Ethernet",
                 "caps": {"wifi": True, "storage": True, "ml_inference": True}},
    },
    "workflow": """
def task_a():
    return 1

def task_b():
    return 2

def task_c():
    return 3

def task_d():
    return 4
""",
}

try:
    res = requests.post("http://127.0.0.1:8000/api/route-tasks", json=payload)
    data = res.json()
    assignments = data.get("assignments", [])
    counts = Counter(a.get("device") for a in assignments)
    print("Assignments:")
    for a in assignments:
        print(f"  {a.get('function'):8} -> {a.get('device')}")
    print("Per-device:", dict(counts))
    spread = list(counts.values())
    if spread and max(spread) - min(spread) <= 1:
        print("PASS: workload is balanced (within 1).")
    else:
        print("FAIL: workload is not balanced.")
except Exception as e:
    print("Error:", e)
