"""Run with:  python -m unittest discover tests      (needs git, takes a few seconds)"""
import io
import json
import math
import os
import random
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import codebase_width as cw


def make_repository(folder, steps):
    """steps: (message, files) or (message, files, 'merge'). A merge step gets its files through a second parent, as a merged pull request does."""
    out, mark, clock, last = [], 0, 1_700_000_000, None

    def commit(ref, message, files, parents, number):
        nonlocal mark, clock
        mark, clock = mark + 1, clock + 3600
        body = message.encode()
        out.append(f"commit {ref}\nmark :{mark}\ncommitter Test <test@example.com> {clock} +0000\ndata {len(body)}\n".encode() + body + b"\n")
        for word, parent in zip(("from", "merge"), parents):
            out.append(f"{word} :{parent}\n".encode())
        for f in files:
            text = f"{f} {number}\n".encode()
            out.append(f"M 100644 inline {f}\ndata {len(text)}\n".encode() + text + b"\n")
        return mark

    for i, step in enumerate(steps):
        if len(step) == 3 and last:
            side = commit("refs/heads/side", "work on it", step[1], [last], i)
            last = commit("refs/heads/main", step[0], step[1], [last, side], i)
        else:
            last = commit("refs/heads/main", step[0], step[1], [last] if last else [], i)
    subprocess.run(["git", "init", "--quiet", "--bare", folder], check=True)
    subprocess.run(["git", "-C", folder, "symbolic-ref", "HEAD", "refs/heads/main"], check=True)
    subprocess.run(["git", "-C", folder, "fast-import", "--quiet"], input=b"".join(out), check=True)


# twelve tasks, each with a file of its own; every third one also touches shared.lock
TWELVE = [(f"Change {i} (#{i + 1})", [f"src/part{i}.py"] + (["shared.lock"] if i % 3 == 0 else [])) for i in range(12)]


class Reading(unittest.TestCase):
    def setUp(self):
        self.box = tempfile.TemporaryDirectory()
        self.repo = os.path.join(self.box.name, "repo.git")

    def tearDown(self):
        self.box.cleanup()

    def test_numbers_by_hand(self):
        make_repository(self.repo, TWELVE)
        tasks, times, kind = cw.read_tasks(self.repo)
        self.assertEqual((len(tasks), kind), (12, "merged pull requests"))
        code = cw.Codebase(tasks)
        self.assertAlmostEqual(code.q, 4 / 12)
        self.assertAlmostEqual(code.c, 4 * 3 / (12 * 11))
        self.assertEqual(code.files[0], ("shared.lock", 4))
        self.assertAlmostEqual(code.c_at(2), 0)  # neighbors and next neighbors never collide
        self.assertAlmostEqual(code.c_at(3), (0 + 0 + 3 / 9) / 3)  # at distance 3 three of nine pairs do

    def test_ignored_files_leave_the_tasks(self):
        make_repository(self.repo, TWELVE)
        code = cw.Codebase(cw.read_tasks(self.repo, ignore=["*.lock"])[0])
        self.assertEqual((code.c, len(code.tasks)), (0, 12))

    def test_merge_commits_count_as_one_task(self):
        make_repository(self.repo, TWELVE[:3] + [("Merge pull request #9 from someone/branch\n\nTitle", ["a.txt", "b.txt"], "merge")])
        tasks = cw.read_tasks(self.repo)[0]
        self.assertEqual((len(tasks), tasks[-1]), (4, frozenset(["a.txt", "b.txt"])))

    def test_messages_that_contain_the_separators(self):
        make_repository(self.repo, TWELVE[:3] + [("Log (#4)\n\n\x02 set.\x03 and \x1f too", ["a.txt"]), ("Last (#5)", ["a.txt", "b.txt"])])
        tasks = cw.read_tasks(self.repo)[0]
        self.assertEqual(tasks[-2:], [frozenset(["a.txt"]), frozenset(["a.txt", "b.txt"])])
        self.assertEqual(len(tasks), 5)

    def test_steps_without_a_pull_request(self):
        make_repository(self.repo, TWELVE + [("Fix a typo", ["README.md"])] * 3)
        self.assertEqual(len(cw.read_tasks(self.repo)[0]), 12)
        self.assertEqual(len(cw.read_tasks(self.repo, kind="commits")[0]), 15)
        self.assertEqual(len(cw.read_tasks(self.repo, last=5)[0]), 5)

    def test_shallow_copy_skips_its_oldest_commit(self):
        make_repository(self.repo, TWELVE)
        copy = os.path.join(self.box.name, "copy.git")
        subprocess.run(["git", "clone", "--quiet", "--bare", "--depth=5", "file://" + self.repo, copy], check=True)
        self.assertEqual(len(cw.read_tasks(copy)[0]), 4)

    def test_command_line(self):
        make_repository(self.repo, TWELVE)
        out = io.StringIO()
        with redirect_stdout(out):
            cw.main([self.repo, "--json", "--agents", "1,4"])
        r = json.loads(out.getvalue())
        self.assertEqual([x["agents"] for x in r["rows"]], [1, 4])
        self.assertAlmostEqual(r["ceiling"], 3)
        self.assertAlmostEqual(r["rows"][0]["replayed"], 1)
        self.assertEqual(r["files"][0]["file"], "shared.lock")
        out = io.StringIO()
        with redirect_stdout(out):
            cw.main([self.repo])
        self.assertIn("CEILING", out.getvalue())


