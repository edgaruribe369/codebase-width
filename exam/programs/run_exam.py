"""Runs the sealed programs fetch.py and fetch_lines.py over projects.txt, at most two copies at a time, and watches the disk.
A copy that makes the scratch folder larger than 1.9 GB is stopped and tried again alone at the end. Nothing starts while less than 8.3 GB are free.
Usage: run_exam.py SCRATCH_FOLDER"""
import json, gzip, os, shutil, signal, subprocess, sys, threading, time
HERE = os.path.dirname(os.path.abspath(__file__)); SCRATCH = sys.argv[1]; os.makedirs(SCRATCH, exist_ok=True); LOG = open(os.path.join(HERE, "exam.log"), "a", buffering=1); lock = threading.Lock(); jobs = {}
def log(*a):
    with lock: print(time.strftime("%H:%M:%S"), *a, file=LOG, flush=True)
def size(d):
    s = 0
    for r, _, fs in os.walk(d):
        for f in fs:
            try: s += os.path.getsize(os.path.join(r, f))
            except OSError: pass
    return s
free = lambda: shutil.disk_usage(HERE).free / 1e9
lines = [l.strip() for l in open(os.path.join(HERE, "projects.txt"))]; cut = next(i for i, l in enumerate(lines) if l.startswith("# reserve")); P = [l.split() for l in lines[:cut] if l and not l.startswith("#")]
BIG = ["home-assistant/core", "vercel/next.js", "kubernetes/kubernetes", "pytorch/pytorch", "microsoft/vscode"]; LATE = ["elastic/elasticsearch", "grafana/grafana", "microsoft/TypeScript", "nodejs/node", "facebook/react", "dotnet/aspnetcore", "zed-industries/zed", "huggingface/transformers"]
names = [p[0] for p in P]; withl = [p[0] for p in P if len(p) > 1]; order = [n for n in withl] + [n for n in names if n not in withl and n not in BIG + LATE] + LATE + BIG
assert sorted(order) == sorted(names)
table = lambda kind, n: os.path.join(HERE, kind, n.replace("/", "--") + ".json.gz")
def run(kind, name, depth, limit):
    while free() < 8.3: log("waiting: only %.1f GB free" % free()); time.sleep(60)
    prog = "fetch.py" if kind == "files" else "fetch_lines.py"; p = subprocess.Popen([sys.executable, os.path.join(HERE, prog), SCRATCH, str(depth), name], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True); jobs[(kind, name)] = p; big = 0; stopped = False; out = []
    t = threading.Thread(target=lambda: out.append(p.stdout.read()), daemon=True); t.start()
    d = os.path.join(SCRATCH, name.replace("/", "--") + (".git" if kind == "files" else ".lines.git"))
    while p.poll() is None:
        s = size(d) / 1e9; big = max(big, s)
        if size(SCRATCH) / 1e9 > limit and s > .5 * size(SCRATCH) / 1e9: stopped = True; os.killpg(p.pid, signal.SIGTERM); p.wait(); break
        time.sleep(1)
    t.join(5); jobs.pop((kind, name), None)
    if stopped: shutil.rmtree(d, ignore_errors=True); log(kind, name, "STOPPED at %.2f GB" % big); return False
    log(kind, "".join(out).strip().replace("\n", " | ")[-400:], "| largest %.2f GB, free %.1f GB" % (big, free())); return os.path.exists(table("tables" if kind == "files" else "line_tables", name))
again = []
def files():
    for n in order:
        if not os.path.exists(table("tables", n)) and not run("files", n, 4200, 1.9): again.append(("files", n))
    log("files done")
def linework():
    for n in withl:
        while not os.path.exists(table("tables", n)):
            if ("files", n) in again: break
            time.sleep(2)
        if os.path.exists(table("tables", n)) and not os.path.exists(table("line_tables", n)) and not run("lines", n, 2300, 1.9): again.append(("lines", n))
    log("lines done")
if __name__ == "__main__":
    log("start,", len(order), "projects,", len(withl), "with lines, free %.1f GB" % free()); a = threading.Thread(target=files); b = threading.Thread(target=linework); a.start(); b.start(); a.join(); b.join()
    for kind, n in list(again): log("again", kind, n, run(kind, n, 4200 if kind == "files" else 2300, 1.95))
    log("ALL DONE")
