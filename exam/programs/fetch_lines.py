"""Like fetch.py, but places are lines instead of files (for a part of the projects, because file contents have to be loaded).
Every line of a file keeps a number for its whole life. A changed block of a task touches: the lines it removes or replaces, the lines it adds, and the line
before and the line behind the block (git reports a conflict when two blocks overlap or touch). A replaced line keeps its number.
Writes line_tables/OWNER--NAME.json.gz with one set of numbers per task, in the order and with the task rule of fetch.py.
Usage: fetch_lines.py SCRATCH_FOLDER DEPTH OWNER/NAME ..."""
import gzip, json, os, re, shutil, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetch import git, size, PR, PRBODY, HERE
HUNK = re.compile(rb"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")

class File:
    """the numbers of the lines of one file; lines that were there from the start get their numbers when they are first needed"""
    __slots__ = ("ids", "orig")
    def __init__(self): self.ids = []; self.orig = 0
    def grow(self, n, new):
        while len(self.ids) < n: self.ids.append(new()); self.orig += 1

def read(repo, scratch, depth, keep=2000):
    name = repo.replace("/", "--"); d = os.path.join(scratch, name + ".lines.git"); out = os.path.join(HERE, "line_tables", name + ".json.gz"); os.makedirs(os.path.dirname(out), exist_ok=True)
    if os.path.exists(out): return print(repo, "is there already", flush=True)
    head = json.load(gzip.open(os.path.join(HERE, "tables", name + ".json.gz")))["head"]      # the same end point as in the table of files
    shutil.rmtree(d, ignore_errors=True); t0 = time.time()
    p = git("init", "--quiet", "--bare", d)
    p = git("fetch", "--quiet", "--no-tags", f"--depth={depth}", f"https://github.com/{repo}.git", head, cwd=d)
    if p.returncode: shutil.rmtree(d, ignore_errors=True); return print(repo, "FAILED", p.stderr.decode("utf8", "replace")[-300:], flush=True)
    mb = size(d) / 1e6; t1 = time.time()
    shallow = set(open(os.path.join(d, "shallow")).read().split()) if os.path.exists(os.path.join(d, "shallow")) else set()
    order = git("log", "--first-parent", "--reverse", "--format=%H%x1f%B%x03", head, cwd=d).stdout.decode("utf8", "replace").split("\x03"); steps = []
    for rec in order:
        h, _, body = rec.strip("\n").partition("\x1f")
        if len(h) != 40 or h in shallow: continue
        s = body.split("\n", 1)[0]; steps.append((h, bool(PR.search(s) or PR.search(body[:400]) or PRBODY.search(body))))
    k = 0; first = 0      # start a little before the last `keep` pull requests
    for i in range(len(steps) - 1, -1, -1):
        k += steps[i][1]
        if k >= keep + 5: first = i; break
    files = {}; count = [0]; tasks = []; names = {}
    def new(): count[0] += 1; return count[0]
    p = subprocess.Popen(["git", "-c", "core.quotepath=off", "log", "--first-parent", "-m", "--reverse", "--no-renames", "--no-ext-diff", "--no-textconv", "-p", "-U0", "--diff-algorithm=histogram", "--format=%x02%H", f"{steps[first][0]}^..{head}" if first else head], cwd=d, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    cur = None; F = None; bylast = {}; shift = 0; path = b""; pr = dict(steps); touched = None; result = []; old_left = new_left = 0
    for line in p.stdout:
        if old_left or new_left:       # the body of a block is skipped by counting
            if line[:1] == b"-" and old_left: old_left -= 1; continue
            if line[:1] == b"+" and new_left: new_left -= 1; continue
            if line[:1] == b"\\": continue
        if line[:1] == b"\x02":
            cur = line[1:41].decode(); touched = set(); result.append((cur, touched)); F = None; continue
        if line.startswith(b"diff --git "): F = None; path = line[11:].rstrip(b"\n"); shift = 0; m = path[:len(path) // 2]; key = m; F = files.setdefault(key, File()); names.setdefault(key, len(names)); continue
        if line.startswith(b"Binary files ") and touched is not None: touched.add(-1 - names[key]); continue
        m = HUNK.match(line) if line[:2] == b"@@" else None
        if m and F is not None:
            a = int(m[1]); n = int(m[2]) if m[2] is not None else 1; b = int(m[3]); k = int(m[4]) if m[4] is not None else 1; old_left, new_left = n, k
            at = (a - 1 if n else a) + shift          # index of the first removed line, or of the place of the insertion, in the file as it is now
            F.grow(at + n + 1, new) if a or n else None
            if at > 0: touched.add(F.ids[at - 1])
            gone = F.ids[at:at + n]; touched.update(gone)
            if at + n < len(F.ids): touched.add(F.ids[at + n])
            put = gone[:k] + [new() for _ in range(max(0, k - n))]; touched.update(put); F.ids[at:at + n] = put; shift += k - n
    p.wait(); T = [(h, t) for h, t in result if pr.get(h) and t][-keep:]
    # numbers that only one task has can't collide: they are counted, not stored
    seen = {}; 
    for _, t in T:
        for x in t: seen[x] = seen.get(x, 0) + 1
    ren = {}; rows = [[ren.setdefault(x, len(ren)) for x in sorted(t) if seen[x] > 1] for _, t in T]
    with gzip.open(out, "wt") as g: json.dump(dict(repo=repo, head=head, megabytes=round(mb, 1), tasks=[h[:12] for h, _ in T], places=[len(t) for _, t in T], sets=rows), g, separators=(",", ":"))
    shutil.rmtree(d, ignore_errors=True); print(f"{repo}: {len(T)} tasks, {mb:.0f} MB, {t1 - t0:.0f} + {time.time() - t1:.0f} s, {len(ren)} shared lines", flush=True)

if __name__ == "__main__":
    for r in sys.argv[3:]:
        try: read(r, sys.argv[1], int(sys.argv[2]))
        except Exception as e: print(r, "ERROR", type(e).__name__, str(e)[:300], flush=True)
