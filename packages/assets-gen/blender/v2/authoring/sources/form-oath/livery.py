"""Bake the visible fabrics, plate, skin, horse hair and seat-coloured cloth."""

import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "form-guard"))
from transfer import transfer
from finish import finish
from ranks import ranks


def uniform(name, mats, indices):
    return np.array(
        [m[0].endswith(("Woad", "Field blue", "Enamel", "Fuller's blue", "Washed indigo")) for m in mats]
    )[indices]


def treatment(files, srcid, paint, q, normal, high, tint, applique, ambient, role):
    finish(
        files,
        srcid,
        paint,
        q,
        normal,
        high,
        tint,
        applique,
        ambient,
        "Spear" if role == "Warden" else role,
    )
    for i, (name, _, _) in enumerate(files):
        ix = srcid == i
        # Darker ground with offset gilt piping on the kite. Work in the
        # shield's own coordinates so the motif survives a raised guard.
        x, y, z = q[ix].T
        if "gesso" in name:
            t = np.clip((z - 0.018) / 1.36, 0, 1)
            u = abs(x - 0.38875 - 0.097 * (1 - t)) / (
                0.294 * (1 - 0.38 * (1 - t) ** 2 - 0.59 * (1 - t) ** 5)
            )
            paint[ix, :3] *= np.where((u < 0.79) & (z > 0.38), 0.87, 0.46)[:, None]
            paint[ix, 3] = 0.39
            paint[ix, 4] = 0.25
        if "Barding" in name:
            local = paint[ix]
            h = z - 0.064 * np.cos(18 * y)
            stripe = (h < 0.84) | (np.abs(h - 0.88) < 0.012)
            local[stripe & tint[ix], :3] *= 0.35
            paint[ix] = local
        if "mantle" in name:
            local = paint[ix]
            local[(np.mod(z - 0.28 * x + 0.16 * y, 0.078) < 0.014) & tint[ix], :3] *= 0.45
            paint[ix] = local
        if "Anatomy" in name:
            x, y, z = q[ix].T
            # Dark points, with a soft transition above each cannon.
            point = np.clip((z - 0.46) * 2.6, 0.08, 1.0)
            paint[ix, :3] *= (point * (0.90 + 0.1 * np.sin(22 * y + 16 * z)))[:, None]
        elif "Diamond gambeson" in name:
            paint[ix, :3] *= [0.77, 0.71, 0.64]
        elif "walnut beard" in name:
            paint[ix, :3] = np.minimum(paint[ix, :3], [0.065, 0.032, 0.017])
        elif "Copper curls" in name:
            paint[ix, :3] *= 0.52


def tailor(data, labels, budgets):
    groups = data["groups"]
    for name in np.unique(groups):
        if name.startswith(("Lance", "Sword", "Bridle", "Stirrups")) or "prop_r" in name:
            labels[groups == name] = "weapon"
        if name.startswith(("Panache", "Gauntlet")) or "Copper curls" in name:
            labels[groups == name] = "groom"
        if name.startswith("Panache"):
            labels[groups == name] = "plume"
        if name.startswith("Escutcheon"):
            labels[groups == name] = "shield"
    labels[data["fixed"]] = "heraldry"
    mounted = "Destrier • Anatomy & coat" in groups
    budgets.update(
        weapon=[1900, 930, 480] if mounted else [750, 310, 168],
        shield=[1450, 660, 300],
        plume=[590, 270, 104],
        body=[15500, 6800, 3300] if mounted else [11200, 4100, 1880],
        groom=[950, 248, 110],
        heraldry=[720, 460, 280],
    )


def shield_outline(folder, asset):
    # The rear cross is made of separate cloth patches. From raking angles
    # the area pass can keep two arms of it, and discard the other two.
    # Use the original heraldry budget on both sides of the surcoat.
    import outline
    from unittest.mock import patch

    with np.load(folder / "Warden.npz") as cage, np.load(folder / "WardenRanks.npz") as ranks:
        fixed = cage["fixed"]
        levels = [ranks["lod2"], ranks["lod3"]]
        source = cage["f"]
    cut = outline.cut

    def keep(pos, normal, uv, faces, target, far, metrics, saddle, cuffs):
        assert np.array_equal(source, faces)
        reduced = cut(pos, normal, uv, faces, target, far, metrics, saddle, cuffs).reshape(-1, 3)
        original = levels[int(far)].reshape(-1, 3)
        assert (fixed[original] == fixed[original[:, :1]]).all()
        base = reduced[~fixed[reduced[:, 0]]]
        crosses = original[fixed[original[:, 0]]]
        assert len(crosses)
        return np.vstack((base, crosses)).astype("<u2").ravel()

    with patch.object(outline, "cut", keep):
        outline.refresh(folder / "issued", asset)


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    if sys.argv[2] == "--shield":
        shield_outline(folder, sys.argv[3])
        sys.exit(0)
    for role in (arg for arg in sys.argv[2:] if arg != "--indices"):
        ranks(folder, role, tailor=tailor)
        if "--indices" not in sys.argv:
            transfer(folder, role, uniform=uniform, treatment=treatment)
