"""Shared argument handling for Blender model generators."""

import argparse
from operator import itemgetter
from pathlib import Path
import sys


def generator_args(*, default_directory=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path, nargs="?")
    parser.add_argument("--outdir", type=Path)
    parser.add_argument("--only", metavar="ID[,ID...]")
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    args = parser.parse_args(argv)
    if args.outdir is not None and args.directory is not None:
        parser.error("supply one output directory")
    directory = args.outdir or args.directory or default_directory
    if directory is None:
        parser.error("an output directory is required")
    ids = None
    if args.only is not None:
        ids = frozenset(part.strip() for part in args.only.split(","))
        if "" in ids:
            parser.error("--only requires non-empty asset IDs")
    return Path(directory).resolve(), ids


def selected_assets(recipes, ids, key=itemgetter(0)):
    """Validate every requested ID up front, then keep the full-build order."""
    if ids is None:
        return recipes
    recipes = tuple(recipes)
    missing = ids.difference(key(recipe) for recipe in recipes)
    if missing:
        raise ValueError("Unknown asset ID(s) for this generator: " + ", ".join(sorted(missing)))
    return [recipe for recipe in recipes if key(recipe) in ids]
