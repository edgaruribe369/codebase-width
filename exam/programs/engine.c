/* Fast engine for the replays and for the made-up worlds. Build: cc -O2 -shared -o engine.dylib engine.c -lm
   All attempts take one unit of time. conf is an M x M table of bytes: 1 if two tasks touch a common place. */
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <stdint.h>
typedef struct { uint64_t s; } rng_t;
static double u01(rng_t *r) { uint64_t z = (r->s += 0x9E3779B97F4A7C15ULL); z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL; z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL; z ^= z >> 31; return (z >> 11) * (1.0 / 9007199254740992.0); }

/* Replay of a list of tasks in the given order. way 0: an agent finds out at the end and starts again (restart).
   way 1: it is told at the merge and starts again at once (told). way 2: it waits with its task while a colliding task is worked on (locks).
   way 3: like 0, but the second and later attempts take only repair units of time.
   first[j] = moment at which agent j takes its first task. out: end of the last merge, units of work started (cut attempts count partly), attempts.
   len[i] = units of time that one attempt at task i takes (NULL: 1 for all). */
int replay(int M, const uint8_t *conf, int N, const double *first, int way, double repair, const double *len, double *out, int *tries) {
    #define DUR(i) (len ? len[i] : 1.0)
    int *task = malloc(N * sizeof(int)), *dirty = calloc(N, sizeof(int)), *redo = calloc(N, sizeof(int)); double *end = malloc(N * sizeof(double)), *beg = malloc(N * sizeof(double)), *ask = malloc(N * sizeof(double));
    int next = 0, done = 0; double t = 0, work = 0, last = 0; long attempts = 0;
    if (tries) memset(tries, 0, M * sizeof(int));
    for (int j = 0; j < N; j++) { task[j] = -1; end[j] = INFINITY; ask[j] = first[j]; }
    while (done < M) {
        int j = -1; double best = INFINITY; int kind = 0;
        for (int k = 0; k < N; k++) { if (end[k] < best) { best = end[k]; j = k; kind = 1; } }
        for (int k = 0; k < N; k++) { if (ask[k] < best) { best = ask[k]; j = k; kind = 0; } }
        if (j < 0) break;
        t = best;
        if (kind == 0) {                      /* agent j is free and takes the next task */
            ask[j] = INFINITY;
            if (next >= M) continue;
            int i = next++; task[j] = i; dirty[j] = 0; redo[j] = 0; beg[j] = t; int blocked = 0;
            if (way == 2) for (int k = 0; k < N; k++) if (k != j && end[k] < INFINITY && conf[(size_t)i * M + task[k]]) blocked = 1;
            if (blocked) continue;            /* waits: task held, no end */
            end[j] = t + DUR(i); attempts++; if (tries) tries[i]++;
            continue;
        }
        int i = task[j];
        if (way != 2 && dirty[j]) { work += end[j] - beg[j]; dirty[j] = 0; redo[j] = 1; beg[j] = t; end[j] = t + (way == 3 ? repair : 1) * DUR(i); attempts++; if (tries) tries[i]++; continue; }
        /* merge */
        work += t - beg[j]; done++; last = t; task[j] = -1; end[j] = INFINITY; ask[j] = t;
        if (way != 2) {
            for (int k = 0; k < N; k++) if (k != j && end[k] < INFINITY && !dirty[k] && conf[(size_t)i * M + task[k]]) {
                if (way == 1) { work += t - beg[k]; beg[k] = t; end[k] = t + DUR(task[k]); attempts++; if (tries) tries[task[k]]++; }
                else dirty[k] = 1;
            }
        } else {                              /* tasks that wait, oldest first */
            while (1) {
                int w = -1;
                for (int k = 0; k < N; k++) if (task[k] >= 0 && end[k] == INFINITY) {
                    int b = 0; for (int h = 0; h < N && !b; h++) if (end[h] < INFINITY && conf[(size_t)task[k] * M + task[h]]) b = 1;
                    if (!b && (w < 0 || task[k] < task[w])) w = k;
                }
                if (w < 0) break;
                beg[w] = t; end[w] = t + DUR(task[w]); attempts++; if (tries) tries[task[w]]++;
            }
        }
    }
    out[0] = last; out[1] = work; out[2] = (double)attempts; out[3] = done;
    free(task); free(dirty); free(redo); free(end); free(beg); free(ask); return done;
}

