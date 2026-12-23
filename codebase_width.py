#!/usr/bin/env python3
"""codebase-width: how many coding agents fit into one codebase?

Reads the history of a git repository (only which files each change touched) and counts two numbers:

    c   the chance that two tasks touch a common file
    q   the share of the tasks that touch the busiest file

What follows from them: the ceiling 1/q, the merged tasks and the repeated work for N agents, the best number of agents for
given prices, and what it would bring to keep the busiest files out of the tasks. Needs Python 3.8 and git, nothing else.

    python codebase_width.py PATH_OF_THE_REPOSITORY
"""
import argparse
import fnmatch
import heapq
import json
import math
import os
import random
import re
import subprocess
import sys
import time

__version__ = "0.1.0"

# how the platforms name a pull request (merge request) in the message of a step of the main line
PULL = re.compile(
    r"\(#(\d+)\)|merge pull request #(\d+)|auto merge of #(\d+)|^merge (?:[\w.-]+/[\w.-]+)?#(\d+)|\(gh-(\d+)\)|\bgh-(\d+):"
    r"|\(pull request #(\d+)\)|see merge request \S*!(\d+)|^(?:pr-url|pull request resolved|pull-request): *\S+/pull/(\d+)",
    re.M | re.I,
)

# what kind of file is it (guessed from the name only), and what helps
KINDS = [
    ("a change log or a version number",
     r"(^|/)(change ?logs?|release[-_ ]?notes|whats[-_]?new)([-_.][^/]*)?(/|$)|(^|/)(changes|news|history)(\.(md|rst|txt|adoc|html))?(/|$)|(^|/)\.?changesets?(/|$)|(^|/)_{0,2}version_{0,2}(\.[a-z]+)*$",
     "give every change its own small file and collect them at the release"),
    ("a lock file", r"(^|/)([^/]*[-.]lock(\.[a-z]+)?|[^/]*lock\.(ya?ml|json|toml)|go\.sum|npm-shrinkwrap\.json)$",
     "don't merge it, let a program write it anew after the merge"),
    ("a list of dependencies or settings",
     r"(^|/)(package\.json|cargo\.toml|pyproject\.toml|go\.mod|setup\.(py|cfg)|requirements[^/]*\.(txt|in)|gemfile|composer\.json|pom\.xml|build\.gradle[^/]*|[^/]*\.gradle|[^/]*\.csproj"
     r"|directory\.packages\.props|versions\.props|[^/]*\.bazel|cmakelists\.txt|meson\.build|makefile)$|^\.github/|\.pre-commit",
     "bundle the updates, and give each part of the project its own list"),
    ("made by a program", r"generated|\.gen\.|(^|/)gen/|openapi|schema\.json|\.snap$|snapshot|\.pb\.go$|zz_|_pb2|translation\.json|(^|/)locales?/|i18n",
     "don't merge it, make it anew after the merge"),
]
BY_HAND = ("written by hand", "split it along the things that tasks change; if it's a list, keep one small file per entry")


