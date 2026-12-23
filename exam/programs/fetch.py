"""Reads the main line of public git projects and writes one table of tasks per project (tables/OWNER--NAME.json.gz).
A task is one step of the main line (first-parent history of the default branch) whose message names a pull request.
Only commits and folder trees are loaded (no file contents). The copy is deleted as soon as the table is written.
No names and no addresses of people are stored.
Usage: fetch.py SCRATCH_FOLDER DEPTH OWNER/NAME [OWNER/NAME ...]"""
import gzip, json, os, re, shutil, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
PR = re.compile(r"\(#(\d+)\)|[Mm]erge pull request #(\d+)|[Aa]uto merge of #(\d+)|^Merge (?:[\w.-]+/[\w.-]+)?#(\d+)|\(gh-(\d+)\)|\bgh-(\d+):", re.M)
PRBODY = re.compile(r"^(?:PR-URL|Pull Request resolved|Closes|Pull-Request): *https://github\.com/[^/\s]+/[^/\s]+/pull/(\d+)", re.M)
# In this public copy the count of commits that are signed by coding agents is taken out. It was only printed for information. No result uses it.

def git(*a, cwd=None, timeout=3600):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_ASKPASS="/usr/bin/true", GIT_NO_LAZY_FETCH="1", GIT_LFS_SKIP_SMUDGE="1")
    return subprocess.run(["git", "-c", "core.quotepath=off", "-c", "gc.auto=0", *a], cwd=cwd, env=env, capture_output=True, timeout=timeout)

def size(d):
    return sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(d) for f in fs)

def read(repo, scratch, depth):
    name = repo.replace("/", "--"); d = os.path.join(scratch, name + ".git"); out = os.path.join(HERE, "tables", name + ".json.gz")
    if os.path.exists(out): return print(repo, "is there already", flush=True)
    shutil.rmtree(d, ignore_errors=True); t0 = time.time()
    p = git("clone", "--quiet", "--bare", "--single-branch", "--no-tags", "--filter=blob:none", f"--depth={depth}", f"https://github.com/{repo}.git", d)
    if p.returncode: shutil.rmtree(d, ignore_errors=True); return print(repo, "FAILED", p.stderr.decode("utf8", "replace")[-300:], flush=True)
    mb = size(d) / 1e6; t1 = time.time()
    head = git("rev-parse", "HEAD", cwd=d).stdout.decode().strip()
    # every commit of the copy: does an agent sign it?
    signed = {}
    for rec in git("log", "--format=%H%x1f%P%x1f%an%x1f%cn%x1f%x03", "HEAD", cwd=d).stdout.decode("utf8", "replace").split("\x03"):
        f = rec.strip("\n").split("\x1f")
        if len(f) >= 5: signed[f[0]] = (len(f[1].split()), False)
    raw = git("log", "--first-parent", "-m", "--no-renames", "--name-only", "-z", "--format=%x02%H%x1f%ct%x1f%P%x1f%B%x03", "HEAD", cwd=d).stdout.decode("utf8", "replace")
    shallow = set(open(os.path.join(d, "shallow")).read().split()) if os.path.exists(os.path.join(d, "shallow")) else set()
    steps = []; ids = {}
    for rec in raw.split("\x02")[1:]:
        meta, _, files = rec.partition("\x03"); h, ct, par, body = meta.split("\x1f", 3)
        if h in shallow: continue      # the oldest commit of a shallow copy: its change can't be seen
        subject = body.split("\n", 1)[0]; m = PR.search(subject) or PR.search(body[:400]) or PRBODY.search(body)
        names = [x.lstrip("\n") for x in files.split("\0")]; names = [x for x in names if x]
        steps.append(dict(t=int(ct), pr=int(next(g for g in m.groups() if g)) if m else 0, merge=int(len(par.split()) > 1), agent=0, f=[ids.setdefault(x, len(ids)) for x in names]))
    steps.reverse()
    single = [s for s in signed.values() if s[0] < 2]
    table = dict(repo=repo, head=head, read=time.strftime("%Y-%m-%d"), megabytes=round(mb, 1), commits=len(single), agent_commits=sum(s[1] for s in single), names=list(ids), steps=steps)
    with gzip.open(out, "wt") as g: json.dump(table, g, separators=(",", ":"))
    shutil.rmtree(d, ignore_errors=True)
    n = sum(s["pr"] > 0 for s in steps)
    print(f"{repo}: {len(steps)} steps, {n} with a pull request ({100 * n / max(1, len(steps)):.0f}%), {len(ids)} files, agents sign {100 * table['agent_commits'] / max(1, len(single)):.0f}% of {len(single)} commits, {mb:.0f} MB, {t1 - t0:.0f} + {time.time() - t1:.0f} s", flush=True)

if __name__ == "__main__":
    for r in sys.argv[3:]:
        try: read(r, sys.argv[1], int(sys.argv[2]))
        except Exception as e: print(r, "ERROR", type(e).__name__, str(e)[:200], flush=True)
