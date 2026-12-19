"""Bake Blender-evaluated desktop GLB animations into lossless 16-bit VAT atlases."""

import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import shutil
import sys
import tempfile

import bpy
import numpy as np


sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here.parent / "vat"), str(here)]
from codec import (
    atlas_shape, decode_normals, decode_positions, encode_normals,
    encode_positions, frame_from_atlas, read_png, save_atlas,
)
from glb_source import BlenderSource, annotate_glb, unit_vectors
from preview import draw_card, photograph, snapshot


ACTIONS = ("idle", "walk", "run", "gather", "build", "attack", "death", "brace", "charge", "recoil")
LOOP_BY_DEFAULT = {"idle", "walk", "run", "gather", "build", "brace", "charge"}
CARD_FRACTIONS = (0.20, 0.55, 0.86)


def sample_times(duration, fps):
    if not math.isfinite(duration) or duration <= 0.0:
        raise ValueError("VAT requires clips with a finite positive duration")
    intervals = max(1, math.ceil(duration * fps - 1e-5))
    times = np.arange(intervals + 1, dtype=np.float64) / fps
    times[-1] = duration
    return times


def distance_mm(left, right):
    return np.linalg.norm(left - right, axis=-1) * 1000.0


def normal_errors_deg(left, right):
    # atan2 keeps precision for subdegree angles without float32 acos rounding.
    cross = np.linalg.norm(np.cross(left, right), axis=-1)
    dot = np.sum(left * right, axis=-1)
    return np.degrees(np.arctan2(cross, dot))


def bake_frames(source, durations):
    clips = {}
    frame_count = 0
    for name, duration in durations.items():
        times = sample_times(duration, source.fps)
        clips[name] = (frame_count, times)
        frame_count += len(times)
    positions = np.empty((frame_count, source.count, 3), dtype=np.float32)
    normals = np.empty_like(positions)
    for name, (first, times) in clips.items():
        print(f"Sampling {name}: {len(times)} frames", flush=True)
        source.select_clip(name)
        for index, t in enumerate(times, first):
            positions[index], normals[index] = source.sample(t)
    if not np.all(np.isfinite(positions)) or not np.all(np.isfinite(normals)):
        raise ValueError("Nonfinite coordinates in the sampled geometry")
    if np.any(np.sum(normals * normals, axis=-1) < 0.99):
        raise ValueError("Degenerate vertex normals in the sampled geometry")
    return positions, normals, clips


def difference_metrics(source, positions, normals, clips, decoded, make_preview):
    preview = {}
    report = []
    for name, (first, times) in clips.items():
        source.select_clip(name)
        card_frames = [math.floor((len(times) - 2) * f) for f in CARD_FRACTIONS] if make_preview else []
        card_poses = {}
        worst_pos = worst_normal = worst_mid = worst_mid_normal = 0.0
        angular_counts = {f"above{limit}Degrees": 0 for limit in (10, 45, 90)}
        angular_worst = {}
        previous_positions, previous_normals = decoded(first)
        for i, seconds in enumerate(times):
            frame = first + i
            points, vectors = decoded(frame) if i else (previous_positions, previous_normals)
            worst_pos = max(worst_pos, float(distance_mm(positions[frame], points).max()))
            worst_normal = max(worst_normal, float(normal_errors_deg(normals[frame], vectors).max()))
            if i:
                subframe = 0.5 * (seconds + times[i - 1])
                source_pos, source_norm = source.sample(subframe)
                lerped_pos = (previous_positions + points) * 0.5
                mixed_norm = (previous_normals + vectors) * 0.5
                lerped_norm = np.where(np.sum(mixed_norm * mixed_norm, axis=-1, keepdims=True) > 1e-8,
                                       unit_vectors(mixed_norm), previous_normals)
                worst_mid = max(worst_mid, float(distance_mm(source_pos, lerped_pos).max()))
                angles = normal_errors_deg(source_norm, lerped_norm)
                for limit in (10, 45, 90):
                    angular_counts[f"above{limit}Degrees"] += int(np.count_nonzero(angles > limit))
                worst_vertex = int(np.argmax(angles))
                if angles[worst_vertex] > worst_mid_normal:
                    worst_mid_normal = float(angles[worst_vertex])
                    angular_worst = {
                        "vertexId": worst_vertex, "timeSeconds": float(subframe),
                        "triangleAreaMm2": source.triangle_area_mm2(worst_vertex, source_pos),
                    }
                if i - 1 in card_frames:
                    card_poses[i - 1] = snapshot(source, subframe, lerped_pos, lerped_norm)
            previous_positions, previous_normals = points, vectors
        loop_distance = distance_mm(positions[first], positions[first + len(times) - 1])
        report.append({
            "name": name, "firstFrame": first, "frameCount": len(times),
            "durationSeconds": float(times[-1]), "loopByDefault": name in LOOP_BY_DEFAULT,
            "maxBakedPositionErrorMm": worst_pos, "maxBakedNormalErrorDegrees": worst_normal,
            "maxMidpointPositionErrorMm": worst_mid, "maxMidpointNormalErrorDegrees": worst_mid_normal,
            "midpointNormalSamples": {"total": (len(times) - 1) * source.count, **angular_counts},
            "worstMidpointNormalSample": angular_worst,
            "endpointPositionDeltaMm": float(loop_distance.max()),
            "endpointPositionP95Mm": float(np.percentile(loop_distance, 95)),
        })
        preview[name] = [card_poses[index] for index in card_frames]
    return report, preview


