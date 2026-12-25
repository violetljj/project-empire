"""Actual VAT sampled at all 269 authored frames. Check action-dependent leading edge and freedom."""

import json

import numpy as np
import scrutiny
from cavalier_motion import GRIP, SHAFT, SPAN
from contacts import transfer
from scipy.spatial import cKDTree

norm = np.linalg.norm


def normalize(q):
    return q / np.maximum(1e-9, norm(q, axis=1)[:, None])


def audit(stage, r):
    p, g, q, clips, _faces = scrutiny.sample(stage, r)

    def part(*keys):
        return np.isin(g, [n for n in np.unique(g) if n.startswith(keys)])

    live = np.ones(len(q), bool)
    live[clips["death"]] = False
    report = {}

    def witness(label, m, n, frames=live):
        # A sampled vertex distance is a witness, not a claim of triangle separation.
        indices = np.flatnonzero(frames)
        first = np.flatnonzero(m)
        second = np.flatnonzero(n)
        assert len(first) and len(second), (label, len(first), len(second))
        values = np.array(
            [cKDTree(q[i, second]).query(q[i, first])[0].min() for i in indices]
        )
        report[label] = {
            "mm": round(float(values.min() * 1000), 3),
            "frame": int(indices[values.argmin()]),
        }

    witness("weaponSkull", part("Lance"), part("Armet", "Panache"))
    witness("weaponMount", part("Lance"), part("Destrier"))
    witness("heelCloth", part("Sabatons"), part("Barding", "Saddle • Silk"))
    witness("heelTread", part("Sabatons"), part("Stirrups") & (p[:, 2] < 0.94))
    if r.code in ("Aetos", "Tagma", "Brontes"):
        # Two independent paths on opposite sides of the horse. Measure each
        # against the ring and the knot, including the moving and falling clips.
        lead = part("Bridle • Lead")
        links = {}
        for name in np.unique(g[lead]):
            points = q[:, g == name]
            for title, target in [
                ("knot", "Bridle • Hand"),
                ("bit", "Bridle • Sun curb"),
            ]:
                d = (
                    np.array(
                        [
                            cKDTree(ref).query(wire)[0].min()
                            for ref, wire in zip(
                                q[:, part(target)], points, strict=True
                            )
                        ]
                    )
                    * 1000
                )
                links[str(name) + " / " + title] = [
                    round(float(d.min()), 2),
                    round(float(d.max()), 2),
                ]
        from neck import sample

        report["endpointsMm"] = links
        report["leadMargin"] = sample(
            p, q, _faces[0], part("Destrier • Anatomy"), lead, live
        )
        print("REINS", links, flush=True)
        assert len(links) == 4 and max(row[1] for row in links.values()) < 20, links
    attack = q[clips["attack"]]
    if r.tool == "sabre":
        blade = part("Lance • shaft blade")
        origin = GRIP + 0.845 * SHAFT

        def locate(v):
            return transfer(p[blade], attack[:, blade], v)

        centre = locate(origin)
        edge = normalize(locate(origin - SPAN) - centre)
        axis = normalize(locate(origin + SHAFT) - centre)
        delta = np.gradient(centre, axis=0)
        velocity = normalize(delta - axis * (axis * delta).sum(1)[:, None])
        lead = (velocity * edge).sum(1)[21:27]
        report["edgeCosines"] = lead.round(4).tolist()
        assert lead.min() > 0.83, lead
    elif r.tool == "gun":
        from mounted_shot import AXIS

        barrel = part("Lance • shaft Dragon")
        axis = normalize(
            transfer(p[barrel], attack[:, barrel], GRIP + AXIS)
            - transfer(p[barrel], attack[:, barrel], GRIP)
        )
        report["fire"] = axis[23].round(4).tolist()
        assert axis[23, 1] < -0.96
    elif r.tool == "bow":
        witness("stringSkull", part("Lance • shaft Cord"), part("Armet", "Panache"))
        witness("arrowSkull", part("Lance • shaft Dart"), part("Armet", "Panache"))
    else:
        charge = q[clips["charge"]]
        y = charge[:, part("Destrier"), 1].min(1) - charge[
            :, part("Lance • shaft spearhead"), 1
        ].min(1)
        report["charge_clear_frames"] = int((y > 0).sum())
        report["min_projection_mm"] = round(float(y.min() * 1000), 2)
        assert y.min() > 0, y
    if r.mount == "camel":
        foot = part("Destrier • Hooves")
        for s in [-1, 1]:
            for key, sl in clips.items():
                if key not in ("walk", "run", "charge"):
                    continue
                contact = []
                for front in [False, True]:
                    use = foot & (s * p[:, 0] > 0) & ((p[:, 1] < 0) == front)
                    z = q[sl][:, use, 2].min(1)
                    contact.append(np.flatnonzero(z < 0.018).tolist())
                report[f"contact/{s}/{key}"] = contact
                assert all(contact)
    print("WITNESS", report, flush=True)
    (stage / "Clearance.json").write_text(json.dumps(report, indent=2))