/* Planner with knowledge of all places: rounds of one unit, at most N tasks each. look = how many open tasks it sees.
   mode 0: first come, first served, skipping what collides. mode 1: tasks with the most open collisions first. Returns the number of rounds. */
int plan(int M, const uint8_t *conf, int N, int look, int mode, int *round_of) {
    char *done = calloc(M, 1), *bad = malloc(M); int *deg = calloc(M, sizeof(int)), left = M, rounds = 0;
    for (int i = 0; i < M; i++) for (int j = 0; j < M; j++) deg[i] += conf[(size_t)i * M + j];
    while (left > 0) {
        memset(bad, 0, M); int seen = 0, lim = 0; 
        for (lim = 0; lim < M && seen < look; lim++) if (!done[lim]) seen++;
        int got = 0; int start = 0; int *picked = malloc(N * sizeof(int));
        while (got < N) {
            int b = -1;
            if (mode == 0) { for (int i = start; i < lim; i++) if (!done[i] && !bad[i]) { b = i; break; } if (b >= 0) start = b + 1; }
            else for (int i = 0; i < lim; i++) if (!done[i] && !bad[i] && (b < 0 || deg[i] > deg[b])) b = i;
            if (b < 0) break;
            picked[got++] = b; bad[b] = 1; const uint8_t *r = conf + (size_t)b * M; for (int i = 0; i < lim; i++) bad[i] |= r[i];
        }
        for (int k = 0; k < got; k++) { int b = picked[k]; done[b] = 1; if (round_of) round_of[b] = rounds; const uint8_t *r = conf + (size_t)b * M; for (int i = 0; i < M; i++) deg[i] -= r[i]; }
        free(picked); left -= got; rounds++;
    }
    free(done); free(bad); free(deg); return rounds;
}

/* Made-up world. Every task touches the busy file with chance q (m = 0) or one of m equal modules (m > 0, q ignored); all other collisions are coins with chance c0.
   way 0 restart, 1 told. Work times: 1, or drawn anew from an exponential law (dist 1). Returns merged tasks per unit of time. */
double world(int N, double q, int m, double c0, int way, int dist, double warm, double total, uint64_t seed, double *work) {
    rng_t r = { seed * 7919 + 17 }; double *end = malloc(N * sizeof(double)), *beg = malloc(N * sizeof(double)); int *dirty = calloc(N, sizeof(int)), *mod = malloc(N * sizeof(int)); double t = 0, w = 0; long merged = 0;
    #define LEN (dist ? -log(1 - u01(&r)) : 1.0)
    #define KIND (m > 0 ? (int)(u01(&r) * m) : (u01(&r) < q ? 0 : -1))
    for (int j = 0; j < N; j++) { beg[j] = u01(&r); end[j] = beg[j] + LEN; mod[j] = KIND; }
    while (1) {
        int j = 0; for (int k = 1; k < N; k++) if (end[k] < end[j]) j = k;
        t = end[j]; if (t > warm + total) break;
        if (t > warm) w += t - beg[j];
        if (dirty[j]) { dirty[j] = 0; beg[j] = t; end[j] = t + LEN; continue; }
        if (t > warm) merged++;
        for (int k = 0; k < N; k++) if (k != j && !dirty[k] && ((mod[j] >= 0 && mod[k] == mod[j]) || (c0 > 0 && u01(&r) < c0))) { if (way == 1) { if (t > warm) w += t - beg[k]; beg[k] = t; end[k] = t + LEN; } else dirty[k] = 1; }
        mod[j] = KIND; beg[j] = t; end[j] = t + LEN;
    }
    free(end); free(beg); free(dirty); free(mod); if (work) *work = w / (merged ? merged : 1); return merged / total;
}

