"""Everything that is counted for one project. Used for the practice projects and, unchanged, for the exam.
History: the last 2 x HALF tasks (merged pull requests that change at least one file). First half: what a forecaster may see. Second half: the replay.
Usage: measure.py OUT.json files|lines OWNER/NAME ..."""
import gzip, json, math, os, sys, time
import numpy as np
from scipy.optimize import minimize
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine as E
HERE = os.path.dirname(os.path.abspath(__file__)); NS = [1, 2, 4, 8, 16, 32, 64]; SEEDS = 10; HALF = 1000; LEAST = 300; BINS = [(1, 1), (2, 3), (4, 7), (8, 15), (16, 31)]
path = lambda kind, repo: os.path.join(HERE, kind, repo.replace("/", "--") + ".json.gz")

def tasks(repo):
    d = json.load(gzip.open(path("tables", repo))); return d, [s for s in d["steps"] if s["pr"] and s["f"]]

def numbers(sets):
    """c: chance that two random tasks touch a common place. near[k]: the same for tasks at most k steps apart. q: share of the tasks that touch the busiest place.
    group: share of the largest group found in which every two collide."""
    C, cnt = E.table(sets); n = len(sets); near = np.cumsum([0] + [float(np.diagonal(C, k).mean()) for k in range(1, 65)]) / np.maximum(np.arange(65), 1); near[0] = near[1]; k, m = E.clique(C)
    top = sorted(cnt.items(), key=lambda a: (-a[1], a[0])); return C, dict(n=n, c=float(C.sum() / n / (n - 1)), near=[float(x) for x in near], q=top[0][1] / n, group=k, group_on_busiest=float(np.mean([top[0][0] in sets[i] for i in m])), top=[(f, v / n) for f, v in top[:20]], sumq2=float(sum((v / n) ** 2 for v in cnt.values())))

def runs(C, way, seeds=SEEDS, Ns=NS, **k):
    r = [[E.replay(C, N, way, s, **k) for s in range(seeds if N > 1 else 1)] for N in Ns]; return [float(np.mean([a for a, _ in x])) for x in r], [float(np.mean([b for _, b in x])) for x in r]

# ------------------------------------------------ rivals of the forecast
def power(T):       # power law through the replays with N = 1, 2, 4
    x = np.log(NS[:3]); b = float((x @ np.log(T[:3])) / (x @ x)); return [N ** b for N in NS]
def usl(T, k=4):    # universal scalability law, fitted to the replays with N = 1, 2, 4, 8
    f = lambda p: sum((math.log(N / (1 + abs(p[0]) * (N - 1) + abs(p[1]) * N * (N - 1))) - math.log(t)) ** 2 for N, t in zip(NS[:k], T[:k])); p = minimize(f, [.05, .001], method="Nelder-Mead", options=dict(xatol=1e-7, fatol=1e-12, maxiter=4000)).x; return [N / (1 + abs(p[0]) * (N - 1) + abs(p[1]) * N * (N - 1)) for N in NS]
def pairs(c):       # every colliding pair costs one task
    return [max(1.0, N * (1 - c * (N - 1) / 2)) for N in NS]

def laws(x, q, way="restart"):       # the two-number law with the collision number at distance N
    return [E.law(x["near"][min(64, N)], q, N, way) for N in NS]

