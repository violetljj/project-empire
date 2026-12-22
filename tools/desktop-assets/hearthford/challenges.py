"""Export the shared, playable Hearthford map for the three native challenges.

Only produces the match start. Objectives are authored separately in chapters.json.
Run with --check to compare in memory without touching the shipped input.
"""
import argparse
import json

from living_ward import ROOT, convoy, crossing, wharf


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    dest = ROOT / "packages/data/src/packs/desktop/hearthford/field.json"
    match = convoy(crossing(wharf()))
    match["map"].update(id="hearthford", name="风磨渡")
    # In the main pack the capture radius is larger than the old exhibit's.
    # Place the escort on the north-west path, OUTSIDE the circle; a lone
    # right-click on the market must not win the whole expedition unattended.
    posts = {(25, 36): (23, 34), (26, 36): (24, 34)}
    for actor in match["map"]["placements"]:
        here = (actor["tileX"], actor["tileY"])
        if actor["defId"] == "spearman" and actor["ownerId"] == 0 and here in posts:
            actor["tileX"], actor["tileY"] = posts.pop(here)
    if posts:
        raise ValueError("Missing west escort in the shared Hearthford map")
    # Two short files cover the lead spears without fanning out into the
    # eastern pursuit lane. They start on the home shore, clear of both flags.
    # They are ordinary archers in the opening roster, not a scripted spawn.
    for x, y in ((44, 48), (45, 48), (44, 47), (45, 47)):
        match["map"]["placements"].append({
            "defId": "archer", "ownerId": 0,
            "tileX": x, "tileY": y, "facingMilliDeg": 90000,
        })
    match.update(diplomacyLocked=True, victoryMode="conquest")
    encoded = json.dumps(match, ensure_ascii=False, separators=(",", ":")) + "\n"
    if args.check:
        if dest.read_text(encoding="utf-8") != encoded:
            raise SystemExit("Hearthford map differs. Rebuild with python -B tools/desktop-assets/hearthford/challenges.py")
    else:
        dest.parent.mkdir(exist_ok=True, parents=True)
        dest.write_text(encoded, encoding="utf-8", newline="\n")
    print(f"Hearthford {match['seed']} | {len(match['map']['placements'])} placements | {dest.name}")


if __name__ == "__main__":
    main()
