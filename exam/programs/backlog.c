/* A planner with a short list. It sees only the next B open tasks (in their real order) and knows their places, nothing about later ones.
   Rounds of one unit, at most N tasks each. Build: cc -O2 -shared -o backlog.dylib backlog.c
   rule 0: take the open tasks in their order and skip what collides with a task already taken in this round.
   rule 1: first the oldest open task that touches the busiest file (busy[i] = 1), then like rule 0.
   rule 2: the task with the most collisions inside the visible list first. Returns the number of rounds. */
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
int backlog(int M, const uint8_t *conf, const uint8_t *busy, int N, int B, int rule) {
    int *open = malloc(B * sizeof(int)), *deg = malloc(B * sizeof(int)), *pick = malloc(N * sizeof(int)); char *bad = malloc(B); int n = 0, next = 0, rounds = 0;
    while (1) {
        while (n < B && next < M) open[n++] = next++;
        if (!n) break;
        memset(bad, 0, n); int got = 0;
        if (rule == 2) for (int a = 0; a < n; a++) { deg[a] = 0; const uint8_t *r = conf + (size_t)open[a] * M; for (int b = 0; b < n; b++) deg[a] += r[open[b]]; }
        while (got < N) {
            int w = -1;
            if (rule == 1 && got == 0) for (int a = 0; a < n && w < 0; a++) if (busy[open[a]]) w = a;
            if (w < 0) for (int a = 0; a < n; a++) if (!bad[a]) { if (rule != 2) { w = a; break; } if (w < 0 || deg[a] > deg[w]) w = a; }
            if (w < 0) break;
            pick[got++] = w; bad[w] = 1; const uint8_t *r = conf + (size_t)open[w] * M; for (int a = 0; a < n; a++) bad[a] |= r[open[a]];
        }
        for (int k = 0; k < got; k++) open[pick[k]] = -1;
        int m = 0; for (int a = 0; a < n; a++) if (open[a] >= 0) open[m++] = open[a];
        n = m; rounds++;
    }
    free(open); free(deg); free(pick); free(bad); return rounds;
}