def transitions(positions, clips):
    return {
        name: {
            target: {
                "maxMm": float(distances.max()), "p95Mm": float(np.percentile(distances, 95)),
            }
            for target, (target_first, _) in clips.items()
            for distances in [distance_mm(positions[first + len(times) - 1], positions[target_first])]
        }
        for name, (first, times) in clips.items()
    }


def previous_frames(reference, vertices, fps, bindings, clip_lengths):
    path, folder = reference
    meta = json.loads((folder / "vat.json").read_text(encoding="utf-8"))
    if (meta["fps"] != fps or meta["vertices"] != vertices or meta["primitives"] != bindings
            or sha256(path.read_bytes()).hexdigest() != meta["sourceSha256"]
            or any(abs(clip_lengths.get(clip["name"], -1) - clip["durationSeconds"]) > 1e-6 for clip in meta["clips"])):
        raise ValueError("The reference VAT no longer matches the unchanged mesh and clips")
    frames = meta["frames"]
    shape = meta["atlas"]

    def unpack(name, channels):
        return read_png(folder / name).reshape(shape["vertexLanes"], frames, shape["width"], channels).transpose(
            1, 0, 2, 3).reshape(frames, -1, channels)[:, :vertices]

    low = np.asarray(meta["bounds"]["min"], dtype=np.float32)
    high = np.asarray(meta["bounds"]["max"], dtype=np.float32)
    return meta, decode_positions(unpack("positions.png", 3), low, high - low), unpack("normals.png", 2)


