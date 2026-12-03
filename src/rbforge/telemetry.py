"""Playtest telemetry to CSV: `rbforge telemetry console.txt --out fights.csv`, or `--live`.

The game prints one line per event in Studio, `TELEMETRY {"event":"fight_end","ttk":7.2,...}` (the
balance kit's Telemetry module does this), and this turns those lines into rows. Columns are every key
seen, in first-seen order. Nothing is sent anywhere and no data store is touched: the console is the
transport, so it works in the one Studio window with no extra service.
"""
import csv
import io
import json

DEFAULT_PREFIX = "TELEMETRY"


def parse_lines(lines, prefix=DEFAULT_PREFIX):
    """(rows, skipped): a row per line holding `<prefix> {json object}`; a line whose JSON does not parse
    is counted in skipped, not guessed at. The prefix may follow a console timestamp."""
    rows, skipped = [], 0
    marker = prefix + " "
    for line in lines:
        at = line.find(marker)
        if at < 0:
            continue
        payload = line[at + len(marker):].strip()
        try:
            obj = json.loads(payload)
        except ValueError:
            skipped += 1
            continue
        if not isinstance(obj, dict):
            skipped += 1
            continue
        rows.append(obj)
    return rows, skipped


def columns(rows):
    cols = []
    for r in rows:
        for k in r:
            if k not in cols:
                cols.append(k)
    return cols


def _cell(v):
    if isinstance(v, (dict, list)):
        return json.dumps(v, separators=(",", ":"))
    if v is None:
        return ""
    return v


def to_csv(rows):
    cols = columns(rows)
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(cols)
    for r in rows:
        w.writerow([_cell(r.get(c)) for c in cols])
    return buf.getvalue()


def summarize(rows, skipped):
    events = {}
    for r in rows:
        key = str(r.get("event", "?"))
        events[key] = events.get(key, 0) + 1
    return {"rows": len(rows), "skipped": skipped, "columns": columns(rows), "events": events}
