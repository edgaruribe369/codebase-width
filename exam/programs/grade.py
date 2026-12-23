"""Grades the marks of marks.md from the result files. Usage: grade.py FILES.json [LINES.json]"""
import json, math, os, re, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); NS = [1, 2, 4, 8, 16, 32, 64]; load = lambda f: json.load(open(os.path.join(HERE, "results", f)))
err = lambda R, f, t, k=slice(1, None): np.array([[abs(math.log(a / b)) for a, b in zip(f(r), t(r))][k] for r in R])
KIND = [("change log or version", r"(^|/)(change ?log|changes|release[-_ ]?notes|news|whats[-_]?new|history)[^/]*(/|$)|(^|/)(version|__version__|_version)[^/]*$|(^|/)\.?changeset"), ("lock file", r"(^|/)([^/]*[-.]lock(\.[a-z]+)?|[^/]*lock\.(ya?ml|json|toml)|go\.sum|npm-shrinkwrap\.json)$"),
        ("list of dependencies or settings", r"(^|/)(package\.json|cargo\.toml|pyproject\.toml|go\.mod|setup\.(py|cfg)|requirements[^/]*\.(txt|in)|gemfile|composer\.json|pom\.xml|build\.gradle[^/]*|[^/]*\.gradle|[^/]*\.csproj|directory\.packages\.props|versions\.props|[^/]*\.bazel|cmakelists\.txt|meson\.build|makefile)$|^\.github/|\.pre-commit"),
        ("made by a program", r"generated|\.gen\.|(^|/)gen/|openapi|schema\.json|\.snap$|snapshot|\.pb\.go$|zz_|_pb2|translation\.json|(^|/)locales?/|i18n")]
def kind(name):
    for k, p in KIND:
        if re.search(p, name.lower()): return k
    return "written by hand"

def marks(F, L=None):
    out = []; add = lambda key, text, value, ok: out.append(dict(mark=key, text=text, value=value, met=bool(ok)))
    e = err(F, lambda r: r["law"], lambda r: r["restart"]); add("1", "two-number law, same tasks: median error over all cells <= 10%", round(float(np.median(e)), 4), np.median(e) <= .10)
    p = float(np.mean(e.mean(1) <= .15)); add("1b", "average error of a project <= 15% in at least 80% of the projects", round(p, 3), p >= .8)
    o = np.array([r["one_shuffled"][-1] / r["shuffled"][-1] for r in F]); add("2", "the collision number alone promises more than 1.5 times too much at N=64 in at least 80% of the projects", round(float(np.mean(o > 1.5)), 3), np.mean(o > 1.5) >= .8)
    v = np.array([r["plan"][-1] / min(64, 1 / r["q"]) for r in F]); add("3", "a planner reaches at least 95% of min(64, 1/q) in at least 90% of the projects", round(float(np.mean(v >= .95)), 3), np.mean(v >= .95) >= .9)
    fc = {k: float(np.median(err(F, lambda r: r["fc"][k], lambda r: r["restart"]))) for k in F[0]["fc"]}; add("4", "forecast from the first half: the law's median error is below 25% and below those of the straight line, of pair counting, of the power law and of the collision number alone", {k: round(x, 4) for k, x in fc.items()}, fc["law"] <= .25 and all(fc["law"] < fc[k] for k in ("line", "pairs", "power", "one")))
    add("4b", "the law's median error is at most 1.3 times that of replaying the first half", round(fc["law"] / fc["replay"], 3), fc["law"] <= 1.3 * fc["replay"])
    x = np.array([[a / b for a, b in zip(r["plan"], r["restart"])][1:] for r in F]); add("5", "planning gives at most twice as much as starting again, in at least 90% of all cells", round(float(np.mean(x <= 2)), 3), np.mean(x <= 2) >= .9)
    x = np.array([[a / b for a, b in zip(r["locks"], r["restart"])][3:5] for r in F]); add("6", "locks give 5% to 30% more than starting again (median over N=8 and 16)", round(float(np.median(x)), 3), 1.05 <= np.median(x) <= 1.30)
    x = np.array([r["second"]["near"][8] / r["second"]["c"] for r in F]); add("7", "tasks at most 8 steps apart collide at least 1.2 times as often as random pairs, in at least 80% of the projects", round(float(np.mean(x >= 1.2)), 3), np.mean(x >= 1.2) >= .8)
    x = np.array([r["second"]["q"] / r["without3"]["q"] for r in F]); add("8", "without the three busiest files (known from the first half) the ceiling 1/q rises at least 1.5 times in at least half of the projects", round(float(np.mean(x >= 1.5)), 3), np.mean(x >= 1.5) >= .5)
    k = [kind(r["names"][str(r["second"]["top"][0][0])]) for r in F]; x = float(np.mean([a != "written by hand" for a in k])); add("9", "the busiest file is a lock file, a list of dependencies, a change log or made by a program in at least half of the projects", round(x, 3), x >= .5)
    x = float(np.median([1 / r["q"] for r in F])); add("10", "the median ceiling 1/q lies between 4 and 15 tasks at the same time", round(x, 2), 4 <= x <= 15)
    s = [r["sizes"]["half_c"] for r in F]; x = float(np.median(s)); add("11", "cutting every task into two halves divides c by 1.5 to 3 (median), not by 4", round(1 / x, 2), 1.5 <= 1 / x <= 3)
    if L:
        by = {r["repo"]: r for r in F}; x = np.array([by[r["repo"]]["second"]["c"] / r["second"]["c"] for r in L]); add("12", "lines: c is at least 3 times smaller than for files in at least 80% of the projects", round(float(np.mean(x >= 3)), 3), np.mean(x >= 3) >= .8)
        e = err(L, lambda r: r["law"], lambda r: r["restart"], slice(1, 5)); add("13", "lines: the law's median error for N = 2 to 16 is at most 10%", round(float(np.median(e)), 4), np.median(e) <= .10)
    bad = [(r["repo"], r["kind"], N) for r in F + (L or []) for w in ("restart", "told", "locks", "plan", "shuffled") for N, t in zip(NS, r[w]) if t > 1 / r["q"] * (1 + 1.5 / (r["half"] * r["q"])) + 1e-9]; add("must", "no way of working is above the ceiling 1/q (nor above it by more than the rounding of a finite list)", len(bad), not bad)
    return out

if __name__ == "__main__":
    F = load(sys.argv[1]); L = load(sys.argv[2]) if len(sys.argv) > 2 else None; m = marks(F, L); print(len(F), "projects,", len(L or []), "with lines")
    for x in m: print("  met   " if x["met"] else "  MISSED", x["mark"], x["text"], "|", x["value"])
    json.dump(m, open(os.path.join(HERE, "results", "graded_" + sys.argv[1]), "w"), indent=1)
