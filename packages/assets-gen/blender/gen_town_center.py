"""Single-asset entry point for the western dark-age town center."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gen_royal import build_town_center


if __name__ == "__main__":
    output = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "town_center_west_europe_dark.glb"
    build_town_center(os.path.abspath(output))
