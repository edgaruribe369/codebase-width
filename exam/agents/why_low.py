"""Not a mark, thought of after the exam: why is the forecast for real agents too low? Is it the size of their pull requests? The same forecast, but only from steps with about as many files as the pull request (within a factor of two, at least 30 of them)."""
import calendar, gzip, json, os, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); from test import first_collision, auc
out, sizes = [], []
for l in open(os.path.join(HERE, sys.argv[1] + ".txt")):
    f = os.path.join(HERE, "tables", l.strip().replace("/", "--") + ".json.gz")
    if not os.path.exists(f): continue
    d = json.load(gzip.open(f)); steps = d["steps"]; at = {s[0]: i for i, s in enumerate(steps)}; rows = [r + [at[r[9]]] for r in d["pulls"]]
    if not rows: continue
    lo, hi = max(0, min(r[10] - r[2] for r in rows) - 300), min(len(steps), max(r[10] for r in rows) + 100); S = [set(s[2]) if s[2] else set() for s in steps[lo:hi]]
    if sum(bool(s) for s in S) < 100: continue
    D = first_collision(S); real = np.array([bool(s) for s in S]); n = len(S); size = np.array([len(s) for s in S])
    for num, y, K, files, first, net, agent, state, created, base, b in rows:
        if not K: continue
        ok = real & (np.arange(n) + K < n)
        if ok.sum() < 30: continue
        like = ok & (size >= files / 2) & (size <= files * 2); p = float(np.mean(D[ok] <= K)); ps = float(np.mean(D[like] <= K)) if like.sum() >= 30 else None
        out.append((l.strip(), y, K, int(first > 0), p, ps, files, float(np.median(size[real])), state, agent, calendar.timegm(time.strptime(created[:19], "%Y-%m-%dT%H:%M:%S"))))
print(len(out), "pull requests that were overtaken; files per pull request: median", np.median([o[6] for o in out]), "files per step of the project: median", np.median([o[7] for o in out]), "| with a size-matched forecast:", sum(o[5] is not None for o in out))
for lo, hi in ((1, 1), (2, 3), (4, 7), (8, 15), (16, 31), (32, 63), (64, 127), (128, 10 ** 9)):
    v = [o for o in out if lo <= o[2] <= hi and o[5] is not None]; print(f"  K {lo:4d}-{min(hi, 99999):<5d} n {len(v):5d} common file {np.mean([o[3] for o in v]):.3f} forecast {np.mean([o[4] for o in v]):.3f} size-matched {np.mean([o[5] for o in v]):.3f}")
for st in sorted(set(o[8] for o in out)):
    v = [o for o in out if o[8] == st and 1 <= o[2] <= 15]; print("K 1 to 15,", st, len(v), "common %.3f forecast %.3f conflict %.3f" % tuple(np.mean([[o[3], o[4], o[1]] for o in v], 0)))
import collections
top = collections.Counter(o[9] for o in out).most_common(1)[0][0]; print("tools:", collections.Counter(o[9] for o in out).most_common())
def show(name, v):
    if len(v) >= 30: print(f"  {name:58s} n {len(v):5d} in {len(set(o[0] for o in v)):3d} repositories: common file {np.mean([o[3] for o in v]):.3f} forecast {np.mean([o[4] for o in v]):.3f} conflict {np.mean([o[1] for o in v]):.3f}")
for lo, hi in ((1, 1), (2, 3), (4, 7), (8, 15), (16, 31), (32, 10 ** 9)):
    for name, ok in (("the tool with most pull requests", lambda o: o[9] == top), ("all other tools", lambda o: o[9] != top)): show(f"K {lo} to {min(hi, 9999)}, {name}", [o for o in out if lo <= o[2] <= hi and ok(o)])
big = collections.Counter(o[0] for o in out).most_common(1)[0][0]
show("K 2 to 15, most used tool without the largest repository", [o for o in out if 2 <= o[2] <= 15 and o[9] == top and o[0] != big]); show("K 2 to 15, other tools without the largest repository", [o for o in out if 2 <= o[2] <= 15 and o[9] != top and o[0] != big])
when = collections.defaultdict(list)
for o in out: when[o[0]].append(o[10])
near = lambda o, h: sum(abs(t - o[10]) <= 3600 * h for t in when[o[0]]) - 1
for a, b in ((0, 0), (1, 2), (3, 10 ** 9)):
    for name, ok in (("most used tool", lambda o: o[9] == top), ("other tools", lambda o: o[9] != top)): show(f"K 2 to 15, {name}, {a} to {min(b, 999)} others created within an hour", [o for o in out if 2 <= o[2] <= 15 and ok(o) and a <= near(o, 1) <= b])
json.dump(out, open(os.path.join(HERE, "why_low_" + sys.argv[1] + ".json"), "w"))
