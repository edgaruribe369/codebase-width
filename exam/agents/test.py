"""Do the numbers from the history say something about real agents? Pull requests that coding agents wrote and that were not merged; whether they could still be merged was tried by the authors of AgenticFlict.
For every pull request: K = steps of the main line between its creation and the base commit of the trial merge.
Forecast from the history alone: p = share of the project's own steps that meet a common file within the next K steps.
Usage: test.py practice|exam"""
import calendar, collections, gzip, json, math, os, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); import engine as E, grade
load = lambda n: json.load(gzip.open(os.path.join(HERE, n))); sec = lambda s: calendar.timegm(time.strptime(s[:19], "%Y-%m-%dT%H:%M:%S"))
def first_collision(sets):
    """for every step the number of steps until the next one that touches a common file (infinite if none follows)"""
    last, out = {}, np.full(len(sets), np.inf)
    for i in range(len(sets) - 1, -1, -1):
        s = sets[i]
        if s: out[i] = min((last[f] for f in s if f in last), default=np.inf) - i
        for f in s or (): last[f] = i
    return out
def repository(repo, conflicts, before=300, after=100, least=100):
    f = os.path.join(HERE, "tables", repo.replace("/", "--") + ".json.gz")
    if not os.path.exists(f): return None, collections.Counter({"history gone": 1})
    d = json.load(gzip.open(f)); steps = d["steps"]; at = {s[0]: i for i, s in enumerate(steps)}; why = collections.Counter(d["left_out"]); rows = [r + [at[r[9]]] for r in d["pulls"]]
    if not rows: return None, why
    lo, hi = max(0, min(r[10] - r[2] for r in rows) - before), min(len(steps), max(r[10] for r in rows) + after); S = [set(s[2]) if s[2] else set() for s in steps[lo:hi]]
    if sum(bool(s) for s in S) < least: why["fewer than %d steps in the window" % least] += len(rows); return None, why
    D = first_collision(S); real = np.array([bool(s) for s in S]); n = len(S)
    def forecast(K):
        i = real & (np.arange(n) + K < n)
        return 0.0 if not K else float(np.mean(D[i] <= K)) if i.sum() >= 30 else None
    sets = [s for s in S if s][-2000:]; C, cnt = E.table(sets); m = len(sets); top = max(cnt.items(), key=lambda a: a[1]); q = top[1] / m; c = float(C.sum() / m / (m - 1)); out = []
    for num, y, K, files, first, net, agent, state, created, base, b in rows:
        p = forecast(K)
        if p is None: why["K too large for the window"] += 1; continue
        out.append(dict(y=y, K=K, p=p, common=int(first > 0), net=net, files=files, agent=agent, one=1 - (1 - c) ** K))
    bad = [set(conflicts[str(r[0])]) for r in rows if r[1] and str(r[0]) in conflicts]; where = collections.Counter(f for b in bad for f in b).most_common(1)
    return dict(repo=repo, steps=m, c=c, q=q, busiest=d["names"][top[0]], pulls=out, conflicts=len(bad), worst=where[0] if where else None, on_busiest=float(np.mean([d["names"][top[0]] in b for b in bad])) if bad else None), why
def auc(s, y):
    s, y = np.asarray(s, float), np.asarray(y, bool); o = np.argsort(s, kind="stable"); r = np.empty(len(s)); r[o] = np.arange(1, len(s) + 1)
    for v in np.unique(s): i = s == v; r[i] = r[i].mean()
    a, b = y.sum(), (~y).sum(); return float((r[y].sum() - a * (a + 1) / 2) / a / b) if a and b else float("nan")
if __name__ == "__main__":
    X = load("conflicts.json.gz"); R, why = [], collections.Counter()
    for l in open(os.path.join(HERE, sys.argv[1] + ".txt")):
        r, w = repository(l.strip(), X.get(l.strip(), {})); why.update(w)
        if r and r["pulls"]: R.append(r)
    A = [(p["y"], p["p"], p["K"], p["one"], p["files"], p["common"], p["net"], i) for i, r in enumerate(R) for p in r["pulls"]]; y, p, K, one, files, common, net, who = map(np.array, zip(*A)); print(len(R), "repositories,", len(y), "pull requests, conflicts", round(y.mean(), 3), "| left out", dict(why))
    print("conflicts if no overtaking step changed one of its files:", round(y[common == 0].mean(), 3), "of", (common == 0).sum(), "| if one did:", round(y[common == 1].mean(), 3), "of", (common == 1).sum(), "| the same with the net difference:", round(y[net == 0].mean(), 3), round(y[net == 1].mean(), 3)); print("K: median", np.median(K), "quartiles", np.percentile(K, [25, 75]))
    for lo, hi in ((0, 0), (1, 1), (2, 3), (4, 7), (8, 15), (16, 31), (32, 63), (64, 127), (128, 10 ** 9)):
        i = (K >= lo) & (K <= hi)
        if i.sum(): print(f"  K {lo:4d}-{min(hi, 99999):<5d} n {i.sum():5d} common file {common[i].mean():.3f} forecast {p[i].mean():.3f} one number {one[i].mean():.3f} | conflicts {y[i].mean():.3f}")
    for lo, hi in ((-1, 0), (0, .2), (.2, .4), (.4, .6), (.6, .8), (.8, 1)):
        i = (p > lo) & (p <= hi)
        if i.sum(): print(f"  forecast {lo:4.1f}-{hi:<4.1f} n {i.sum():5d} mean {p[i].mean():.3f} common file {common[i].mean():.3f} conflicts {y[i].mean():.3f}")
    print("AUC for a common file: forecast", round(auc(p, common), 3), "K", round(auc(K, common), 3), "number of its files", round(auc(files, common), 3), "| for a conflict:", round(auc(p, y), 3), round(auc(K, y), 3), round(auc(files, y), 3))
    json.dump(R, open(os.path.join(HERE, "result_" + sys.argv[1] + ".json"), "w"))
