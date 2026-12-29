"""Keep intermediates out of both the authoring library and game directory."""

from pathlib import Path
import os

here = Path(__file__).resolve().parent
repo = next(p for p in here.parents if (p / "packages/assets-gen/vat").is_dir())
stage = Path(os.environ.get("EMPIRE_WORKER_STAGE", repo / "tmp/field-workers"))
issued = Path(os.environ.get("EMPIRE_WORKER_OUTPUT", here.parents[1]))
