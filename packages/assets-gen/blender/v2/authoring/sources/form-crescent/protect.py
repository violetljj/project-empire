"""Retain semantic parts before all four index streams are packed."""

from unittest.mock import patch

import continuity_13 as tiers
import numpy as np
from continuity import CORE
from outlines import targets


def recut(stage, r):
    default = tiers.keys

    def keys(unit, g, p):
        if r.mounted:
            use = default(r, g, p)
            if r.code == "Rih":
                use["Bridle • Sun curb"] = np.char.startswith(g, "Bridle • Sun curb")
            return use
        if r.node in ("Friar", "Regent"):
            return default(r, g, p)
        if r.node == "Order":
            return {
                **{tag: np.char.startswith(g, tag) for tag in CORE["Yao"]},
                **{
                    "hand_" + side: (g == "M.Body")
                    & (p[:, 2] < 1.464)
                    & (p[:, 0] * s > 0)
                    for s, side in ((-1, "r"), (1, "l"))
                },
            }
        labels = targets(stage, r.node)
        if r.node == "Levy":
            labels[np.char.startswith(g, "Forearm • Zellij")] = "targe"
        cosmetic = {"", "cheeks", "inlays", "tendons", "tooth"}
        return {
            str(name): labels == name
            for name in np.unique(labels)
            if name not in cosmetic
        }

    with patch.object(tiers, "keys", keys):
        tiers.recut(stage, r)
