# codebase-width

> **Status, December 23, 2026: working draft, not peer reviewed.** The count is finished: 56 projects, twenty marks written down beforehand, seventeen met and three missed. All of them are in the paper. Still open: an independent strict reading, a test with agents that we start ourselves, and one bound that we can't prove.

**How many coding agents fit into one codebase?** Run one command inside a repository. It reads the history and tells you.

When ten agents work on one project, each in its own copy, two of them sometimes change the same file. The one that finishes second has worked on an old state and has to start again. So all tasks that touch one file have to follow each other. **If every fifth task touches the same file, no more than five tasks can be finished in the time of one.** That holds for ten agents and for a thousand, for every tool and every plan. Do you know which file that is in your project? Often it's a lock file, a list of dependencies or a change log. In 22 of the 56 projects that we counted it's source or test code, for example one big file that every new feature passes through.

## What you get

The ceiling of a few well-known projects, counted from their last 1,000 merged pull requests in December 2026:

| project | busiest file | tasks that touch it | ceiling | ceiling without this file |
|---|---|---|---|---|
| rails/rails | `activerecord/CHANGELOG.md` | 16.9% | **5.9** | 23.3 |
| home-assistant/core | `requirements_all.txt` | 12.8% | **7.8** | 71.4 |
| microsoft/TypeScript | `tsc/internal/checker/checker.go` | 12.1% | **8.3** | 9.3 |
| grafana/grafana | `pnpm-lock.yaml` | 11.9% | **8.4** | 13.5 |
| langchain-ai/langchain | `.../_profiles.py` | 11.8% | **8.5** | 13.2 |
| pytorch/pytorch | `.../test_linter_allowlist.json` | 5.5% | **18.2** | 35.7 |
| facebook/react | `packages/shared/ReactFeatureFlags.js` | 5.4% | **18.5** | 18.5 |
| apache/kafka | `.../GroupMetadataManager.java` | 5.0% | **20.0** | 21.7 |
| huggingface/transformers | `docs/source/en/_toctree.yml` | 4.5% | **22.2** | 22.2 |
| microsoft/vscode | `.../copilotAgent.ts` | 3.9% | **25.6** | 25.6 |
| vercel/next.js | `.../config-shared.ts` | 3.9% | **25.6** | 27.0 |
| nodejs/node | `deps/ncrypto/ncrypto.cc` | 3.3% | **30.3** | 35.7 |

"Ceiling 5" means: on average at most 5 tasks can be finished in the time of one. The last column is the ceiling if no task had to touch the busiest file, because a program writes it at the merge or because it was split.

## Use it

```
python codebase_width.py path/of/the/repository
```

It needs Python 3.8 or newer and git, nothing else. It only asks git which files each change touched. It reads no contents, changes nothing and sends nothing.

This is what it says about uv, a package manager for Python (December 2026):

```
1000 tasks (merged pull requests), 2026-10-09 to 2026-12-23

  c  two random tasks touch a common file              8.4 %
     two tasks at most 8 steps apart                  17.4 %
  q  tasks that touch the busiest file                21.7 %   Cargo.lock
  CEILING 1/q: no more tasks than this can be finished in the time of one: 4.6
     A plan can reach (proven for these tasks, with enough agents):         4.6

  Merged tasks in the time of one, if the agents

           start again after a collision    wait for locks    follow a plan *    Starting again takes so many
  agents      replayed       formula            formula          replayed      attempts per merged task
       1           1.0           1.0                1.0               1.0                1.0
       2           1.6           1.6                1.8               2.0                1.3
       4           2.4           2.5                3.0               3.9                1.7
       8           3.3           3.6                4.3               4.6                2.4
      16           4.0           4.3                4.6               4.6                3.9
      32           4.5           4.5                4.6               4.6                6.7
      64           4.5           4.6                4.6               4.6               12.1
  * Four open tasks for each agent are known. In every round first one that touches the busiest file, then the others in their order,
    skipping what collides.

  Best number of agents, if a merged task is worth so many attempts of one agent:
  worth    start again    with locks
      2              3             4
      5              8             7
     10             11             9

  The busiest files. What if no task had to touch this file and those above it?
  tasks     ceiling   16 agents merge   file
  21.7 %      15.4               8.3   Cargo.lock
   6.5 %      16.9               8.5   crates/uv/tests/pip_install/pip_install.rs
   5.9 %      19.2               8.7   crates/uv/tests/lock/lock.rs
   5.2 %      20.4               8.9   .github/workflows/ci.yml
   4.9 %      23.8               8.9   Cargo.toml
```

