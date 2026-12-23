"""Exact numbers for the world of random collisions with unit work: the last N-1 attempts (merged or not) are a Markov chain.
Is T between the two solutions of  T = N (1-c)^((N-1)T/N)  and  T = N exp(-c (N-1) T/N) ?"""
import numpy as np
from scipy.special import lambertw
W = lambda x: float(np.real(lambertw(x)))
def exact(N, c):
    m = N - 1; S = 1 << m; q = 1 - c; pop = np.array([bin(s).count("1") for s in range(S)]); p = q ** pop; mask = S - 1; s = np.arange(S); a, b = (s << 1 & mask) | 1, s << 1 & mask
    v = np.full(S, 1 / S)
    for it in range(20000):
        w = np.zeros(S); np.add.at(w, a, v * p); np.add.at(w, b, v * (1 - p)); 
        if it % 50 == 0 and np.abs(w - v).max() < 1e-15: break
        v = w
    return N * (v @ p), v, pop
worst = []
for N in range(2, 13):
    for c in (.001, .01, .05, .1, .2, .3, .5, .7, .9, .99):
        T, v, pop = exact(N, c); g = -np.log1p(-c); lo = W(g * (N - 1)) / g * N / (N - 1); hi = W(c * (N - 1)) / c * N / (N - 1); hi2 = None
        # upper bound with the product form p = (1 - c p)^(N-1)
        lo_, hi_ = 0.0, 1.0
        for _ in range(80):
            mid = (lo_ + hi_) / 2
            if mid < (1 - c * mid) ** (N - 1): lo_ = mid
            else: hi_ = mid
        up = N * lo_
        worst.append((T - lo, up - T, N, c, T, lo, up, hi))
bad = [w for w in worst if w[0] < -1e-9 or w[1] < -1e-9]
print("cases", len(worst), "outside the two bounds:", len(bad)); print(bad[:5])
for w in worst:
    if w[2] in (3, 6, 12) and w[3] in (.05, .3, .9): print("N %d c %.2f  T %.5f  lower %.5f  upper(product) %.5f  upper(exp) %.5f" % (w[2], w[3], w[4], w[5], w[6], w[7]))
