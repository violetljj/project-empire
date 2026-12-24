"""Review one arm in a uniformly sampled clip, without Blender or a weapon rig.

Use review(shoulder, elbow, wrist, grip, ...) or python arm_review.py clip.json
where the JSON object holds the same arguments. Each trajectory is N x XYZ,
in the same coordinate system. "grip" is a point on the HAND (e.g. a palm
socket), never on the travelling projectile. Thus an empty hand is still
checked. "held" distinguishes item ownership from an empty hand; "phase"
can split loads, strikes and the slide back to the centre of a new shaft.
"valid" is reserved for unavailable samples, not for excluding release.

Limits are opt-in, exclusive, and per take. A 30 Hz sword test may use
dict(wrist_max=36, elbow_min=55, elbow_max=175, step_max=22); a bow draw
or a braced crossbow can have different limits and phase overrides. Compare
speed_max (degrees/s), not step_max (degrees/sample), across frame rates.
spike_max (degrees) gates deviations from constant-speed interpolation.
Prefix a motion limit with upper_, fore_, or hand_ to isolate one segment.
This measures directions, not axial twist, finger contacts or blade alignment.
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np

SEGMENTS = ("upper", "fore", "hand")
KEYS = ("wrist_max", "elbow_min", "elbow_max", "step_max", "speed_max", "spike_max")


MOTION = ("step_max", "speed_max", "spike_max")
SEGMENT_KEYS = {part + "_" + metric for part in SEGMENTS for metric in MOTION}


def _angle(a, b):
    return np.degrees(np.arccos(np.clip((a * b).sum(-1), -1.0, 1.0)))


def _mask(value, n, label):
    if value is None:
        return np.ones(n, dtype=bool)
    data = np.asarray(value)
    if data.shape != (n,) or not np.isin(data, [0, 1]).all():
        raise ValueError(f"{label} requires one boolean per sample")
    return data.astype(bool)


def _measure(points, valid, fps):
    # No interpolation across holes. Assign an incoming step to its end
    # frame, including at phase changes (often where a pop occurs).
    xyz = points.copy()
    xyz[~valid] = 0.0
    bones = np.diff(xyz, axis=1)
    lengths = np.linalg.norm(bones, axis=-1)
    broken = valid & (~np.isfinite(lengths) | (lengths <= 0.0)).any(axis=1)
    if broken.any():
        raise ValueError(
            f"non-finite or collapsed arm at {np.flatnonzero(broken).tolist()}"
        )
    axes = bones / np.where(valid[:, None], lengths, 1.0)[:, :, None]
    axes[~valid] = np.nan
    u, v, p = axes.transpose(1, 0, 2)
    data = {"wrist": _angle(v, p), "elbow": _angle(-u, v)}
    for name, a in zip(SEGMENTS, (u, v, p), strict=True):
        step = np.full(len(a), np.nan)
        step[1:] = _angle(a[1:], a[:-1])
        data[name + "_step"] = step
        data[name + "_speed"] = step * fps
        # Mid-sample angular error vs constant-speed motion on the sphere.
        # A fast, smooth sweep has a high speed but a low spike. Antipodal
        # endpoints have no unique midpoint; both steps are still measured.
        mid = a[2:] + a[:-2]
        length = np.linalg.norm(mid, axis=1)
        midpoint = mid / np.where(length > 1.0e-8, length, np.nan)[:, None]
        spike = np.full(len(a), np.nan)
        spike[1:-1] = _angle(a[1:-1], midpoint)
        data[name + "_spike"] = spike
    return data


def _summary(metrics, mask):
    out = {"count": int(mask.sum()), "peaks": {}}
    for key, values in metrics.items():
        indices = np.flatnonzero(mask & np.isfinite(values))
        if not len(indices):
            continue
        for side, fn in (("min", np.argmin), ("max", np.argmax)):
            if side == "min" and key != "elbow":
                continue
            i = int(indices[fn(values[indices])])
            out["peaks"][key + "_" + side] = {"frame": i, "value": float(values[i])}
    return out


def review(
    shoulder,
    elbow,
    wrist,
    grip,
    *,
    fps=30.0,
    valid=None,
    held=None,
    phase=None,
    limits=None,
    overrides=None,
):
    """Return JSON-ready peaks, labelled per-frame values and violations.

    Frame indices are zero-based within the supplied clip. A missing held
    mask means unknown, not held. No limit is applied unless supplied.
    Overrides map phase labels to limit dictionaries, e.g.
    overrides={"loose": {"speed_max": 630}}.
    """
    points = np.stack((shoulder, elbow, wrist, grip), axis=1).astype(float)
    if points.ndim != 3 or points.shape[1:] != (4, 3) or not len(points):
        raise ValueError("expected four nonempty N x 3 trajectories")
    if not np.isfinite(fps) or fps <= 0:
        raise ValueError("fps must be positive")
    n = len(points)
    valid = _mask(valid, n, "valid")
    if not valid.any():
        raise ValueError("no valid samples")
    status = (
        np.where(_mask(held, n, "held"), "held", "empty")
        if held is not None
        else np.full(n, "unknown")
    )
    labels = np.full(n, "clip") if phase is None else np.asarray(phase, dtype=str)
    if labels.shape != (n,):
        raise ValueError("phase requires one label per sample")
    limits = {} if limits is None else limits
    overrides = {} if overrides is None else overrides
    if set(overrides) - set(labels):
        raise ValueError("unknown phase in overrides")
    for policy in (limits, *overrides.values()):
        for key, value in policy.items():
            if (
                (key not in KEYS and key not in SEGMENT_KEYS)
                or not np.isfinite(value)
                or value < 0
            ):
                raise ValueError(f"invalid limit {key}: {value}")

    def expand(policy):
        # Segment-specific rules win over a broad bound in the same
        # policy. Phase rules then supersede the clip baseline.
        table = {
            part + "_" + key: value
            for key, value in policy.items()
            if key in MOTION
            for part in SEGMENTS
        }
        table.update((key, value) for key, value in policy.items() if key not in MOTION)
        return table

    baseline = expand(limits)
    policies = {
        label: baseline | expand(overrides.get(label, {}))
        for label in np.unique(labels)
    }
    metrics = _measure(points, valid, fps)
    frames = []
    issues = []
    for i in np.flatnonzero(valid).tolist():
        tag = {"frame": i, "phase": str(labels[i]), "state": str(status[i])}
        row = {k: float(v[i]) for k, v in metrics.items() if np.isfinite(v[i])}
        frames.append({**tag, **row})
        for test, threshold in policies[tag["phase"]].items():
            name, side = test.rsplit("_", 1)
            if name not in row:
                continue
            value = row[name]
            exceeds = value >= threshold if side == "max" else value <= threshold
            if exceeds:
                issues.append(
                    {
                        **tag,
                        "metric": name,
                        "value": value,
                        "limit": test,
                        "threshold": float(threshold),
                    }
                )
    return {
        "fps": float(fps),
        "skipped": np.flatnonzero(~valid).tolist(),
        "overall": _summary(metrics, valid),
        "by_phase": {
            str(k): _summary(metrics, valid & (labels == k)) for k in np.unique(labels)
        },
        "by_state": {
            str(k): _summary(metrics, valid & (status == k)) for k in np.unique(status)
        },
        "frames": frames,
        "violations": issues,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clip", help="JSON clip path, or - for stdin")
    source = parser.parse_args().clip
    payload = (
        sys.stdin.read()
        if source == "-"
        else Path(source).read_text(encoding="utf-8-sig")
    )
    report = review(**json.loads(payload))
    print(json.dumps(report, ensure_ascii=False, allow_nan=False, indent=2))
    sys.exit(int(bool(report["violations"])))