class Names(unittest.TestCase):
    def test_pull_requests_of_several_platforms(self):
        for m in ("Fix (#12)", "Merge pull request #12 from a/b", "Merged in topic (pull request #12)", "Auto merge of #12 - a:b", "Merge a/b#12: title", "Title\n\nSee merge request group/project!12", "x\n\nPR-URL: https://example.com/a/b/pull/12"):
            self.assertTrue(cw.PULL.search(m), m)
        for m in ("Fix the 12th bug", "Merge branch 'main' into topic", "Version 1.2"):
            self.assertFalse(cw.PULL.search(m), m)


class Kinds(unittest.TestCase):
    def test_kind_of_a_file_from_its_name(self):
        for name, kind in (
            ("Cargo.lock", "a lock file"), ("web/pnpm-lock.yaml", "a lock file"), ("go.sum", "a lock file"), ("libs/uv.lock", "a lock file"),
            ("CHANGELOG.md", "a change log or a version number"), ("doc/source/whatsnew/v3.rst", "a change log or a version number"), ("pkg/version.go", "a change log or a version number"), ("changelogs/fragments/12.yml", "a change log or a version number"), ("NEWS", "a change log or a version number"), ("src/__version__.py", "a change log or a version number"),
            ("package.json", "a list of dependencies or settings"), (".github/workflows/ci.yml", "a list of dependencies or settings"), ("requirements_all.txt", "a list of dependencies or settings"),
            ("api/openapi.yaml", "made by a program"), ("src/generated/types.ts", "made by a program"),
            ("src/App.tsx", "written by hand"), ("blocks.py", "written by hand"), ("src/clock.rs", "written by hand"), ("news_reader/feed.py", "written by hand"), ("src/history.py", "written by hand"),
        ):
            self.assertEqual(cw.advice(name)[0], kind, name)

    def test_report_names_the_remedy(self):
        tasks = [frozenset({"Cargo.lock", f"src/{i}.rs"}) for i in range(4)] + [frozenset({f"src/{i}.rs"}) for i in range(4, 10)]
        r = cw.report(cw.Codebase(tasks), [0] * 10, "merged pull requests", [1, 2], [2.0], 3)
        self.assertEqual((r["files"][0]["file"], r["files"][0]["kind"]), ("Cargo.lock", "a lock file"))
        self.assertIn("What helps: don't merge it", cw.text(r))