def sizes(sets, names):
    """how the chance of a collision grows with the number of files, and what cutting every task into two halves does"""
    C, b = numbers(sets); z = np.array([len(s) for s in sets]); out = []
    for lo, hi in BINS:
        i = np.flatnonzero((z >= lo) & (z <= hi)); k = len(i); out.append((k, float(C[np.ix_(i, i)].sum() / k / (k - 1)) if k > 1 else 0.0, float(np.exp(np.log(z[i]).mean())) if k else 0.0))
    use = [(math.log2(s), math.log2(c)) for k, c, s in out if k >= 30 and c > 0]; slope = float(np.polyfit(*zip(*use), 1)[0]) if len(use) >= 3 else None; H = []
    for s in sets:
        l = sorted(s, key=lambda f: names[f]); H += [set(l[:len(l) // 2]), set(l[len(l) // 2:])] if len(l) > 1 else [set(l)]
    CH, cnt = E.table(H); n = len(H); return dict(bins=out, slope=slope, halves=n / len(sets), half_c=float(CH.sum() / n / (n - 1)) / b["c"], half_q=max(cnt.values()) / n / b["q"])

def project(repo, kind="files"):
    d, S = tasks(repo)
    if kind == "lines": sets = [set(s) for s in json.load(gzip.open(path("line_tables", repo)))["sets"]]
    else: sets = [set(s["f"]) for s in S]
    half = min(HALF, len(sets) // 2)
    if half < LEAST: return None
    sets = sets[-2 * half:]; A, B = sets[:half], sets[half:]; CA, a = numbers(A); CB, b = numbers(B); r = dict(repo=repo, kind=kind, half=half, first=a, second=b)
    r["restart"], r["work_restart"] = runs(CB, "restart"); r["told"], r["work_told"] = runs(CB, "told"); r["locks"], _ = runs(CB, "locks"); r["repair25"], r["work_repair25"] = runs(CB, "repair", repair=.25)
    perm = np.random.default_rng(0).permutation(half); r["shuffled"], _ = runs(CB[np.ix_(perm, perm)], "restart")
    ln = np.random.default_rng(1).lognormal(0, .5, half); r["uneven"], _ = runs(CB, "restart", dur=ln / ln.mean())
    r["plan"] = [E.plan(CB, N) for N in NS]; r["plan_in_order"] = [E.plan(CB, N, mode=0) for N in NS]; r["plan_look_N"] = [E.plan(CB, N, N) for N in NS]; r["first_restart"], _ = runs(CA, "restart")
    qa, qb = (a["q"], b["q"]) if kind == "files" else (a["group"], b["group"]); r["q_first"], r["q"] = qa, qb
    r["law"] = laws(b, qb); r["law_told"] = laws(b, qb, "told"); r["law_shuffled"] = [E.law(b["c"], qb, N) for N in NS]; r["one_shuffled"] = [E.one(b["c"], N) for N in NS]
    r["fc"] = dict(law=laws(a, qa), one=[E.one(a["c"], N) for N in NS], line=[float(N) for N in NS], pairs=pairs(a["c"]), power=power(r["first_restart"]), usl=usl(r["first_restart"]), replay=r["first_restart"])
    if kind == "files":
        w = S[-2 * half:]; r.update(days=(w[-1]["t"] - w[half]["t"]) / 86400, share_pr=len(S) / len(d["steps"]), agent_commits=d["agent_commits"] / max(1, d["commits"]), agent_tasks=float(np.mean([s["agent"] for s in w[half:]])), size_median=float(np.median([len(s) for s in B])), size_mean=float(np.mean([len(s) for s in B])), head=d["head"], names={str(f): d["names"][f] for f, _ in a["top"] + b["top"]}, sizes=sizes(sets, d["names"]))
        # the three busiest files of the first half are taken out of the tasks' hands in the second half
        hot = {f for f, _ in a["top"][:3]}; C3, b3 = numbers([s - hot for s in B]); r["without3"] = dict(c=b3["c"], q=b3["q"], restart=runs(C3, "restart")[0], plan=[E.plan(C3, N) for N in NS])
    return r

if __name__ == "__main__":
    out, kind = sys.argv[1:3]; R = []
    for repo in sys.argv[3:]:
        t = time.time()
        if not os.path.exists(path("tables", repo)) or (kind == "lines" and not os.path.exists(path("line_tables", repo))): print(repo, "no table"); continue
        r = project(repo, kind)
        if r is None: print(repo, "too few tasks"); continue
        R.append(r); print(f"{repo:30s} {kind} half {r['half']} c {r['first']['c']:.3f}->{r['second']['c']:.3f} near8 {r['second']['near'][8]:.3f} q {r['q_first']:.3f}->{r['q']:.3f} | restart " + " ".join(f"{x:.1f}" for x in r["restart"]) + f" | plan64 {r['plan'][-1]:.1f} 1/q {1 / r['q']:.1f} | {time.time() - t:.1f}s", flush=True)
    json.dump(R, open(os.path.join(HERE, "results", out), "w"), default=float)
