"""How many rounds is a planner guaranteed to need at most? d = smallest number such that the tasks can be ordered with each one colliding with fewer than d earlier ones (degeneracy + 1).
Not a mark. Writes results/degeneracy.json. Usage: degeneracy.py RESULT_FILE.json"""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")); import engine as E, measure as M
def degeneracy(C):
    C = C.astype(np.int32); deg = C.sum(1); left = np.ones(len(C), bool); d = 0
    for _ in range(len(C)):
        i = int(np.where(left, deg, 1 << 30).argmin()); d = max(d, int(deg[i])); left[i] = False; deg -= C[i]
    return d + 1
if __name__ == "__main__":
    R = json.load(open(os.path.join(M.HERE, "results", sys.argv[1]))); out = []
    for r in R:
        d, S = M.tasks(r["repo"]); B = [set(s["f"]) for s in S[-r["half"]:]]; C, _ = E.table(B); k = degeneracy(C); out.append(dict(repo=r["repo"], M=len(B), d=k, busiest=round(r["q"] * len(B)))); print(out[-1], flush=True)
    json.dump(out, open(os.path.join(M.HERE, "results", "degeneracy_" + sys.argv[1]), "w"))