# ---------------------------------------------------------------------------------------------- reading the history
def git(path, *args):
    p = subprocess.run(["git", "-C", path, "-c", "core.quotepath=off", *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if p.returncode:
        raise SystemExit("git says: " + p.stderr.decode("utf8", "replace").strip())
    return p.stdout.decode("utf8", "replace")


def read_steps(path, revision, limit):
    """The newest `limit` steps of the main line, oldest first: (time, names a pull request, files)."""
    raw = git(path, "log", "--first-parent", "-m", "--no-renames", "--name-only", "-z", f"--max-count={limit}", "--format=%x02%H%x1f%ct%x1f%B%x03", revision)
    shallow, cut = os.path.join(path, git(path, "rev-parse", "--git-path", "shallow").strip()), set()
    if os.path.exists(shallow):
        with open(shallow) as f:
            cut = set(f.read().split())
    steps = []
    for record in re.split("\x02(?=[0-9a-f]{40,64}\x1f)", raw)[1:]:  # some messages contain the separators themselves
        head, _, names = record.rpartition("\x03")
        commit, seconds, message = head.split("\x1f", 2)
        if commit in cut:  # the oldest commit of a shallow copy: what it changed can't be seen
            continue
        files = frozenset(n for n in (x.lstrip("\n") for x in names.split("\0")) if n)
        steps.append((int(seconds), bool(PULL.search(message)), files))
    steps.reverse()
    return steps


def read_tasks(path, revision="HEAD", last=1000, kind="auto", ignore=()):
    """A task is one step of the main line. If at least half of the steps name a pull request, only those count (kind 'auto')."""
    limit, before = 2 * last + 50, -1
    while True:
        steps = read_steps(path, revision, limit)
        pulls = sum(p for _, p, _ in steps)
        use_pulls = kind == "pulls" or (kind == "auto" and pulls >= len(steps) / 2 and pulls > 0)
        tasks = [(t, f) for t, p, f in steps if f and (p or not use_pulls)]
        if len(tasks) >= last or len(steps) == before:
            break
        before, limit = len(steps), 2 * limit
    tasks = tasks[-last:]
    if ignore:
        tasks = [(t, frozenset(n for n in f if not any(fnmatch.fnmatch(n, g) or fnmatch.fnmatch(os.path.basename(n), g) for g in ignore))) for t, f in tasks]
    return [f for _, f in tasks], [t for t, _ in tasks], "merged pull requests" if use_pulls else "commits on the main line"


# ---------------------------------------------------------------------------------------------- counting
def count_files(tasks):
    n = {}
    for t in tasks:
        for f in t:
            n[f] = n.get(f, 0) + 1
    return n


def collisions(tasks):
    """For every task a whole number whose bit j is 1 if the task touches a common file with task j."""
    who = {}
    for i, t in enumerate(tasks):
        for f in t:
            who[f] = who.get(f, 0) | 1 << i
    out = []
    for i, t in enumerate(tasks):
        m = 0
        for f in t:
            m |= who[f]
        out.append(m & ~(1 << i))
    return out


def ones(x):
    return bin(x).count("1")


class Codebase:
    """The two numbers of a list of tasks (sets of files, oldest first)."""

    def __init__(self, tasks):
        self.tasks, n = tasks, len(tasks)
        if n < 2:
            raise SystemExit("At least two tasks are needed.")
        self.hit = collisions(tasks)
        self.c = sum(map(ones, self.hit)) / (n * (n - 1))
        self.files = sorted(count_files(tasks).items(), key=lambda a: (-a[1], a[0]))
        self.q = self.files[0][1] / n if self.files else 0.0
        lags = [sum(self.hit[i] >> (i + d) & 1 for i in range(n - d)) / (n - d) for d in range(1, min(65, n))]
        self.near = [sum(lags[:k]) / k for k in range(1, len(lags) + 1)]  # near[k-1]: pairs at most k steps apart

    def c_at(self, agents):
        """The tasks that N agents have in hand are neighbors in the list, so pairs at most N steps apart count."""
        return self.near[min(max(1, int(agents)), len(self.near)) - 1]

    def throughput(self, agents, way="restart"):
        return throughput(self.c_at(agents), self.q, agents, way)


def throughput(c, q, agents, way="restart"):
    """Merged tasks in the time of one attempt. Solves  N = T e^((c-q^2)T') (1 + q^2 T'/(1-qT')),  T' = (1-1/N) T.
    way 'restart': an agent that was overtaken finds out at the end and starts again. way 'locks': a task waits while a colliding one is worked on."""
    if agents <= 1:
        return float(agents)
    rest, others = max(0.0, c - q * q), 1 - 1 / agents

    def needed(t):  # agents needed for throughput t
        x = others * t
        if q * x >= 1:
            return math.inf
        y = min(rest * x, 700.0)
        if way == "restart":
            return t * math.exp(y) * (1 + q * q * x / (1 - q * x))
        return t * (math.expm1(y) / y if y > 1e-12 else 1.0) * (1 + q * q * x / (2 * (1 - q * x)))

    low, high = 0.0, float(agents)
    for _ in range(100):
        mid = (low + high) / 2
        if needed(mid) > agents:
            high = mid
        else:
            low = mid
    return min(low, 1 / q) if q > 0 else low


def replay(hit, agents, seed=0):
    """The tasks in their real order, `agents` at work, attempts of one unit; whoever was overtaken by a colliding merge starts again.
    Returns merged tasks per unit of time and attempts per merged task."""
    rng, n = random.Random(seed), len(hit)
    starts = sorted(rng.random() for _ in range(agents)) if agents > 1 else [0.0]
    ends, task, late = [], {}, set()
    following, merged, attempts, now = 0, 0, 0, 0.0
    for a, s in enumerate(starts):
        if following < n:
            task[a], following = following, following + 1
            heapq.heappush(ends, (s + 1, a))
            attempts += 1
    while merged < n:
        now, a = heapq.heappop(ends)
        if a in late:
            late.discard(a)
        else:
            merged += 1
            mask = hit[task.pop(a)]
            late.update(b for b, t in task.items() if mask >> t & 1)
            if following >= n:
                continue
            task[a], following = following, following + 1
        heapq.heappush(ends, (now + 1, a))
        attempts += 1
    return n / (now - starts[-1]), attempts / n


def planned(code, agents, each=4):
    """Merged tasks per unit of time for a planner with a short list: it sees the next `each` open tasks per agent and nothing about later ones.
    In every round it takes the oldest open task that touches the busiest file, then the others in their order, skipping what collides with one already taken."""
    n, busiest = len(code.tasks), code.files[0][0] if code.files else None
    waiting, following, rounds = [], 0, 0
    while waiting or following < n:
        more = min(n - following, each * agents - len(waiting))
        waiting += range(following, following + more)
        following += more
        first = next((i for i in waiting if busiest in code.tasks[i]), None)
        taken, blocked = [], 0
        for i in ([] if first is None else [first]) + waiting:
            if len(taken) < agents and not blocked >> i & 1:
                taken.append(i)
                blocked |= code.hit[i] | 1 << i
        gone = set(taken)
        waiting = [i for i in waiting if i not in gone]
        rounds += 1
    return n / rounds


def rounds_enough(hit):
    """With this many rounds, and enough agents, a simple plan works off the whole list without a collision: take out the task with the
    fewest collisions among the remaining ones, again and again, and plan in the opposite order. Then no task meets as many earlier ones as there are rounds."""
    n, most = len(hit), 0
    degree, left = [ones(h) for h in hit], (1 << n) - 1
    heap = [(d, i) for i, d in enumerate(degree)]
    heapq.heapify(heap)
    while heap:
        d, i = heapq.heappop(heap)
        if not left >> i & 1 or d != degree[i]:
            continue
        most, left = max(most, d), left & ~(1 << i)
        others = hit[i] & left
        while others:
            low = others & -others
            j = low.bit_length() - 1
            degree[j] -= 1
            heapq.heappush(heap, (degree[j], j))
            others ^= low
    return most + 1


def advice(name):
    """(kind of the file, what helps), guessed from its name"""
    for kind, pattern, remedy in KINDS:
        if re.search(pattern, name.lower()):
            return kind, remedy
    return BY_HAND


def best_number(code, worth, way, most=256):
    """The number of agents with the largest gain, if a merged task is worth `worth` times what one attempt costs."""
    return max(range(0, most + 1), key=lambda n: (round(worth * (code.throughput(n, way) if n else 0.0) - n, 9), -n))


# ---------------------------------------------------------------------------------------------- the report
def report(code, times, kind, agents, worth, show, seeds=5):
    n = len(code.tasks)
    day = lambda t: time.strftime("%Y-%m-%d", time.gmtime(t))
    out = dict(version=__version__, tasks=n, kind=kind, first=day(times[0]), last=day(times[-1]), c=code.c, width=1 / code.c if code.c else None, c_near=code.c_at(8), q=code.q, ceiling=1 / code.q if code.q else None, plan=n / rounds_enough(code.hit), rows=[], best=[], files=[])
    for a in agents:
        runs = [replay(code.hit, a, s) for s in range(seeds if a > 1 else 1)]
        out["rows"].append(dict(agents=a, restart=code.throughput(a), replayed=sum(r[0] for r in runs) / len(runs), attempts=sum(r[1] for r in runs) / len(runs), locks=code.throughput(a, "locks"), planned=planned(code, a)))
    for w in worth:
        out["best"].append(dict(worth=w, restart=best_number(code, w, "restart"), locks=best_number(code, w, "locks")))
    gone = set()
    for name, k in code.files[:show]:
        gone.add(name)
        rest = Codebase([t - gone for t in code.tasks])
        out["files"].append(dict(file=name, kind=advice(name)[0], advice=advice(name)[1], share=k / n, ceiling_without=1 / rest.q if rest.q else None, restart16_without=rest.throughput(16)))
    return out


def text(r):
    num = lambda x: "no limit" if x is None else f"{x:.1f}"
    lines = [f"{r['tasks']} tasks ({r['kind']}), {r['first']} to {r['last']}", ""]
    lines += [f"  c  two random tasks touch a common file            {100 * r['c']:5.1f} %   (width 1/c: {num(r['width'])})"]
    lines += [f"     two tasks at most 8 steps apart                 {100 * r['c_near']:5.1f} %"]
    lines += [f"  q  tasks that touch the busiest file               {100 * r['q']:5.1f} %   {r['files'][0]['file'] if r['files'] else ''}"]
    lines += [f"  CEILING 1/q: no more tasks than this can be finished in the time of one: {num(r['ceiling'])}"]
    lines += [f"     A plan can reach (proven for these tasks, with enough agents):         {num(r['plan'])}", ""]
    lines += ["  Merged tasks in the time of one, if the agents", "", "           start again after a collision    wait for locks    follow a plan *    Starting again takes so many", "  agents      replayed       formula            formula          replayed      attempts per merged task"]
    lines += [f"  {x['agents']:6d}   {x['replayed']:11.1f}   {x['restart']:11.1f}   {x['locks']:16.1f}   {x['planned']:15.1f}   {x['attempts']:16.1f}" for x in r["rows"]]
    lines += ["  * Four open tasks for each agent are known. In every round first one that touches the busiest file, then the others in their order,", "    skipping what collides."]
    lines += ["", "  Best number of agents, if a merged task is worth so many attempts of one agent:", "  worth    start again    with locks"]
    lines += [f"  {x['worth']:5g}    {x['restart']:11d}    {x['locks']:10d}" for x in r["best"]]
    lines += ["", "  The busiest files. What if no task had to touch this file and those above it?", "  tasks     ceiling   16 agents merge   file"]
    lines += [f"  {100 * x['share']:4.1f} %   {num(x['ceiling_without']):>7s}   {x['restart16_without']:15.1f}   {x['file']}" for x in r["files"]]
    if r["files"]:
        x = r["files"][0]
        lines += ["", f"  {x['file']} looks like it's {x['kind']}. What helps: {x['advice']}."]
    return "\n".join(lines)


def main(argv=None):
    p = argparse.ArgumentParser(prog="codebase_width.py", description="How many coding agents fit into one codebase? Counts it from the git history.")
    p.add_argument("path", nargs="?", default=".", help="folder of the repository (default: here)")
    p.add_argument("--revision", default="HEAD", help="branch or commit whose main line is read (default: HEAD)")
    p.add_argument("--last", type=int, default=1000, help="how many of the newest tasks (default: 1000)")
    p.add_argument("--tasks", choices=["auto", "pulls", "commits"], default="auto", help="what is a task: merged pull requests, or every step of the main line (default: pull requests if at least half of the steps name one)")
    p.add_argument("--ignore", action="append", default=[], metavar="PATTERN", help="files that tasks no longer touch by hand, for example '*.lock' (may be repeated)")
    p.add_argument("--agents", default="1,2,4,8,16,32,64", help="numbers of agents for the table")
    p.add_argument("--worth", default="2,5,10", help="value of a merged task, in attempts of one agent, for the best number of agents")
    p.add_argument("--files", type=int, default=5, help="how many busy files to show (default: 5)")
    p.add_argument("--json", action="store_true", help="print everything as JSON")
    p.add_argument("--version", action="version", version=__version__)
    a = p.parse_args(argv)
    tasks, times, kind = read_tasks(a.path, a.revision, a.last, a.tasks, a.ignore)
    if len(tasks) < 2:
        raise SystemExit("Fewer than two tasks found. Try --tasks commits, or a repository with more history.")
    r = report(Codebase(tasks), times, kind, [int(x) for x in a.agents.split(",")], [float(x) for x in a.worth.split(",")], a.files)
    print(json.dumps(r, indent=1) if a.json else text(r))
    if len(tasks) < 200 and not a.json:
        print(f"\n  Only {len(tasks)} tasks: take the numbers as a rough guide.")


if __name__ == "__main__":
    main()
