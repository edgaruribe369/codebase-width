"""Counts that were thought of after the marks were sealed (none of them is a mark). Writes results/more_NAME.json. Usage: more.py NAME.json [OWNER/NAME ...]
d            rounds that are enough for a plan (degeneracy + 1) against the number of tasks on the busiest file
updates      tasks that touch nothing but lock files and lists of dependencies or settings: their share, their share among the tasks on the busiest file, and c, q, replay without them
hand         all files that are not written by hand (patterns of grade.py) are taken out of the tasks: c, q, the share of colliding pairs that is left, replay
kubernetes   read with a repaired splitter (extra/read_kubernetes.py), only when NAME is exam"""
import gzip, json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); import engine as E, grade, measure as M
from degeneracy import degeneracy
QUIET = ("lock file", "list of dependencies or settings")
def projects(name):
    """the projects of a result file, or those that are given on the command line, with the same number of tasks as in measure.py"""
    f = os.path.join(M.HERE, "results", name); out = [dict(repo=r["repo"], half=r["half"]) for r in json.load(open(f))] if os.path.exists(f) and len(sys.argv) < 3 else []
    for repo in sys.argv[2:]:
        half = min(M.HALF, len(M.tasks(repo)[1]) // 2)
        if half >= M.LEAST: out.append(dict(repo=repo, half=half))
    return out
def one(sets, names):
    C, cnt = E.table(sets); n = len(sets); top = max(cnt.items(), key=lambda a: a[1]); quiet = {f: grade.kind(names[f]) in QUIET for f in cnt}; pure = [all(quiet[f] for f in s) for s in sets]; rest = [s for s, p in zip(sets, pure) if not p]
    out = dict(M=n, c=float(C.sum() / n / (n - 1)), busiest=top[1], name=names[top[0]], d=degeneracy(C), updates=float(np.mean(pure)), updates_on_busiest=float(np.mean([p for s, p in zip(sets, pure) if top[0] in s])))
    if len(rest) > 100:
        R, cnt = E.table(rest); m = len(rest); t = max(cnt.items(), key=lambda a: a[1]); out["without"] = dict(M=m, c=float(R.sum() / m / (m - 1)), q=t[1] / m, name=names[t[0]], kind=grade.kind(names[t[0]]), T8=float(np.mean([E.replay(R, 8, "restart", s)[0] for s in range(4)])), T64=float(np.mean([E.replay(R, 64, "restart", s)[0] for s in range(4)])))
    hand = {f for f in cnt if grade.kind(names[f]) == "written by hand"}; H, cnt = E.table([s & hand for s in sets]); t = max(cnt.items(), key=lambda a: a[1])
    out["hand"] = dict(c=float(H.sum() / n / (n - 1)), q=t[1] / n, name=names[t[0]], pairs_left=float(H.sum() / C.sum()), T8=float(np.mean([E.replay(H, 8, "restart", s)[0] for s in range(4)])), T64=float(np.mean([E.replay(H, 64, "restart", s)[0] for s in range(4)])))
    return out
if __name__ == "__main__":
    out = []
    for r in projects(sys.argv[1]):
        d, S = M.tasks(r["repo"]); out.append(dict(repo=r["repo"], **one([set(s["f"]) for s in S[-r["half"]:]], d["names"]))); print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in out[-1].items()}, flush=True)
    if sys.argv[1].startswith("exam"):
        d = json.load(gzip.open(os.path.join(HERE, "kubernetes--kubernetes.json.gz"))); sets = [set(s["f"]) for s in d["steps"] if s["pr"] and s["f"]][-1000:]; C, b = M.numbers(sets); k = dict(repo="kubernetes/kubernetes", **one(sets, d["names"])); k["restart"] = M.runs(C, "restart", 5)[0]; k["law"] = M.laws(b, b["q"]); json.dump(k, open(os.path.join(M.HERE, "results", "kubernetes.json"), "w")); print(k)
    json.dump(out, open(os.path.join(M.HERE, "results", "more_" + sys.argv[1]), "w"))
