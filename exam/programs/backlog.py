"""How many open tasks does a planner have to see? (Thought of after the marks were sealed; not a mark.)
N agents; the planner sees only the next B = N, 2N, 4N ... open tasks. Writes results/backlog_NAME.json. Usage: backlog.py NAME.json [OWNER/NAME ...]"""
import ctypes, json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); import engine as E, measure as M
from more import projects
L = ctypes.CDLL(os.path.join(HERE, "backlog.dylib")); FACTORS = [1, 2, 3, 4, 6, 8, 16]; NS = [4, 8, 16, 32]
def throughput(C, busy, N, B, rule): C = np.ascontiguousarray(C, np.uint8); b = np.ascontiguousarray(busy, np.uint8); return len(C) / L.backlog(len(C), C.ctypes.data_as(ctypes.c_void_p), b.ctypes.data_as(ctypes.c_void_p), int(N), int(min(B, len(C))), rule)
if __name__ == "__main__":
    out = []
    for r in projects(sys.argv[1]):
        d, S = M.tasks(r["repo"]); sets = [set(s["f"]) for s in S[-r["half"]:]]; C, cnt = E.table(sets); top = max(cnt.items(), key=lambda a: a[1]); busy = [top[0] in s for s in sets]; q = top[1] / len(sets); near = max(2, round(1 / q))
        out.append(dict(repo=r["repo"], q=q, at=near, factors=FACTORS, NS=NS, at_ceiling={rule: [throughput(C, busy, near, f * near, rule) for f in FACTORS] for rule in (0, 1, 2)}, table={rule: [[throughput(C, busy, N, f * N, rule) for f in FACTORS] for N in NS] for rule in (0, 1, 2)}))
        print(f"{r['repo']:28s} 1/q {1 / q:5.1f} N {near:3d} | " + " | ".join(" ".join(f"{t / min(near, 1 / q):.2f}" for t in out[-1]["at_ceiling"][rule]) for rule in (0, 1, 2)), flush=True)
    json.dump(out, open(os.path.join(M.HERE, "results", "backlog_" + sys.argv[1]), "w"))
    for rule in (0, 1, 2):
        print("rule", rule, "at N = 1/q, share of min(N, 1/q):", [round(float(np.median([o["at_ceiling"][rule][k] / min(o["at"], 1 / o["q"]) for o in out])), 3) for k in range(len(FACTORS))]); print("   N =", NS, [[round(float(np.median([o["table"][rule][i][k] / min(N, 1 / o["q"]) for o in out])), 2) for k in range(len(FACTORS))] for i, N in enumerate(NS)])
