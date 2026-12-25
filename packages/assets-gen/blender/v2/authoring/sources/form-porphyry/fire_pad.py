"""Match the gun stock and the right shoulder. Existing reload, lock and two-bone reach stay intact."""

from math import cos, pi, sin

import gunner_motion
import numpy as np
from gunner_stations import GRIP, REST
from motion_math import smooth


class Firelock(gunner_motion.Gunner):
    def carriage(self):
        if not self.attack:
            return super().carriage()
        pad = np.concatenate([self.g["torso"], self.g["neck"]])
        raw = self.u[pad].copy()
        super().carriage()
        # The long gun of this shorter man seats along his right collar, not under his chin.
        displacement = self.aim * np.array([-0.05, 0.035, -0.032])
        self.u[self.g["prop_r"]] += displacement
        self.gun.d += displacement
        self.right.d += displacement
        axis = self.gun.r @ REST
        x, y, z = ((raw - self.gun(GRIP)) @ axis).T
        pressure = (
            smooth(0.15, 0.061, abs(x - 0.052))
            * smooth(0.15, 0.064, abs(z - 0.095))
            * smooth(0.066, 0.115, y)
        )
        self.u[pad] = (
            raw
            + self.ready
            * np.maximum(0.171 - y, 0)[:, None]
            * pressure[:, None]
            * axis[:, 1]
        )


def dress():
    import bpy
    import workshop as w
    from mathutils import Vector as V
    from regalia import Forge, angles, seq

    # Flatten the right pauldron's forward flange; keep the metal over the deltoid.
    for obj in list(bpy.data.objects):
        if obj.name.startswith("Chest | Daystar"):
            bpy.data.objects.remove(obj, do_unlink=True)
        elif obj.name.startswith("Upper arm | Scales"):
            center = sum((v.co for v in obj.data.vertices), V()) / len(
                obj.data.vertices
            )
            if center.x < 0:
                for v in obj.data.vertices:
                    v.co = center + (v.co - center) * 0.935 + V((0, 0.043, 0.014))
                obj.data.update()
    w.medallion(
        "Chest | Daystar",
        "spine_03",
        V((0.093, -0.162, 1.319)),
        V((0.47, -0.88, 0)).normalized(),
        0.045,
    )
    f = Forge()

    def surface(t, a):
        radius = 0.002 + 0.079 * sin(t * pi) ** 0.4
        return V(
            (
                -0.068 + radius * sin(a) - 0.043 * (1 - t),
                -0.154 - radius * cos(a) + 0.017 * (1 - t),
                1.342 + 0.127 * t,
            )
        )

    rows = [[surface(t, a) for a in angles(50)] for t in seq(34)]
    f.panel(rows, w.leather)
    for j in [2, 4, 29, 31]:
        f.pipe(rows[j], 0.003, w.ochre, True)
    for i in [6, 44]:
        f.pipe([row[i] for row in rows[3:30]], 0.002, w.brass)
    w.done(f, "Chest | buff jerkin", "spine_03", 0.003)
