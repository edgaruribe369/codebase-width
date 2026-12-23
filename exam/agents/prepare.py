"""Takes the pull requests of coding agents out of the public data set AgenticFlict (Ogenrwot and Businge, arXiv:2604.03551, Zenodo 10.5281/zenodo.20118379, CC BY 4.0).
Writes pulls.json.gz: for every repository the processed pull requests [number, agent, conflict 0/1, state, base commit of the trial merge, created, moment of the trial merge, changed files, base branch, last commit of the pull request], and conflicts.json.gz: the files in conflict.
Usage (python -I): prepare.py ARCHIVE.tar.gz OUT_FOLDER"""
import collections, csv, gzip, io, json, os, sys, tarfile
csv.field_size_limit(1 << 24); T = tarfile.open(sys.argv[1]); out = sys.argv[2]; pulls = collections.defaultdict(list); files = collections.defaultdict(dict); forks = {}
codes = collections.Counter(); seen = set()
for m in T:
    name = os.path.basename(m.name)
    if not m.isfile() or name not in ("agenticflict_pr_raw.csv", "agenticflict_conflict_files_clean.csv", "agentflict_repo_clean.csv"): continue
    R = csv.DictReader(io.TextIOWrapper(T.extractfile(m), "utf8", errors="replace")); n = 0
    for r in R:
        n += 1
        if "_pr_" in name:
            code = r["status_code"] or "broken row"; codes[code] += 1; key = (r["repo_full_name"], r["pr_number"])
            if code.startswith("OK") and key not in seen: seen.add(key); pulls[r["repo_full_name"]].append([int(float(r["pr_number"])), r["agent"], int(r["conflict_label"].strip().lower() in ("true", "1", "1.0")), r["gh_state"], r["base_sim_oid"] or r["base_oid"], r["created_at"], r["simulation_anchor_time"], int(float(r["pr_changed_files"] or 0)), r["base_ref_name"], r["head_sim_oid"] or r["head_oid"]])
        elif "_conflict_files_" in name: repo, _, k = r["pr_key"].rpartition("#"); files[repo].setdefault(k, []).append(r["file_path"])
        else: forks[r["repo_full_name"]] = [r["default_branch"], int(r["is_fork"].strip().lower() in ("true", "1", "1.0"))]
    print(m.name, n)
print(dict(codes))
for name, d in (("pulls", pulls), ("conflicts", files), ("forks", forks)): json.dump(d, gzip.open(os.path.join(out, name + ".json.gz"), "wt"), separators=(",", ":"))
N = sorted((len(v) for v in pulls.values()), reverse=True); print(len(pulls), "repositories,", sum(N), "pull requests; repositories with at least 20/30/40/50/100:", [sum(n >= k for n in N) for k in (20, 30, 40, 50, 100)], "largest", N[:10])