/* Locks with coins: a task waits while a colliding task is worked on. */
double world_locks(int N, double c, double warm, double total, uint64_t seed) {
    rng_t r = { seed * 104729 + 5 }; uint8_t *hit = calloc((size_t)N * N, 1); double *end = malloc(N * sizeof(double)); int *wait = calloc(N, sizeof(int)); long *age = calloc(N, sizeof(long)), id = 0; double t = 0; long merged = 0;
    for (int j = 0; j < N; j++) { end[j] = 1 + u01(&r) * 0.999; age[j] = id++; }
    while (1) {
        int j = -1; for (int k = 0; k < N; k++) if (!wait[k] && (j < 0 || end[k] < end[j])) j = k;
        t = end[j]; if (t > warm + total) break; if (t > warm) merged++;
        for (int k = 0; k < N; k++) { hit[(size_t)j * N + k] = hit[(size_t)k * N + j] = 0; }
        for (int k = 0; k < N; k++) if (k != j) hit[(size_t)j * N + k] = hit[(size_t)k * N + j] = u01(&r) < c;   /* the new task of agent j against all tasks in hand */
        age[j] = id++; wait[j] = 1;
        while (1) { int w = -1;
            for (int k = 0; k < N; k++) if (wait[k] && (w < 0 || age[k] < age[w])) { int b = 0; for (int h = 0; h < N && !b; h++) b = !wait[h] && h != k && hit[(size_t)k * N + h]; if (!b) w = k; }
            if (w < 0) break; wait[w] = 0; end[w] = t + 1; }
    }
    free(hit); free(end); free(wait); free(age); return merged / total;
}

/* A large group of tasks in which every two collide: from every task, its partners in the order of their number of partners inside the group. Returns the size of the largest group found. */
static const int *key_; static int bykey(const void *a, const void *b) { int d = key_[*(const int *)b] - key_[*(const int *)a]; return d ? d : *(const int *)a - *(const int *)b; }
int clique(int M, const uint8_t *conf, int *member) {
    int best = 0, *nb = malloc(M * sizeof(int)), *in = malloc(M * sizeof(int)), *deg = calloc(M, sizeof(int)), *all = calloc(M, sizeof(int)), *ord = malloc(M * sizeof(int));
    for (int i = 0; i < M; i++) { ord[i] = i; for (int j = 0; j < M; j++) all[i] += conf[(size_t)i * M + j]; }
    key_ = all; qsort(ord, M, sizeof(int), bykey);
    for (int z = 0; z < M; z++) {
        int v = ord[z], n = 0; if (all[v] + 1 <= best) break;
        const uint8_t *r = conf + (size_t)v * M; for (int j = 0; j < M; j++) if (r[j]) nb[n++] = j;
        for (int a = 0; a < n; a++) { int d = 0; const uint8_t *s = conf + (size_t)nb[a] * M; for (int b = 0; b < n; b++) d += s[nb[b]]; deg[nb[a]] = d; }
        key_ = deg; qsort(nb, n, sizeof(int), bykey); int k = 0; in[k++] = v;
        for (int a = 0; a < n && k + n - a > best; a++) { const uint8_t *s = conf + (size_t)nb[a] * M; int ok = 1; for (int h = 1; h < k && ok; h++) ok = s[in[h]]; if (ok) in[k++] = nb[a]; }
        if (k > best) { best = k; if (member) { memset(member, 0, M * sizeof(int)); for (int h = 0; h < k; h++) member[in[h]] = 1; } }
    }
    free(nb); free(in); free(deg); free(all); free(ord); return best;
}
