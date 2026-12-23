# The count

**Order of events.** Programs, formula and marks were made with eight practice projects. Then the marks ([MARKS.md](MARKS.md)), the list of projects (`projects.txt`) and the fingerprints of the programs (`marks.sha256`) were fixed. Only then the exam projects were read. The second test, with pull requests of real agents, has its own marks ([agents/MARKS.md](agents/MARKS.md)).

| | |
|---|---|
| `programs/fetch.py`, `fetch_lines.py` | read the history of a project: which files (or lines) did each step change? |
| `programs/engine.c`, `engine.py` | the replay with N agents, and the planner |
| `programs/measure.py`, `grade.py` | count one project, compare with the marks |
| `programs/check_exact.py`, `theory_check.py` | the theorems, checked on small cases that can be solved exactly, and on made-up worlds |
| `programs/backlog.*`, `more.py`, `degeneracy.py` | counts that we thought of later. In the paper they carry a dagger |
| `results/` | all numbers behind the tables. Names of files only for the three busiest ones |
| `agents/pull_requests.csv` | the 7,849 pull requests, one line each, with numbers in place of the names of the repositories |

The programs are copies for reading and expect the folders of our lab. For your own project use `codebase_width.py`. In `fetch.py` we took out a count of commits that are signed by coding agents. It was only printed for information, and no result uses it. So its fingerprint differs from the one in `marks.sha256`.
