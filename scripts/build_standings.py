#!/usr/bin/env python3
"""Build _data/<year>/standings.csv from pasted IFPA results.

Put one text file per stop in results/<year>/ named s1.txt, s2.txt ...
Each file is the results table pasted from the IFPA page, one player per line:
    Pos  Player  Points  Rank  Rating
Full names live only in results/ (keep that folder out of the repo). The CSV gets short names.

Usage: python3 scripts/build_standings.py 2027
Reads: _data/<year>/series.yml (best_count, top_points), _data/<year>/stops.yml
Writes: _data/<year>/standings.csv and results/<year>/names_map.csv (full to short, for review)
"""
import csv, os, re, sys

year = sys.argv[1] if len(sys.argv) > 1 else sys.exit(__doc__)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def read_yaml_scalars(path):
    out = {}
    for line in open(path):
        m = re.match(r"^([a-z_]+):\s*(.*?)\s*(#.*)?$", line)
        if m and m.group(2):
            out[m.group(1)] = m.group(2).strip("\"'")
    return out

series = read_yaml_scalars(f"{ROOT}/_data/{year}/series.yml")
BEST = int(series.get("best_count", 4))
TOP = int(series.get("top_points", 100))
FLOOR = int(series.get("min_points", 1))
stop_count = sum(1 for l in open(f"{ROOT}/_data/{year}/stops.yml") if re.match(r"^- num:", l))

ROW = re.compile(r"^\s*(?:(\d+)\s+)?(.+?)\s+(\d+(?:\.\d+)?)\s+(\d+)\s+(\S+(?:\s+\S+)?)\s*$")

def parse(path):
    rows, last_pos, problems = [], 0, []
    for n, line in enumerate(open(path, encoding="utf-8", errors="replace"), start=1):
        if not line.strip() or line.lower().startswith("pos"):
            continue
        m = ROW.match(line)
        if not m:
            bare = re.match(r"^\s*(\d+)\s+([^\d\s].*?)\s*$", line)
            if bare:
                pos = int(bare.group(1))
                rows.append((pos, re.sub(r"[?�]+", "", bare.group(2)).strip()))
                last_pos = pos
                continue
            problems.append(f"{path}:{n}: skipped '{line.strip()[:50]}'")
            continue
        pos = int(m.group(1)) if m.group(1) else (last_pos + 1 if rows else 1)
        name = re.sub(r"[?�]+", "", m.group(2)).strip()
        rows.append((pos, name))
        last_pos = pos
    return rows, problems

def parts(full):
    toks = [t for t in full.split() if not t.startswith("(")]
    first = toks[0]
    rest = toks[1:]
    if rest and (re.fullmatch(r"[A-Za-z]\.?", rest[0]) or re.fullmatch(r"[A-Z]{2}", rest[0])) and len(rest) > 1:  # skips a middle initial or a nickname like CJ
        rest = rest[1:]
    return first, (rest[0] if rest else "")

results, problems = {}, []
for s in range(1, stop_count + 1):
    p = f"{ROOT}/results/{year}/s{s}.txt"
    if os.path.exists(p):
        results[s], pr = parse(p)
        problems += pr

overrides = {}
_dn = f"{ROOT}/_data/display_names.yml"
if os.path.exists(_dn):
    for l in open(_dn, encoding="utf-8"):
        if l.strip() and not l.lstrip().startswith("#") and ":" in l:
            k, v = l.split(":", 1)
            overrides[k.strip().lower()] = v.strip()

players = sorted({name for rows in results.values() for _, name in rows})

by_first = {}
for full in players:
    f, l = parts(full)
    by_first.setdefault(f.lower(), []).append((full, l))
short = {}
for f, group in by_first.items():
    need = True  # everyone gets a last initial
    for full, last in group:
        first = parts(full)[0]
        if not need or not last:
            short[full] = first
            continue
        others = [l for fu, l in group if fu != full]
        for k in range(1, 4):
            if all(o[:k].lower() != last[:k].lower() for o in others):
                short[full] = f"{first} {last[:k].capitalize()}."
                break
        else:
            short[full] = f"{first} {last[:3].capitalize()}."
for _full in players:
    if _full.lower() in overrides:
        short[_full] = overrides[_full.lower()]
dupes = {v for v in short.values() if list(short.values()).count(v) > 1}

# listed score, adj and real score per stop
table = {full: {} for full in players}
for s, rows in results.items():
    seen = {}
    for pos, full in rows:
        j = seen.get(pos, 0)  # 0 for the first player listed at this position
        seen[pos] = j + 1
        real = max(TOP - (pos - 1), FLOOR)
        listed = max(real - j, FLOOR)
        table[full][s] = (listed, real - listed)

out = []
for full in players:
    st = table[full]
    best = sorted(st, key=lambda s: -(st[s][0] + st[s][1]))[:BEST]
    tot = sum(st[s][0] for s in best)
    adj = sum(st[s][1] for s in best)
    cells = []
    for s in range(1, stop_count + 1):
        if s in st:
            v, a = st[s]
            c = str(v)
            if s in best:
                c += "*"
            if a:  # shown on every tied stop; only counted stops add to the total
                c += f"+{a}"
            cells.append(c)
        else:
            cells.append("")
    out.append((tot + adj, tot, short[full], adj, cells))
out.sort(key=lambda r: (-r[0], -r[1], r[2]))

rank, prev, rows_out = 0, None, []
for i, (ta, t, name, a, cells) in enumerate(out, start=1):
    if ta != prev:
        rank, prev = i, ta
    rows_out.append([rank, name, t, a or "", ""] + cells)

with open(f"{ROOT}/_data/{year}/standings.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["rank", "name", "total", "adj", "final"] + [f"s{i}" for i in range(1, stop_count + 1)])
    w.writerows(rows_out)
os.makedirs(f"{ROOT}/results/{year}", exist_ok=True)
with open(f"{ROOT}/results/{year}/names_map.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["full", "short"])
    w.writerows(sorted(short.items()))

print(f"{len(rows_out)} players, {len(results)} of {stop_count} stops read")
for p in problems:
    print("  note:", p)
if dupes:
    print("STILL IDENTICAL short names, fix by hand:", ", ".join(sorted(dupes)))
