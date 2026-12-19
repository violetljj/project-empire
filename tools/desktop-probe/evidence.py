"""Diagnostic samples for the worst adjacent frame pair; never replace the gate metric."""
import math
from uuid import uuid4

from frames import Frame


def _stats(counts, total, gate_total):
    samples, changed, accumulated, peak, gate = counts
    return {"samples": samples, "changed": changed,
            "meanRgb": round(accumulated / (samples * 3), 4) if samples else None,
            "peakRgb": round(peak / 3, 3) if samples else None,
            "share": round(accumulated / total, 4) if total else 0,
            "gateShare": round(gate / gate_total, 4) if gate_total else None}


def _heat(delta, base):
    # Warm colours show change. Neutral dimmed luminance locates it on the screen.
    if delta == 0:
        return bytes((base, base, base, 255))
    value = min(255, 40 + round(15 * math.sqrt(delta)))
    return bytes((28, max(24, (value - 120) * 7 // 4), value, 255))


def diagnose(before, after, rects, band=None):
    """Extend the gate's 7px sampling grid to the whole viewport (including top HUD).

    The gate uses |sum(RGBa) - sum(RGBb)|/3. This auxiliary view uses the
    mean of absolute channel deltas instead, so hue-only changes stay visible.
    Hit rectangles are geometry, not a semantic mask of what moved.
    """
    width, height = before.width, before.height
    a, b = before.bgra, after.bgra
    image = bytearray(width * height * 4)
    bins = {}
    areas = {"hudHits": [0] * 5, "outsideHits": [0] * 5} if rects else {"unknown": [0] * 5}
    stripe = ("left", "mid", "right").index(band) if band else None
    total = gate_total = 0
    for y in range(4, height, 7):
        # Include x=5 and y=60 exactly as in the legacy probe, extend edge cells.
        spans = [(l, r) for l, top, r, bottom in rects if top <= y < bottom]
        row = bytearray(width * 4)
        for x in range(5, width, 7):
            p = (y * width + x) * 4
            delta = abs(a[p] - b[p]) + abs(a[p+1] - b[p+1]) + abs(a[p+2] - b[p+2])
            total += delta
            # A bright change in the top bar may contribute nothing to the
            # failed gate. Account for exactly the peak band's samples too.
            gate = 0
            if 60 <= y < height - 10 and x * 3 // width == stripe:
                gate = abs(sum(a[p:p+3]) - sum(b[p:p+3]))
                gate_total += gate
            key = "unknown" if not rects else (
                "hudHits" if any(l <= x < r for l, r in spans) else "outsideHits")
            tile = x // 112, y // 112
            for counts in (areas[key], bins.setdefault(tile, [0] * 5)):
                counts[0] += 1
                counts[1] += int(delta > 0)
                counts[2] += delta
                counts[3] = max(counts[3], delta)
                counts[4] += gate
            base = (a[p] + a[p + 1] + a[p + 2]) // 12
            left, right = (0 if x == 5 else x - 3), (width if x + 7 >= width else x + 4)
            row[left * 4:right * 4] = _heat(delta, base) * (right - left)
        top, bottom = (0 if y == 4 else y - 3), (height if y + 7 >= height else y + 4)
        image[top * width * 4:bottom * width * 4] = row * (bottom - top)

    hotspots = []
    for (i, j), counts in sorted(bins.items(), key=lambda pair: (-pair[1][4], -pair[1][2]))[:5]:
        if not counts[2]:
            break
        hotspots.append({"bounds": [i * 112, j * 112, min(width, (i + 1) * 112),
                                    min(height, (j + 1) * 112)], **_stats(counts, total, gate_total)})
    return Frame(width, height, bytes(image)), {
        "metric": "mean absolute channel delta (0..255), 7px samples including HUD",
        "gateShareMetric": "Share of RGB-sum difference in the peak band on the original gate grid.",
        "regionBasis": "Physical hit rectangles only, not a layer mask or cause.",
        "regions": [{"name": key, **_stats(values, total, gate_total)} for key, values in areas.items()],
        "hotspots": hotspots,
    }


def save_worst(run, frames, diffs, times, rects):
    i, band, peak = max(((i, band, value) for i, row in enumerate(diffs)
                        for band, value in row.items()), key=lambda item: item[2])
    heatmap, result = diagnose(frames[i], frames[i + 1], rects, band)
    result.update(band=band, peak=peak, pair=[i, i + 1], pairIndexBase=0, captureMs=times[i:i + 2])
    prefix = "stable-" + uuid4().hex
    for key, frame in (("before", frames[i]), ("after", frames[i+1]), ("heatmap", heatmap)):
        path = run / f"{prefix}-{key}.png"
        frame.save(path)
        result[key] = str(path)
    return result
