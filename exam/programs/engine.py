"""Python side of engine.c."""
import collections, ctypes, math, os
import numpy as np
from scipy.special import lambertw
HERE = os.path.dirname(os.path.abspath(__file__)); L = ctypes.CDLL(os.path.join(HERE, "engine.dylib")); D, I, U = ctypes.c_double, ctypes.c_int, ctypes.c_uint64
L.world.restype = D; L.world.argtypes = [I, D, I, D, I, I, D, D, U, ctypes.POINTER(D)]; L.world_locks.restype = D; L.world_locks.argtypes = [I, D, D, D, U]
WAYS = dict(restart=0, told=1, locks=2, repair=3)

def table(sets):
    """bytes: 1 if two tasks touch a common place"""
    n = len(sets); C = np.zeros((n, n), np.uint8); by = collections.defaultdict(list)
    for i, s in enumerate(sets):
        for f in s: by[f].append(i)
    for l in by.values():
        if len(l) > 1: a = np.array(l); C[np.ix_(a, a)] = 1
    np.fill_diagonal(C, 0); return C, {f: len(l) for f, l in by.items()}

def replay(C, N, way="restart", seed=0, repair=1.0, dur=None):
    """T = merged tasks per unit of time (the clock starts when the last agent has started), work = units of work per merged task"""
    C = np.ascontiguousarray(C, np.uint8); M = len(C); first = np.sort(np.random.default_rng(seed).random(N)) if N > 1 else np.zeros(1); out = np.zeros(4)
    L.replay(I(M), C.ctypes.data_as(ctypes.c_void_p), I(N), first.ctypes.data_as(ctypes.c_void_p), I(WAYS[way]), D(repair), None if dur is None else np.ascontiguousarray(dur, float).ctypes.data_as(ctypes.c_void_p), out.ctypes.data_as(ctypes.c_void_p), None); assert out[3] == M
    return M / (out[0] - first[-1]), out[1] / M

def plan(C, N, look=None, mode=1):
    C = np.ascontiguousarray(C, np.uint8); M = len(C); return M / L.plan(I(M), C.ctypes.data_as(ctypes.c_void_p), I(N), I(look or M), I(mode), None)

def clique(C):
    """share of the tasks in the largest group found in which every two collide, and its members"""
    C = np.ascontiguousarray(C, np.uint8); M = len(C); m = np.zeros(M, np.int32); k = L.clique(I(M), C.ctypes.data_as(ctypes.c_void_p), m.ctypes.data_as(ctypes.c_void_p)); m = np.flatnonzero(m); assert len(m) == k and (C[np.ix_(m, m)].sum() == k * (k - 1)); return k / M, m

def world(N, q=0.0, modules=0, c0=0.0, way="restart", dist=0, warm=30.0, total=1000.0, seed=0):
    w = D(0); T = L.world(N, q, modules, c0, WAYS[way], dist, warm, total, seed, ctypes.byref(w)); return T, w.value
world_locks = lambda N, c, warm=30.0, total=1000.0, seed=0: L.world_locks(N, c, warm, total, seed)

W = lambda x: float(np.real(lambertw(x)))
def solve(price, N):
    """the T with T * price(T) = N; price returns None beyond its pole"""
    lo, hi = 0.0, float(N)
    for _ in range(100):
        m = (lo + hi) / 2; p = price(m)
        if p is None or m * p > N: hi = m
        else: lo = m
    return lo
def law(c, q, N, way="restart"):
    """two numbers of a codebase: collision number c, share q of the tasks that touch the busiest file"""
    if N <= 1: return 1.0
    g = 1 - 1 / N; c0 = max(0.0, c - q * q); E = (lambda y: math.exp(min(y, 700))) if way == "restart" else (lambda y: math.expm1(min(y, 700)) / y if y > 1e-12 else 1.0); h = 1 if way == "restart" else 2
    return solve(lambda T: None if q * g * T >= 1 else E(c0 * g * T) * (1 + q * q * g * T / h / (1 - q * g * T)), N)
one = lambda c, N: 1.0 if N <= 1 else W(c * (N - 1)) / c * N / (N - 1)
