"""Reads the main line of the repositories since November 2024: for every step its commit (first 16 signs), its time and the files it changed.
For every pull request of pulls.json.gz: K = steps of the main line between the point where it branched off and the base commit of the trial merge, the number of files it changes,
whether one of these K steps changed one of them, and whether the main line as a whole did so. No contents, no names of people.
Two copies at a time, each deleted when its table is written. A copy that grows beyond 1.2 GB or takes longer than 8 minutes is given up.
Usage: history.py SCRATCH_FOLDER LIST_OF_REPOSITORIES.txt"""
import gzip, json, os, queue, re, shutil, signal, subprocess, sys, threading, time
HERE = os.path.dirname(os.path.abspath(__file__)); SCRATCH = sys.argv[1]; SINCE = "2024-11-01"; lock = threading.Lock(); LOG = open(os.path.join(HERE, "history.log"), "a", buffering=1); os.makedirs(SCRATCH, exist_ok=True); os.makedirs(os.path.join(HERE, "tables"), exist_ok=True)
ENV = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_ASKPASS="/usr/bin/true", GIT_NO_LAZY_FETCH="1", GIT_LFS_SKIP_SMUDGE="1")
def log(*a):
    with lock: print(time.strftime("%H:%M:%S"), *a, file=LOG)
def size(d):
    s = 0
    for r, _, fs in os.walk(d):
        for f in fs:
            try: s += os.path.getsize(os.path.join(r, f))
            except OSError: pass
    return s
def run(args, d=None, most=480):
    p = subprocess.Popen(["git", "-c", "core.quotepath=off", "-c", "gc.auto=0", *args], env=ENV, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, start_new_session=True); t = time.time()
    while p.poll() is None:
        if time.time() - t > most or (d and size(d) > 1.2e9): os.killpg(p.pid, signal.SIGTERM); p.wait(); return "given up"
        time.sleep(.5)
    return p.stderr.read().decode("utf8", "replace")[-160:].replace("\n", " ") if p.returncode else ""
PULLS = json.load(gzip.open(os.path.join(HERE, "pulls.json.gz")))
def ask(d, *a): p = subprocess.run(["git", "-c", "core.quotepath=off", *a], cwd=d, env=ENV, capture_output=True, timeout=120); return p.stdout.decode("utf8", "replace") if p.returncode == 0 else None
PAIR = re.compile(r"[0-9a-f]{40} [0-9a-f]{40}$")
def pulls(repo, d, S):
    """S: commit -> files of this step of the main line"""
    L = PULLS[repo]; out, why = [], {}
    def no(w): why[w] = why.get(w, 0) + 1
    there = {l.split("\t")[1] for l in (ask(d, "ls-remote", "origin", "refs/pull/*/head") or "").split("\n") if "\t" in l}; want = [x for x in L if f"refs/pull/{x[0]}/head" in there]
    for k in range(0, len(want), 100): run(["-C", d, "fetch", "--quiet", "--no-tags", "--filter=blob:none", f"--shallow-since={SINCE}", "origin", *[f"+refs/pull/{x[0]}/head:refs/pr/{x[0]}" for x in want[k:k + 100]]], d, 240)
    G = {}
    for l in (ask(d, "log", "--all", "--format=%H %T %P") or "").split("\n"):
        w = l.split()
        if w: G[w[0]] = (w[1], w[2:])
    found, pairs = [], []
    for x in L:
        n, agent, y, state, base, created, anchor, files, ref, head = x
        if f"refs/pull/{n}/head" not in there: no("pull request gone"); continue
        if head not in G: no("its last commit is gone"); continue
        if base not in S: no("base not on the main line"); continue
        have, todo = set(), [head]
        while todo:
            h = todo.pop()
            if h in have or h not in G: continue
            have.add(h); todo += G[h][1]
        over, h = [], base                      # steps of the main line that the pull request does not contain, newest first
        while h in S and h not in have: over.append(h); h = G[h][1][0] if G[h][1] else ""
        if h not in have or h not in G: no("branched off before November 2024 or without a common commit"); continue
        found.append((x, h, over)); pairs += [G[h][0] + " " + G[head][0], G[h][0] + " " + G[base][0]]
    diff, key = {}, None; raw = subprocess.run(["git", "-c", "core.quotepath=off", "diff-tree", "-r", "--name-only", "--no-renames", "--stdin"], input="\n".join(dict.fromkeys(pairs)) + "\n", cwd=d, env=ENV, capture_output=True, text=True, errors="replace", timeout=600).stdout
    for l in raw.split("\n"):
        if PAIR.match(l): key = l; diff[key] = set()
        elif l and key: diff[key].add(l)
    for (n, agent, y, state, base, created, anchor, files, ref, head), h, over in found:
        mine, theirs = diff.get(G[h][0] + " " + G[head][0], set()), diff.get(G[h][0] + " " + G[base][0], set())
        if not mine: no("changes no file"); continue
        k = next((i + 1 for i, o in enumerate(reversed(over)) if S[o] & mine), 0); out.append([n, y, len(over), len(mine), k, int(bool(mine & theirs)), agent, state, created, base[:16]])
    return out, why
