"""Compare paired field_trial runs for one scene. References are advisory."""
import argparse
import hashlib
import json
import math
from pathlib import Path
from statistics import median


REFERENCES = {"meanMs": 2, "p95Ms": 3}


def timings(raw):
    start, end = raw["boundsUs"]
    samples = sorted(dt for stamp, dt in raw["allPresentUs"] if start <= stamp-dt and stamp <= end)
    # A truncated log must not appear faster because the slow part is missing.
    if not samples or samples[0] <= 0 or end <= start or abs(sum(samples)/(end-start)-1) > .05:
        raise ValueError("incomplete or invalid presentation intervals")
    n = len(samples)
    return dict(n=n, meanMs=sum(samples)/n/1000, p95Ms=samples[math.ceil(n*.95)-1]/1000,
                p99Ms=samples[math.ceil(n*.99)-1]/1000, maxMs=samples[-1]/1000,
                over33ms=sum(dt > 33333 for dt in samples), over50ms=sum(dt > 50000 for dt in samples))


def read(folder):
    report = json.loads((folder/"report.json").read_bytes())
    raw = json.loads((folder/"raw.json").read_bytes())
    opts = report["options"]
    if (report["errors"] or not report["adapter"] or not report["binary"] or report["tickRate"] <= 0
            or report["graphics"][-1:] != [opts["quality"]] or opts["passes"] or opts["outage"]):
        raise ValueError(f"{folder}: invalid or instrumented run")
    if opts["motion"] == "orders":
        echo = report["input"]
        if not echo["selected"] or (echo["publishedAfterReleaseMs"] or {}).get("n") != 12:
            raise ValueError(f"{folder}: incomplete orders")
    case = {k: opts[k] for k in ("case", "size", "quality", "seconds", "motion", "no_hud", "mute")}
    case.update({k: report[k] for k in ("adapter", "map", "speed")})
    # Earlier trials kept their actual lens in env.json, not in options.
    env = folder/"env.json"
    settings = dict(item.split("=", 1) for item in json.loads(env.read_bytes())) if env.exists() else {}
    zoom = settings.get("EMPIRE_LAB_ZOOM", opts.get("zoom"))
    if zoom is None or not math.isfinite(float(zoom)) or float(zoom) <= 0:
        raise ValueError(f"{folder}: no reliable camera height")
    case.update(zoom=float(zoom), focus=settings.get("EMPIRE_LAB_FOCUS"))
    if opts["case"] != "fog":
        case["scenario"] = hashlib.sha256((folder/"scenario.json").read_bytes()).hexdigest()
    stats = timings(raw)
    start, end = raw["boundsUs"]
    if (end-start != opts["seconds"]*1_000_000 or
            stats["n"] != report["frame"]["ms"]["n"] or
            round(stats["p95Ms"], 3) != report["frame"]["ms"]["p95"]):
        raise ValueError(f"{folder}: raw/report mismatch")
    return dict(folder=str(folder), case=case, start=start, end=end, binary=report["binary"],
                fullFormation=opts["full_formation"], png=opts["png"],
                **stats, tickRate=report["tickRate"], startupMs=report["startupMs"],
                resources=report["pidResources"])


def compare(before, after):
    if len(before) < 2 or len(before) != len(after):
        raise ValueError("supply at least two paired runs in both orders")
    runs = sorted(before + after, key=lambda r: r["start"])
    if any(a["end"] > b["start"] for a, b in zip(runs, runs[1:])):
        raise ValueError("overlapping or duplicate samples")
    if any(r["case"] != runs[0]["case"] for r in runs):
        raise ValueError("scene, camera, adapter or options differ")
    for group in (before, after):
        if len({(r["binary"], r["fullFormation"], r["png"]) for r in group}) != 1:
            raise ValueError("multiple builds or rendering modes on the same side")
    pairs = list(zip(sorted(before, key=lambda r: r["start"]), sorted(after, key=lambda r: r["start"])))
    if len({a["start"] < b["start"] for a, b in pairs}) != 2:
        raise ValueError("include both A/B and B/A order")
    deltas = [{k: (b[k]-a[k])*100/a[k] for k in REFERENCES} for a, b in pairs]
    change = {k: median(d[k] for d in deltas) for k in REFERENCES}
    review = [k for k, limit in REFERENCES.items() if change[k] > limit + 1e-9]
    return dict(aboveReference=review, referencePct=REFERENCES, medianChangePct=change, pairsPct=deltas,
                review="Check stalls, loading, memory, simulation speed and visual parity separately.",
                before=before, after=after)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for side in ("before", "after"):
        parser.add_argument("--"+side, type=Path, nargs="+", required=True)
    args = parser.parse_args()
    try:
        result = compare([read(p) for p in args.before], [read(p) for p in args.after])
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))
    print(json.dumps(result, ensure_ascii=False, indent=2))
