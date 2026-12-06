"""Original action donors, before the browser roster was retired."""

from pathlib import Path
import subprocess


REPO = Path(__file__).resolve().parents[4]
ROSTER_REVISION = "5158ad1cad7b3c46e28a9c114aab3366ac79f887"
REVIEW_REVISION = "ec994337d835f74f7b339a614ef59f1716713371"
CORE_BUILDERS = {
    "v2_spearman_west_europe": "task269_core_spearman",
    "v2_archer_steppe_nomad": "task269_core_archer",
    "v2_knight_west_europe": "task269_core_knight",
    "v2_archer_west_europe": "task269_archer_west",
    "v2_steppe_mangudai_steppe_nomad": "task269_mangudai",
    "v2_spearman_steppe_nomad": "task269_line_spearman_steppe",
    "v2_shield_swordsman_west_europe": "task269_line_sword_west",
    "v2_shield_swordsman_steppe_nomad": "task269_line_sword_steppe",
}

# Apply the new material budget only to this release, not previous signed bakes.
BOUNDED_ATLAS_IDS = {
    "v2_archer_west_europe", "v2_archer_steppe_nomad", "v2_steppe_mangudai_steppe_nomad",
    "v2_shield_swordsman_west_europe", "v2_shield_swordsman_steppe_nomad",
    "v2_spearman_steppe_nomad", "v2_knight_west_europe",
}


def _read_blob(revision: str, path: str) -> bytes:
    return subprocess.check_output(["git", "cat-file", "blob", f"{revision}:{path}"], cwd=REPO)


def motion_source(identity: str, scratch: Path) -> Path:
    """Use an immutable donor, never yesterday's output from authoring/desktop."""
    scratch = Path(scratch)
    scratch.mkdir(parents=True, exist_ok=True)
    donor = scratch / (identity + "-motion.glb")
    path = f"packages/client/public/assets/models/v2/{identity}.glb"
    donor.write_bytes(_read_blob(ROSTER_REVISION, path))
    return donor


def review_baseline(identity: str, parent: Path, revision: str = REVIEW_REVISION) -> Path:
    """Recreate the pre-migration desktop mesh and its matching VAT for the plate."""
    parent = Path(parent)
    vat = f"vat/{identity}"
    (parent / vat).mkdir(parents=True, exist_ok=True)
    files = [identity + ".glb", *(f"{vat}/{name}" for name in ("normals.png", "positions.png", "vat.json"))]
    for name in files:
        (parent / name).write_bytes(_read_blob(revision, f"packages/assets-gen/blender/v2/authoring/desktop/{name}"))
    return parent