class Formula(unittest.TestCase):
    def test_random_collisions_follow_lambert(self):
        for c, n in ((0.01, 8), (0.05, 64), (0.3, 1000)):
            t = cw.throughput(c, 0, n)
            self.assertAlmostEqual(t * math.exp(c * (1 - 1 / n) * t) / n, 1, places=9)

    def test_ceiling(self):
        for q in (0.05, 0.2, 0.9, 1.0):
            for c in (q * q, min(1.0, q * q + 0.02)):
                for way in ("restart", "locks"):
                    values = [cw.throughput(c, q, n, way) for n in (1, 2, 3, 10, 100, 10**6)]
                    self.assertTrue(all(v <= 1 / q + 1e-9 for v in values))
                    self.assertTrue(all(a <= b + 1e-3 for a, b in zip(values, values[1:])))
        self.assertAlmostEqual(cw.throughput(0.04, 0.2, 10**7), 5, places=3)

    def test_best_number_with_locks(self):
        code = cw.Codebase([frozenset([str(i)]) for i in range(10)])
        code.near, code.q = [0.01] * 64, 0.0
        self.assertLessEqual(abs(cw.best_number(code, 3, "locks") - (3 - 1) / 0.01), 3)


class Replay(unittest.TestCase):
    def test_equal_modules_match_the_exact_formula(self):
        rng = random.Random(1)
        hit = cw.collisions([frozenset([rng.randrange(10)]) for _ in range(4000)])
        for n in (2, 4, 16):
            t = sum(cw.replay(hit, n, s)[0] for s in range(3)) / 3
            self.assertLess(abs(t / (n / (1 + (n - 1) / 10)) - 1), 0.05)

    def test_one_agent_never_repeats_and_nobody_beats_the_ceiling(self):
        rng = random.Random(2)
        tasks = [frozenset(["lock"] if rng.random() < 0.25 else [i]) for i in range(2000)]
        code = cw.Codebase(tasks)
        self.assertEqual(cw.replay(code.hit, 1), (1.0, 1.0))
        for n in (4, 32):
            self.assertLess(cw.replay(code.hit, n)[0], 1 / code.q * 1.01)

    def test_planner_with_a_short_list(self):
        self.assertEqual(cw.planned(cw.Codebase([frozenset([i]) for i in range(120)]), 6), 6)  # no collisions: nobody waits
        self.assertEqual(cw.planned(cw.Codebase([frozenset(["a"])] * 50), 6), 1)  # one file: one after the other
        rng = random.Random(5)
        code = cw.Codebase([frozenset(["lock"] if rng.random() < 0.25 else []) | {rng.randrange(400)} for _ in range(600)])
        for n in (2, 4, 8, 32):
            t = cw.planned(code, n)
            self.assertLessEqual(t, min(n, 1 / code.q) + 1e-9)  # never above the ceiling
            self.assertGreater(t, cw.replay(code.hit, n)[0])  # and better than starting again

    def test_rounds_that_are_enough(self):
        self.assertEqual(cw.rounds_enough([0] * 5), 1)  # no collisions: one round
        self.assertEqual(cw.rounds_enough(cw.collisions([{"a"}] * 7)), 7)  # one file: one after the other
        ring = [frozenset([i, (i + 1) % 9]) for i in range(9)]  # nine tasks in a circle, each collides with two
        self.assertEqual(cw.rounds_enough(cw.collisions(ring)), 3)
        rng = random.Random(3)
        code = cw.Codebase([frozenset(["lock"] if rng.random() < 0.2 else []) | {rng.randrange(300)} for _ in range(600)])
        self.assertGreaterEqual(cw.rounds_enough(code.hit), code.files[0][1])  # never fewer than the tasks on the busiest file

    def test_tasks_without_a_common_file(self):
        t, attempts = cw.replay([0] * 1000, 10)
        self.assertEqual(attempts, 1)
        self.assertLess(abs(t - 10), 0.2)


if __name__ == "__main__":
    unittest.main()
