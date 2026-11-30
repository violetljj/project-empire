"""Encode the offline, phase-locked camera comparison from the two frame sequences."""

import argparse
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def recording(path):
    meta = json.loads((path / "film.json").read_text(encoding="utf-8-sig"))
    count = meta["frames"]
    if count != 96 or meta["fps"] != 12:
        raise ValueError(f"{path}: expected 96 frames at 12 fps")
    files = [path / f"frame-{i:03}.png" for i in range(count)]
    missing = [p for p in files if not p.is_file()]
    if missing:
        raise ValueError(f"Missing frame {missing[0]}")
    return meta, files


def side_by_side(old, new, index, fps, font, name):
    with Image.open(old) as a, Image.open(new) as b:
        if a.size != (960, 504) or a.size != b.size:
            raise ValueError(f"Frame {index}: expected 960x504, got {a.size} and {b.size}")
        width, height = a.size
        image = Image.new("RGB", (2 * width, height + 30), (27, 33, 29))
        image.paste(a.convert("RGB"), (0, 30))
        image.paste(b.convert("RGB"), (width, 30))
    draw = ImageDraw.Draw(image)
    draw.text((12, 4), "THREE.JS  |  ORIGINAL GAME", font=font, fill="#f2f0de")
    draw.text((width + 12, 4), name, font=font, fill="#f2f0de")
    draw.text((2 * width - 130, 4), f"{index/fps:05.2f} s  /  8 s", font=font, fill="#e8c77e")
    return image


def encode_mp4(ffmpeg, out, sequence, fps):
    command = [ffmpeg, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1920x534",
               "-r", str(fps), "-i", "-", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
               "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as child:
        for frame in sequence:
            child.stdin.write(frame.tobytes())
        child.stdin.close()
        if child.wait() != 0:
            raise RuntimeError("ffmpeg failed to encode MP4")


def encode_webp(out, sequence, fps, count):
    # The cumulative duration is an integer 8000 ms even at fractional 12-fps intervals.
    durations = [round((i+1)*1000/fps) - round(i*1000/fps) for i in range(count)]
    first = next(sequence)
    first.save(out, format="WEBP", save_all=True, append_images=sequence, duration=durations,
               quality=85, method=3, loop=0)
    with Image.open(out) as encoded:
        if encoded.n_frames != count:
            raise ValueError(f"Expected {count} encoded frames, found {encoded.n_frames}")
        encoded.seek(count - 1)
        encoded.load()
        end_ms = encoded.info["timestamp"] + encoded.info["duration"]
        if end_ms != round(1000 * count / fps):
            raise ValueError(f"Unexpected film duration: {end_ms} ms")


def encode_with_blender(blender, out, sequence, fps):
    script = Path(__file__).with_name("blender_mp4.py").resolve()
    with tempfile.TemporaryDirectory(prefix="empire-camera-frames-") as directory:
        for index, image in enumerate(sequence):
            image.save(Path(directory) / f"{index:03}.bmp")
        subprocess.run([blender, "-b", "--factory-startup", "-noaudio", "-t", "4",
                        "--python-exit-code", "1", "--python", str(script), "--",
                        directory, str(out.resolve()), str(fps)], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", required=True, type=Path, help="full old-game frame directory")
    parser.add_argument("--native", required=True, type=Path, help="native frame directory")
    parser.add_argument("--out", required=True, type=Path, help="use the dashboard's film/ directory")
    parser.add_argument("--ffmpeg", help="optional ffmpeg with the libx264 encoder")
    parser.add_argument("--blender", help="use Blender 5's bundled H.264 encoder when ffmpeg is unavailable")
    args = parser.parse_args()
    reference, old = recording(args.reference)
    native, new = recording(args.native)
    if not reference.get("fixtureSha256") or reference["fixtureSha256"] != native.get("fixtureSha256"):
        raise ValueError("Film fixture hashes differ or were not recorded")
    try:
        font = ImageFont.truetype("segoeui.ttf", 16)
    except OSError:
        font = ImageFont.load_default(size=16)
    fps, count = native["fps"], native["frames"]
    name = "RUST + WGPU  |  " + str(native.get("backend", "NATIVE")).upper()
    sequence = (side_by_side(a, b, i, fps, font, name) for i, (a,b) in enumerate(zip(old, new)))
    args.out.mkdir(parents=True, exist_ok=True)
    ffmpeg = args.ffmpeg or shutil.which("ffmpeg")
    h264 = ffmpeg and b"libx264 " in subprocess.run(
        [ffmpeg, "-hide_banner", "-encoders"], capture_output=True, check=True).stdout
    mp4 = h264 or args.blender
    movie = "blackwood-side-by-side.mp4" if mp4 else "blackwood-side-by-side.webp"
    if h264:
        encode_mp4(ffmpeg, args.out / movie, sequence, fps)
    elif args.blender:
        encode_with_blender(args.blender, args.out / movie, sequence, fps)
    else:
        encode_webp(args.out / movie, sequence, fps, count)
    manifest = {"file": movie, "reference": reference, "native": native, "fps": fps, "frames": count,
                "durationSeconds": count/fps, "size": [1920, 534]}
    (args.out / "pair.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(args.out / movie)


if __name__ == "__main__":
    main()