def read(repo):
    name = repo.replace("/", "--"); d = os.path.join(SCRATCH, "h--" + name + ".git"); out = os.path.join(HERE, "tables", name + ".json.gz")
    if os.path.exists(out): return
    while shutil.disk_usage(HERE).free < 8.3e9: log("waiting for space"); time.sleep(60)
    t = time.time(); shutil.rmtree(d, ignore_errors=True); bad = run(["clone", "--quiet", "--bare", "--single-branch", "--no-tags", "--filter=blob:none", f"--shallow-since={SINCE}", f"https://github.com/{repo}.git", d], d)
    try:
        if bad: return log(repo, "FAILED", bad)
        mb = size(d) / 1e6; raw = subprocess.run(["git", "-c", "core.quotepath=off", "log", "--first-parent", "-m", "--no-renames", "--name-only", "-z", "--format=%x02%H%x1f%ct%x03", "HEAD"], cwd=d, env=ENV, capture_output=True, timeout=600).stdout.decode("utf8", "replace")
        cut = set(open(os.path.join(d, "shallow")).read().split()) if os.path.exists(os.path.join(d, "shallow")) else set(); steps, ids, S = [], {}, {}
        for rec in re.split(r"\x02(?=[0-9a-f]{40}\x1f)", raw)[1:]:
            head, _, files = rec.partition("\x03"); h, ct = head.split("\x1f")
            F = [x for x in (x.lstrip("\n") for x in files.split("\0")) if x] if h not in cut else None; steps.append([h[:16], int(ct), None if F is None else [ids.setdefault(x, len(ids)) for x in F]])
            if F is not None: S[h] = set(F)
        steps.reverse(); mine, why = pulls(repo, d, S); json.dump(dict(repo=repo, read=time.strftime("%Y-%m-%d"), names=list(ids), steps=steps, pulls=mine, left_out=why), gzip.open(out, "wt"), separators=(",", ":")); log(f"{repo}: {len(steps)} steps, {len(ids)} files, {len(mine)} of {len(PULLS[repo])} pull requests {why}, {mb:.0f} MB, {time.time() - t:.0f} s")
    finally: shutil.rmtree(d, ignore_errors=True)
Q = queue.Queue()
PULLS = {l.strip(): PULLS[l.strip()] for l in open(sys.argv[2]) if l.strip()}
for r in PULLS: Q.put(r)
def work():
    while True:
        try: r = Q.get_nowait()
        except queue.Empty: return
        try: read(r)
        except Exception as e: log(r, "ERROR", type(e).__name__, str(e)[:150])
T = [threading.Thread(target=work) for _ in range(2)]
for t in T: t.start()
for t in T: t.join()
log("ALL DONE", sys.argv[2])
