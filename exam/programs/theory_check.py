"""Checks the statements of the paper in made-up worlds and writes results/theory_check.json. About one minute."""
import heapq, json, math, os, random, time
import numpy as np
import engine as E
HERE = os.path.dirname(os.path.abspath(__file__)); W = E.W; R = {}; t0 = time.time()

# A. random collisions, unit work: the last N-1 attempts are a Markov chain, solved exactly
def exact(N, c):
    m = N - 1; S = 1 << m; pop = np.array([bin(s).count("1") for s in range(S)]); p = (1 - c) ** pop; s = np.arange(S); a, b = (s << 1 & (S - 1)) | 1, s << 1 & (S - 1); v = np.full(S, 1 / S)
    for it in range(20000):
        w = np.zeros(S); np.add.at(w, a, v * p); np.add.at(w, b, v * (1 - p))
        if it % 50 == 0 and np.abs(w - v).max() < 1e-15: break
        v = w
    return N * float(v @ p)
def lower(N, c): g = -math.log1p(-c); return W(g * (N - 1)) / g * N / (N - 1)
def upper(N, c): return min(N, math.log1p(c * N / (1 - c)) / -math.log1p(-c))
def product(N, c):       # the solution of p = (1 - c p)^(N-1), T = N p
    lo, hi = 0.0, 1.0
    for _ in range(80):
        m = (lo + hi) / 2
        if m < (1 - c * m) ** (N - 1): lo = m
        else: hi = m
    return N * lo
rows = [dict(N=N, c=c, T=exact(N, c), lower=lower(N, c), upper=upper(N, c), product=product(N, c), pairs=N / (1 + c * (N - 1))) for N in range(2, 13) for c in (.001, .01, .05, .1, .2, .3, .5, .7, .9, .99)]
R["exact"] = dict(cases=len(rows), below_lower=sum(r["T"] < r["lower"] - 1e-9 for r in rows), above_upper=sum(r["T"] > r["upper"] + 1e-9 for r in rows), above_product=sum(r["T"] > r["product"] + 1e-9 for r in rows), below_pairs=sum(r["T"] < r["pairs"] - 1e-9 for r in rows), widest_lower=max(r["T"] / r["lower"] - 1 for r in rows), widest_product=max(r["product"] / r["T"] - 1 for r in rows), rows=rows)
print({k: v for k, v in R["exact"].items() if k != "rows"}, round(time.time() - t0, 1), flush=True)

# B. one busy file, tasks come as a Poisson stream
def busy(x, way, total, seed):
    rng = random.Random(seed); t = 0.0; last = -9.0; arr = []
    while t < total: t += rng.expovariate(x); arr.append(t)
    if way == "locks":
        free = 0.0; s = 0.0
        for a in arr: free = max(free, a) + 1; s += free - a
        return s / len(arr)
    heap = [(a + 1, a) for a in arr]; heapq.heapify(heap); s = 0.0
    while heap:
        end, a = heapq.heappop(heap)
        if last > end - 1: heapq.heappush(heap, (end + 1, a))
        else: last = end; s += end - a
    return s / len(arr)
R["busy"] = [dict(x=x, restart=float(np.mean([busy(x, "restart", 20000, s) for s in range(6)])), restart_formula=1 / (1 - x), locks=float(np.mean([busy(x, "locks", 40000, s) for s in range(6)])), locks_formula=1 + x / 2 / (1 - x)) for x in (.1, .3, .5, .7, .8, .9)]
for r in R["busy"]: print({k: round(v, 3) for k, v in r.items()}, flush=True)

# C. equal modules: N / (1 + c (N-1)) exactly
R["modules"] = [dict(m=m, N=N, T=float(np.mean([E.world(N, modules=m, total=4000, seed=s)[0] for s in range(4)])), formula=N / (1 + (N - 1) / m)) for m in (5, 10, 40) for N in (2, 4, 8, 16, 32, 64)]
print("modules, largest deviation", max(abs(r["T"] / r["formula"] - 1) for r in R["modules"]), flush=True)

# D. random collisions, larger N
def bigger(c, N):
    k = N / (N - 1); mean = lambda f: float(np.mean([f(s) for s in range(4)])); y = c * (N - 1)
    return dict(c=c, N=N, restart=mean(lambda s: E.world(N, c0=c, seed=s)[0]), told=mean(lambda s: E.world(N, c0=c, way="told", seed=s)[0]), locks=mean(lambda s: E.world_locks(N, c, seed=s)), uneven=mean(lambda s: E.world(N, c0=c, dist=1, seed=s)[0]), law=W(y) / c * k, law_told=math.log1p(y) / c * k, law_uneven=(math.sqrt(1 + 4 * y) - 1) / 2 / c * k, pairs=N / (1 + y))
R["coins"] = [bigger(c, N) for c in (.02, .05, .1) for N in (4, 16, 64, 160)]
for r in R["coins"]: print({k: round(v, 2) for k, v in r.items()}, flush=True)

# E. one busy file plus random collisions: the formula with two numbers
cases = [(way, q, c0, N, float(np.mean([E.world(N, q=q, c0=c0, way=way, total=600, seed=s)[0] for s in range(3)])), E.law(q * q + (1 - q * q) * c0, q, N, way)) for q in (.05, .1, .2, .3, .5) for c0 in (0, .01, .03, .1) for N in (2, 4, 8, 16, 32, 64) for way in ("restart", "told")]
for way in ("restart", "told"): e = np.array([abs(math.log(r[5] / r[4])) for r in cases if r[0] == way]); R["two_" + way] = dict(cases=len(e), mean=float(e.mean()), median=float(np.median(e)), largest=float(e.max())); print(way, R["two_" + way], flush=True)

# F. plans for random collisions: greedy in the given order, most collisions first, and the proven limit
def coin_table(B, c, seed): U = np.triu(np.random.default_rng(seed).random((B, B)) < c, 1); return (U | U.T).astype(np.uint8)
def plans(B, c):
    a, b = [], []
    for s in range(3): C = coin_table(B, c, s); a.append(E.plan(C, B, mode=0)); b.append(E.plan(C, B, mode=1))
    return dict(B=B, c=c, in_order=float(np.mean(a)), most_first=float(np.mean(b)), greedy_law=math.log1p(c * B) / c, limit=1 + 2 / c * math.log(math.e * c * B), agents_together=W(c * B) / c)
R["plans"] = [plans(B, c) for B, c in ((1000, .05), (1000, .1), (1000, .2), (2000, .05))]
for r in R["plans"]: print({k: round(v, 2) for k, v in r.items()}, flush=True)

# G. repair: an overtaken agent has to do only a part r of the work again
def repaired(c, N, r):
    T = float(np.mean([E.replay(coin_table(3000, c, 50 + s), N, "repair", s, repair=r)[0] for s in range(2)])); g = 1 - 1 / N; return dict(c=c, N=N, r=r, T=T, formula=E.solve(lambda T: 1 + r * -math.expm1(-c * g * T) * math.exp(min(700, r * c * g * T)), N))
R["repair"] = [repaired(.05, N, r) for r in (.1, .25, .5) for N in (4, 16, 64)]
for r in R["repair"]: print({k: round(v, 3) for k, v in r.items()}, flush=True)
R["seconds"] = round(time.time() - t0, 1); json.dump(R, open(os.path.join(HERE, "results", "theory_check.json"), "w"), indent=1); print(R["seconds"], "seconds")
