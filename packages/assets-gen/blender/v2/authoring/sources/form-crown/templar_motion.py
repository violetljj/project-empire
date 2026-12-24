"""The Grand Master uses the same saddle and fetlock anchors as the Knight.
Only the rider's upper stations change. Keep those local to this rig so
both mounted units can be generated in the same interpreter, in either order.
"""

import importlib.util

import canter
import canter_rider
import numpy as np
from motion_math import V, smooth, unit
from templar_fit import RISE

seconds = {"Paladin": canter.seconds["Knight"].copy()}


def rider_module():
    spec = importlib.util.spec_from_file_location("paladin_rider", canter_rider.__file__)
    knight = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(knight)
    rise = V([0.0, 0.0, RISE])
    knight.GRIP += rise
    knight.REIN += rise
    knight.NECK += rise
    for limb in knight.ARMS.values():
        limb += rise
    return knight


rider = rider_module()


def cape(a, groups):
    # Free the lower train from the cuirass, not the shoulders. The outer
    # braid and cross are separate islands but use the same rest-space field.
    fabric = np.isin(groups, ["Chest | Vesper", "Chest | Vesper cross", "Chest | Alb lining"])
    p = a.p[fabric]
    x, y, _ = p.T
    length = smooth(0.131, 1.017, y)
    lag = length[:, None] * 0.81
    a.u[fabric] += lag * (a.back(p) - a.u[fabric])
    a.v[fabric] += lag * (a.n[fabric] @ a.back.r.T - a.v[fabric])
    wind = a.fast + 0.42 * a.walk + 0.76 * a.hit
    ripple = np.sin(2 * a.wave - 7.2 * y + 4.6 * x)
    a.u[fabric, 0] += length * (0.012 + 0.024 * wind) * np.sin(a.wave - 6.2 * y)
    a.u[fabric, 1] += length * (0.047 * wind + 0.017 * ripple)
    a.u[fabric, 2] += length * (0.091 * wind + (0.013 + 0.017 * wind) * ripple)


def pose(p, n, groups, role, clip, t):
    duration = seconds[role][clip]
    if t >= 1 and clip not in ("death", "recoil"):
        t = 0.0
    a = canter.Canter(p, n, groups, clip, t)
    a.travel = duration * 2 * (2.60 if a.charge else 2.64)
    a.apply(slice(None), a.back)
    a.horse()
    canter.canter_legs.skin(a)
    a.cloth()
    rider.rider(a)
    cape(a, groups)
    if a.death:
        a.drop()
    return a.u, unit(a.v)
