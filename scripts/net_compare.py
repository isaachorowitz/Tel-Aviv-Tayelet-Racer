"""How far apart the games of one race saw the same karts. Give it the log of each game: python3 scripts/net_compare.py a.txt b.txt"""
import bisect, re, sys

games = []
for path in sys.argv[1:]:
    rows = []
    for line in open(path, errors="ignore"):
        m = re.search(r"RACE_SYNC (\S+) (.*)", line)
        if m: rows.append((float(m[1]), [tuple(map(float, k.split(","))) for k in m[2].split()]))
    games.append(rows)
gaps, worst, both, nobody = [], (0,), 0, 0
for a, mine in enumerate(games):
    for b, theirs in enumerate(games):
        times = [t for t, _ in theirs]
        for t, karts in mine if a != b else []:
            i = bisect.bisect(times, t)
            if not 0 < i < len(times) or times[i] - times[i - 1] > .6: continue
            f = (t - times[i - 1]) / (times[i] - times[i - 1])
            for k, (own, along, side, ghost) in enumerate(karts):
                p, q = theirs[i - 1][1][k], theirs[i][1][k]
                if own and p[0] and q[0]: both += 1
                if not own or p[0] or q[0] or ghost or p[3] or q[3] or abs(q[1] - p[1]) > 20: continue
                d = ((p[1] + (q[1] - p[1]) * f - along) ** 2 + (p[2] + (q[2] - p[2]) * f - side) ** 2) ** .5
                gaps.append(d); worst = max(worst, (d, f"kart {k} at {t:.1f} s, game {a} against {b}"))
gaps.sort()
print(f"{len(gaps)} looks, median {gaps[len(gaps)//2]:.2f} m, 95% {gaps[int(len(gaps)*.95)]:.2f} m, 99% {gaps[int(len(gaps)*.99)]:.2f} m, worst {worst}, driven by two games {both}" if gaps else "nothing to compare")
