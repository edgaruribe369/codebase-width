# Second small exam: real agents' pull requests

Written 2026-12-22 22:38:25 PST, before the history of any of the 298 repositories was read.
Fingerprints of the programs: `marks.sha256`.

## Question
The replay in the main exam runs no agents. Do the numbers of a project's history say anything about real agents?

## Data
AgenticFlict (Ogenrwot and Businge, arXiv:2604.03551, Zenodo 10.5281/zenodo.20118379, CC BY 4.0): pull requests that coding agents wrote and that were not merged (open, or closed without a merge).
The authors tried for each of them whether git could still merge it into the state of the main branch at that moment. All 364 repositories (no forks) with at least 20 such pull requests.
One fifth, chosen by a hash of the name (`practice.txt`, 66), was for writing the programs. The other 298 (`exam.txt`) are the exam. When these marks were written, nothing about them had been read except the number of their pull requests.

## How it is counted
For every pull request: K = steps of the main line that it does not contain, up to the base commit of the trial merge ("it was overtaken by K merges"). "Common file" = at least one of these K steps changed a file that the
pull request changes too. Conflict = what the authors of the data set found. Left out: pull requests whose base is not on the main line since November 2024, that are gone, or that change no file; repositories with fewer
than 100 steps in the window (300 steps before the first pull request to 100 after the last).
**Forecast from the history alone:** the share of the project's own steps (same window) that meet a common file within the next K steps. The pull requests do not enter it.
**One number:** 1 - (1-c)^K with the collision number c of random pairs of steps.

## Marks (practice values in brackets: 39 repositories, 1,157 pull requests)
A1. A conflict needs a common file, and a common file is mostly a conflict: at most 2% conflicts without a common file, at least 60% with one. [0.2% of 492; 81.5% of 665]
A2. For K = 2-3, 4-7, 8-15, 16-31, 32-63, 64-127 and at least 128 the forecast differs from the counted share of pull requests with a common file by at most 12 points (every bin with at least 100 pull requests). [10, 3, 2, 4, 3, 4, 4 points]
    For K = 1 I expect the forecast to be too low: work that goes on at the same time belongs together. [34% against 54%]
A3. The forecast sorts the pull requests: AUC for "has a common file" at least 0.80 and higher than that of K alone. [0.884 against 0.862]
A4. One number is not enough: for K = 1 to 3 it promises less than 60% of the counted share, and for K of at least 32 it is above it. [24% of 58% ; 99% against 92%]

For information, without a mark: how often the busiest file of the history is among the files in conflict; which file is in conflict most often.
