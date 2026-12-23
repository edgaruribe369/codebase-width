"""Not a mark: the same forecast, but only from steps that were already in the main line when the pull request branched off (at most the last 1,000 of them, at least 30 that can be followed for K steps).
Usage: before.py practice|exam"""
import gzip, json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); from test import first_collision, auc
out = []
for l in open(os.path.join(HERE, sys.argv[1] + ".txt")):
    f = os.path.join(HERE, "tables", l.strip().replace("/", "--") + ".json.gz")
    if not os.path.exists(f): continue
    d = json.load(gzip.open(f)); steps = d["steps"]; at = {s[0]: i for i, s in enumerate(steps)}; S = [set(s[2]) if s[2] else set() for s in steps]; real = np.array([bool(s) for s in S]); D = first_collision(S)
    for num, y, K, files, first, net, agent, state, created, base in d["pulls"]:
        a = at[base] - K                     # the last step that the pull request contains
        lo = max(0, a + 1 - 1000); i = np.arange(lo, max(lo, a + 1 - K)); i = i[real[i]]
        if K and len(i) >= 30: out.append((y, K, int(first > 0), float(np.mean(D[i] <= K))))
        elif not K: out.append((y, 0, 0, 0.0))
y, K, common, p = map(np.array, zip(*out)); print(len(y), "pull requests")
for lo, hi in ((1, 1), (2, 3), (4, 7), (8, 15), (16, 31), (32, 63), (64, 127), (128, 10 ** 9)):
    i = (K >= lo) & (K <= hi)
    if i.sum(): print(f"  K {lo:4d}-{min(hi, 99999):<5d} n {i.sum():5d} common file {common[i].mean():.3f} forecast {p[i].mean():.3f}")
print("AUC", round(auc(p, common), 3)); json.dump(out, open(os.path.join(HERE, "before_" + sys.argv[1] + ".json"), "w"))