def run(source_path, destination, fps, make_preview, *, reference=None, source_factory=BlenderSource):
    model = source_path.stem
    with tempfile.TemporaryDirectory(prefix="empire-vat-") as tmp:
        tmp = Path(tmp)
        marked = tmp / f"{model}.glb"
        vertices, clip_lengths, bindings, fingerprint = annotate_glb(source_path, marked)
        order = [name for name in ACTIONS if name in clip_lengths]
        order.extend(sorted(name for name in clip_lengths if name not in ACTIONS))
        source = source_factory(marked, vertices, fps)
        history = None
        if reference is not None:
            if make_preview:
                raise ValueError("The standalone comparison card needs a fresh bake of every clip")
            history, old_positions, old_normals = previous_frames(reference, vertices, fps, bindings, clip_lengths)
            old_count = len(history["clips"])
            if [clip["name"] for clip in history["clips"]] != order[:old_count] or old_count == len(order):
                raise ValueError("Rebakable reference clips must precede the added clips")
            order = order[old_count:]
        positions, normals, clips = bake_frames(source, {name: clip_lengths[name] for name in order})
        if history:
            added_first = history["frames"]
            clips = {name: (first + added_first, times) for name, (first, times) in clips.items()}
            positions = np.concatenate((old_positions, positions))
            normals = np.concatenate((decode_normals(old_normals), normals))
        low = positions.min(axis=(0, 1))
        high = positions.max(axis=(0, 1))
        span = high - low
        position_file, normal_file = tmp / "positions.png", tmp / "normals.png"
        encoded_positions = encode_positions(positions, low, span)
        encoded_normals = encode_normals(normals)
        if history:
            encoded_normals[:added_first] = old_normals
        position_atlas = save_atlas(position_file, encoded_positions)
        normal_atlas = save_atlas(normal_file, encoded_normals)

        def decoded(frame):
            return (
                decode_positions(frame_from_atlas(position_atlas, frame, vertices), low, span),
                decode_normals(frame_from_atlas(normal_atlas, frame, vertices)),
            )

        clip_info, previews = difference_metrics(source, positions, normals, clips, decoded, make_preview)
        old_names = []
        if history:
            old_names = [clip["name"] for clip in history["clips"]]
            prior = []
            ranges = {}
            for clip in history["clips"]:
                first, stop = clip["firstFrame"], clip["firstFrame"] + clip["frameCount"]
                reencoded = decode_positions(encoded_positions[first:stop], low, span)
                extra_error = float(distance_mm(positions[first:stop], reencoded).max())
                prior.append({**clip,
                              "maxBakedPositionErrorMm": clip["maxBakedPositionErrorMm"] + extra_error,
                              "maxMidpointPositionErrorMm": clip["maxMidpointPositionErrorMm"] + extra_error})
                ranges[clip["name"]] = (first, sample_times(clip["durationSeconds"], fps))
            clip_info = prior + clip_info
            clips = {**ranges, **clips}
        width, lanes, height = atlas_shape(len(positions), vertices)
        texture_bytes = {p.name: p.stat().st_size for p in (position_file, normal_file)}
        report = {
            "formatVersion": 1, "assetId": model, "blenderVersion": bpy.app.version_string,
            "sourceSha256": fingerprint, "fps": fps, "vertices": vertices,
            "frames": len(positions), "primitives": bindings,
            "positionSpace": "glTF asset-root meters (+Y up, +Z forward)",
            "bounds": {"min": low.tolist(), "max": high.tolist()},
            "encoding": {"range": [0, 65535], "positions": "rgb16-unorm", "normals": "gray-alpha16-octahedral-unorm"},
            "atlas": {"width": width, "height": height, "vertexLanes": lanes,
                      "layout": "x=vertexIndex%width, y=(vertexIndex/width)*frames+frameIndex"},
            "textureBytes": texture_bytes,
            "gpuBytesRgba16PlusRg16": width * height * 12,
            "clips": clip_info,
            "transitionSnapFromEndToStart": transitions(positions, clips),
        }
        if history:
            report["reusedClips"] = {
                "sourceSha256": history["sourceSha256"], "names": old_names,
                "measurementVertexCount": history.get("measurementVertexCount", vertices),
            }
        for key in ("maxBakedPositionErrorMm", "maxBakedNormalErrorDegrees", "maxMidpointPositionErrorMm", "maxMidpointNormalErrorDegrees"):
            report[key] = max(clip[key] for clip in clip_info)
        outputs = [position_file, normal_file]
        if make_preview:
            card = tmp / "review.png"
            draw_card(card, model, report, previews, photograph(source, previews, tmp / "grid.png"))
            outputs.append(card)
        metadata = tmp / "vat.json"
        metadata.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        destination.mkdir(parents=True, exist_ok=True)
        # A generated payload can share its NTFS file with another checkout.
        # Replace this directory entry; never truncate the other's image.
        with tempfile.TemporaryDirectory(dir=destination, prefix=".publish-") as stage:
            for artifact in [*outputs, metadata]:
                fresh = Path(stage) / artifact.name
                shutil.copy2(artifact, fresh)
                fresh.replace(destination / artifact.name)
    print(json.dumps({key: report[key] for key in (
        "assetId", "vertices", "frames", "textureBytes", "maxBakedPositionErrorMm",
        "maxMidpointPositionErrorMm", "maxBakedNormalErrorDegrees", "maxMidpointNormalErrorDegrees",
    )}), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Uncompressed desktop GLB with its original skin and named clips")
    parser.add_argument("--output", type=Path, required=True, help="Per-unit output directory")
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--skip-preview", action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    if not 1 <= args.fps <= 120:
        parser.error("Frame rate must be 1–120 fps")
    run(args.source.resolve(), args.output.resolve(), args.fps, not args.skip_preview)


if __name__ == "__main__":
    main()
