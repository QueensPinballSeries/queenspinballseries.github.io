#!/usr/bin/env python3
"""Validate the data files before they ship.

Names: first name plus an optional short last initial, never a full name.
Allowed: "Alberto", "Matt Gra.", "Kaite M."
Flagged: "Alberto Ruiz", "Chris Dooley NY"
Standings: stop cells look like 91, 91* or 91*+1, and Adj equals the sum of the +N credits.
"""
import csv, datetime, glob, os, re, sys

OK = re.compile(r"^\S+( [A-Z][a-z]{0,3}\.)?$")
bad = []

CELL = re.compile(r"^\d+\*?(\+\d+)?$")

for path in sorted(glob.glob("_data/*/standings.csv")):
    with open(path, newline="") as f:
        for i, row in enumerate(csv.DictReader(f), start=2):
            name = (row.get("name") or "").strip()
            if name and not OK.match(name):
                bad.append(f"{path}:{i}: name '{name}'")
            stop_adj = 0
            for key, cell in row.items():
                if not re.fullmatch(r"s\d+", key or "") or not (cell or "").strip():
                    continue
                cell = cell.strip()
                if not CELL.match(cell):
                    bad.append(f"{path}:{i}: {name} {key} '{cell}' is not a score like 91, 91* or 91*+1")
                elif "+" in cell:
                    if "*" not in cell:
                        bad.append(f"{path}:{i}: {name} {key} '{cell}' has an Adj on a stop that isn't counted (no *)")
                    stop_adj += int(cell.split("+")[1])
            col = (row.get("adj") or "").strip()
            if col and not col.isdigit():
                bad.append(f"{path}:{i}: {name} adj '{col}' is not a number")
            elif int(col or 0) != stop_adj:
                bad.append(f"{path}:{i}: {name} adj is {col or 0} but the stops add up to {stop_adj}")

for path in sorted(glob.glob("_data/*/series.yml")):
    for i, line in enumerate(open(path), start=1):
        m = re.match(r"^creator:\s*(.+?)\s*$", line)
        if m:
            name = m.group(1).strip("\"'")
            if name and not OK.match(name):
                bad.append(f"{path}:{i}: creator '{name}'")

for path in sorted(glob.glob("_data/*/stops.yml")):
    for i, line in enumerate(open(path), start=1):
        m = re.match(r"^\s+organizer:\s*(.+?)\s*$", line)
        if m:
            name = m.group(1).strip("\"'")
            if name and not OK.match(name):
                bad.append(f"{path}:{i}: organizer '{name}'")
        m = re.match(r"^\s+winner:\s*(.+?)\s*$", line)
        if m:
            name = m.group(1).strip("\"'")
            if name and not OK.match(name):
                bad.append(f"{path}:{i}: winner '{name}'")


def check_date(path, i, label, value, year, month_only=False):
    pattern = r"\d{4}-\d{2}" if month_only else r"\d{4}-\d{2}-\d{2}"
    if not re.fullmatch(pattern, value):
        bad.append(f"{path}:{i}: {label} '{value}' should be written {'YYYY-MM' if month_only else 'YYYY-MM-DD'}")
        return
    try:
        datetime.date.fromisoformat(value if not month_only else value + "-01")
    except ValueError:
        bad.append(f"{path}:{i}: {label} '{value}' is not a real date")
        return
    if year and not value.startswith(year):
        bad.append(f"{path}:{i}: {label} '{value}' is not in {year}")

for path in sorted(glob.glob("_data/*/stops.yml")):
    year = os.path.basename(os.path.dirname(path))
    seen = {}
    for i, line in enumerate(open(path), start=1):
        m = re.match(r"^(?:- |\s+)(date|month):\s*(.*?)\s*$", line)
        if m and m.group(2):
            check_date(path, i, m.group(1), m.group(2).strip("\"'"), year, m.group(1) == "month")

for path in sorted(glob.glob("_data/*/series.yml")):
    year = os.path.basename(os.path.dirname(path))
    for i, line in enumerate(open(path), start=1):
        m = re.match(r"^final_date:\s*(.+?)\s*$", line)
        if m:
            check_date(path, i, "final_date", m.group(1).strip("\"'"), year)

if bad:
    print("Fix these:")
    print("\n".join("  " + b for b in bad))
    sys.exit(1)
print("Names and standings OK")