So 4 agents that start again after a collision bring 2.4 tasks in the time of one, and 16 bring 4.0. 64 agents bring hardly more, because each task is then done 12 times on average. With a plan 4 agents bring 3.9. And beyond 4.6 only one thing helps: taking `Cargo.lock` out of the agents' hands. Then the ceiling is 15.4.

Useful options:

```
--ignore '*.lock'     what if tasks no longer touched these files? (may be repeated)
--last 500            only the newest 500 tasks
--tasks commits       every commit on the main line is a task (for projects without pull requests)
--agents 3,5,10       your own numbers of agents
--worth 4             a merged task is worth 4 attempts: which number of agents pays best?
--json                everything for a program
```

You don't need the contents of a big project to look at it:

```
git clone --bare --filter=blob:none --single-branch https://github.com/astral-sh/uv
python codebase_width.py uv.git
```

## What to do with the answer

1. **Far fewer agents than the ceiling:** let them work. Collisions are rare enough.
2. **Near the ceiling:** plan. Keep about four open tasks for each agent and guess which files they will touch. Give out one task on the busiest file at a time, and otherwise only tasks that don't collide with one in work. In our count, as many agents as the ceiling reached 91% of it this way, and 56% when they just started again after every collision.
3. **Above the ceiling:** more agents mostly repeat work. Take the busiest file out of the tasks:
   - *a lock file, a version number, generated code:* don't merge it, let a program write it anew after the merge;
   - *a change log:* one small file per change, collected at the release;
   - *a list of dependencies:* bundle the updates, one list per part of the project;
   - *a big source file, a list of tests, a data file:* split it along the things that tasks change. If each half serves half of the tasks, the ceiling doubles.

And don't hand out neighboring tasks at the same moment. Tasks that follow each other in the history collide 1.5 times as often as random ones.

## How it works

The program counts two numbers. **q** is the share of the tasks that touch the busiest file, and 1/q is the ceiling. **c** is the chance that two tasks touch a common file. With N agents that start again after a collision, T tasks are finished in the time of one:

N = T · e^((c − q²) T′) · (1 + q² T′ / (1 − q T′)),  T′ = (1 − 1/N) T.

The first factor counts random collisions, the second the line in front of the busiest file. Nothing is fitted. The columns "replayed" don't use the formula: they play the real tasks in their real order with N agents. And "a plan can reach" is a guarantee for the tasks that were counted. The proofs are in the [paper](paper/width.pdf).

## How good is it?

We fixed our expectations in writing and then counted 56 public projects. In the median project 8 agents that start again after a collision do the work of 5.2, and 64 the work of 11.5. The formula has a median error of 6% against the replay, for 2 to 64 agents. In 56 of 56 projects a plan can be proven to reach the ceiling exactly. If the numbers of the older half of the history forecast the newer half, the median error is 8%, because projects change.

**Real agents.** We also took 7,849 pull requests that real coding agents wrote in 173 other projects (public data, trial merges by [Ogenrwot and Businge](https://arxiv.org/abs/2604.03551)). If none of the merges that had overtaken them touched one of their files, 0.1% were in conflict. If one did, 81% were. How often one did, the history of the projects forecast too low, by up to 27 points. The gap was largest where many pull requests were opened within the same hour: whoever starts several agents at once often gives them the same thing to work on. So take the numbers of this program as the friendly case.

## What it can't tell

- **It replays history. It runs no agents.** Agents that work on the same thing at the same moment collide more often than the history says.
- **A common file isn't always a conflict.** Git can merge many changes to one file without help. If only touching lines counted, the median ceiling would be 40 instead of 14.0. On the other hand, two changes can break each other without a common file.
- **"The time of one task" includes everything** in which others can overtake it: tests, reviews, waiting. Faster tests make the whole project faster, but they don't move the ceiling.
- Fewer than 200 tasks give a rough guide only.

## How it was tested

The [paper](paper/width.pdf) has the details, also what failed. The folder `exam/` holds the marks as they were written before the count, the list of projects, the programs and the results. For the pull requests of real agents there is one line for each, with numbers in place of the names of the repositories, because many belong to single persons.

## Tests

```
python -m unittest discover tests
```

## License

Apache-2.0 for the programs, CC BY 4.0 for the texts and the paper (see NOTICE).
