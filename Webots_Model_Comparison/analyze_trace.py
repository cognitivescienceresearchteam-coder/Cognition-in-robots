import json
import sys
from collections import Counter

filename = sys.argv[1]

with open(filename) as f:
    data = json.load(f)

counts = Counter()

for event in data.get("traceEvents", []):
    if event.get("ph") == "X":
        name = event.get("name", "")
        counts[name] += 1

print("\nMOST FREQUENT FUNCTIONS\n")

for name, count in counts.most_common(50):
    print(f"{count:8}  {name}")
