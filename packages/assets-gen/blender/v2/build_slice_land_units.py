"""Build selected TASK-264 land units and their matching desktop VAT bakes."""

import argparse
from importlib import import_module
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
AUTHORING = HERE / "authoring" / "desktop"
UNITS = {
    "v2_trade_cart_west_europe": "task264_west_cart",
    "v2_trade_cart_steppe_nomad": "task264_land_cart",
    "v2_field_pioneer_west_europe": "task264_land_pioneer",
    "v2_field_pioneer_steppe_nomad": "task264_steppe_pioneer",
    "v2_hospitaller_standard_west_europe": "task264_west_medic",
    "v2_hospitaller_standard_steppe_nomad": "task264_land_hospitaller",
}


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ids", choices=sorted(UNITS), nargs="+")
    parser.add_argument("--output", type=Path, default=AUTHORING)
    parser.add_argument("--threads", type=int, default=2)
    args = parser.parse_args(argv)
    args.output.mkdir(parents=True, exist_ok=True)
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(HERE))
    for identity in args.ids:
        if identity.startswith(("v2_field_pioneer_", "v2_hospitaller_standard_")):
            from task269_b3 import pack_unit
            pack_unit(identity, args.output, threads=args.threads)
        else:
            import_module(UNITS[identity]).build(args.output, threads=args.threads)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:])
