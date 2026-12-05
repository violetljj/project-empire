"""Publish a matched land-unit GLB and VAT, retaining the previous bake on a write failure."""

from pathlib import Path
from shutil import copy2
from tempfile import TemporaryDirectory
import time


def replace(source, target):
    for attempt in range(6):
        try:
            source.replace(target)
            return
        except PermissionError as error:
            if getattr(error, "winerror", None) not in (5, 32, 33) or attempt == 5:
                raise
            time.sleep(.1 * (attempt + 1))


def publish(model: Path, baked: Path, output: Path):
    vat = output / "vat" / model.stem
    vat.mkdir(parents=True, exist_ok=True)
    files = [(model, output / model.name)]
    files.extend((baked / name, vat / name) for name in ("positions.png", "normals.png", "vat.json"))
    # Keep both revisions on the destination volume, including when --output is on another drive.
    with TemporaryDirectory(dir=output, prefix=".land-publish-") as temporary:
        stage = Path(temporary)
        prepared = []
        for source, target in files:
            pending = stage / target.name
            copy2(source, pending)
            previous = None
            if target.exists():
                previous = stage / (target.name + ".previous")
                copy2(target, previous)
            prepared.append((pending, target, previous))
        written = []
        try:
            for pending, target, previous in prepared:
                replace(pending, target)
                written.append((target, previous))
        except OSError:
            for target, previous in reversed(written):
                if previous is None:
                    target.unlink()
                else:
                    replace(previous, target)
            raise
