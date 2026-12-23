# Marks for the exam (width)

Written 2026-12-22 21:50:02 PST, before any history of the exam projects was read. Fingerprints of the programs: `marks.sha256`.

## What I had already seen

* The theorems, exact small cases (`check_exact.py`, 110 cases) and made-up worlds (`theory_check.py`).
* **Practice projects** (8): astral-sh/uv, fastapi/fastapi, vitejs/vite, openai/codex, All-Hands-AI/OpenHands, block/goose, gastownhall/beads, and django/django,
  which is no use because its history doesn't name pull requests. All programs, the formula with two numbers and every mark below were made with them.
  Their results: `results/practice.json`, `results/practice_lines.json`. They don't count in the exam and are reported apart.
* What failed in practice: the law with the collision number alone. For real projects it promises 3.4 times too much at 64 agents. The second number q (share of the
  tasks that touch the busiest file) was added because of that.
* Numbers in the texts of other papers (2607.04697, 2604.03551, 2606.19616, 2611.00314). No raw data of them.

## Data

`projects.txt`: 56 public projects, chosen by hand for variety of language, size and share of agents, none of them read before. For every one that can't be read or has fewer than
600 usable tasks, the next of the 8 reserve projects steps in. All that are left out are named. For 22 of them, marked "lines", lines are read as well (their contents have to be loaded, so only
projects of moderate size). Copies are deleted when the table is written.

## How it is counted

* **Task:** one step of the main line (first-parent history of the default branch) whose message names a pull request and that changes at least one file. Order: the order of the main line. No renames are followed.
* **Used:** the last 2,000 tasks (or all, if fewer; at least 600). The older half is what a forecaster may see; the newer half is replayed.
* **Two tasks collide** if they change a common file. With lines: if the blocks of lines they change overlap or touch (git reports a conflict then); every line keeps a number for its life. Binary files count as one line.
* **c** = share of all pairs that collide. c at distance N = the same for pairs at most N steps apart. **q** = share of the tasks that touch the busiest file
  (for lines: the largest group found in which every two tasks collide).
* **Replay (`engine.c`):** N agents always have a task in hand; an attempt takes one unit of time; tasks are handed out in their order. *Restart:* whoever has been overtaken by a colliding merge finds out at the end and starts again.
  *Told:* finds out at once and starts again. *Locks:* a task waits while a colliding one is being worked on. Average of 10 random starts. N = 1, 2, 4, 8, 16, 32, 64.
* **Planner:** rounds of at most N tasks without collisions, chosen by a program that knows the places of all 1,000 tasks in advance (most collisions first).
* **Formula:** N = T exp((c_N - q^2) T') (1 + q^2 T'/(1 - q T')), T' = (1 - 1/N) T, c_N at distance N; nothing is fitted.
* **Rivals for the forecast** (all see the first half only): straight line T = N; pair counting T = N (1 - c(N-1)/2), at least 1; power law through the replays of the first half with N = 1, 2, 4;
  Lambert's W with c alone; replay of the first half itself. For information, without a mark: Gunther's scalability law fitted to N = 1, 2, 4, 8.
* **Error** = size of ln(formula / replay). Medians over all cells (project x N, N = 2 to 64). Everything is graded by `grade.py`.

## Marks

1. **The formula with two numbers holds on the same tasks:** median error at most 10 %. 1b: a project's average error is at most 15 % in at least 80 % of the projects. (Practice: 5 %; 6 of 7.)
2. **The collision number alone isn't enough:** it promises more than 1.5 times too much at N = 64 in at least 80 % of the projects. (7 of 7.)
3. **A planner that knows everything reaches the ceiling:** at least 95 % of min(64, 1/q) in at least 90 % of the projects. (7 of 7.)
4. **Forecast from the first half:** the formula's median error is at most 25 % and smaller than those of the straight line, pair counting, the power law and the collision number alone. (15 % against 105, 49, 51, 63.)
   4b: it is at most 1.3 times the error of replaying the first half. (1.21.)
5. **Planning gives at most twice as much as starting again** in at least 90 % of all cells. (98 %.)
6. **Locks give 5 to 30 % more than starting again** (median over N = 8 and 16). (10 %.)
7. **Neighbors collide more often:** pairs at most 8 steps apart at least 1.2 times as often as random pairs in at least 80 % of the projects. (7 of 7.)
8. **Three files:** if the three busiest files (known from the first half) are taken out, the ceiling 1/q rises at least 1.5 times in at least half of the projects. (5 of 7.)
9. **Which file is the busiest?** In at least half of the projects a lock file, a list of dependencies or settings, a change log or something made by a program, sorted by the patterns in `grade.py`. (6 of 7.)
10. **The median ceiling 1/q lies between 4 and 15** tasks at the same time. (5.3.)
11. **Smaller tasks:** cutting every task into two halves (files in the order of their names) divides c by 1.5 to 3 (median), not by 4. (2.2.)
12. **Lines instead of files:** c is at least 3 times smaller in at least 80 % of the projects. (3 of 3.)
13. **The formula also holds for lines** at N = 2 to 16: median error at most 10 %. For N = 32 and 64 I expect it to fail (practice: 20 to 45 % too high). (2 %.)

Arithmetic that must hold without exception: no way of working gets above the ceiling 1/q, apart from the rounding of a finite list.
