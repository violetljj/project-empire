"""Heavier guns are shouldered earlier; brace through the report, roll and re-prime."""


def program(tag, motion):
    import numpy as np

    base = motion.Gunner
    heavy = tag == "Crucible"
    # Map the standard pulses themselves, not the final wrist target: hips, spine,
    # barrel, cheek and both hands must all see the same phase of the reload.
    phases = {
        (0.047, 0.373, 0.588, 0.774): (0.02, 0.31, 0.611, 0.797)
        if heavy
        else (0.095, 0.397, 0.573, 0.763),
        (0.703, 0.818, 0.85, 0.927): (0.719, 0.793, 0.867, 0.923)
        if heavy
        else (0.698, 0.788, 0.827, 0.923),
    }
    if heavy:
        phases[(0.658, 0.737, 0.918, 0.99)] = (0.664, 0.733, 0.916, 0.983)
    gains = {
        (0.56, 0.604, 0.619, 0.715): 0.797 if heavy else 1.067,
        (0.61, 0.758, 0.85, 1): 0.793 if heavy else 1.06,
    }

    class Firewatch(base):
        def core(self):
            super().core()
            if self.attack:
                self.head.d += self.aim * np.array([-0.033, 0.024, -0.024])

        def carriage(self):
            super().carriage()
            if self.attack:
                # Lift both palm stations as one rigid firearm before solving the elbows.
                step = self.aim * np.array([0.030, 0.007, 0.054])
                self.gun.d += step
                if self.right is not self.gun:
                    self.right.d += step
                self.u[self.g["prop_r"]] += step

        def arm(self, s, side):
            if s > 0 or not self.attack:
                return super().arm(s, side)
            from gunner_stations import GRIP
            from motion_math import Bone, V, chain, unit

            a, b, c = limb = self.limbs["r"]
            start = self.chest(a)
            end = self.right(c)
            axis = unit(end - start)

            # Shoulder the gun with the elbow out. Pull the IK pole toward the
            # extension of the metacarpal plane, keeping elbow flexion anatomical.
            def project(radial):
                return unit(radial - axis * (radial @ axis))

            guide = project(self.chest.r @ V([-1.29, 0.036, -1.0]) + V([0.44, 0, 0.223]) * self.aim)
            target = project(end - self.right(GRIP))
            weight = 0.61 * self.aim
            pole = unit((1 - weight) * guide + weight * target)
            assert np.linalg.norm(end - start) < np.linalg.norm(a - b) + np.linalg.norm(b - c)
            upper, fore = chain(limb, start, end, pole, self.chest.r)
            self.transform(self.g["upperarm_r"], upper)
            self.transform(self.g["forearm_r"], fore)
            u, _, v = np.linalg.svd(0.59 * self.chest.r + 0.41 * upper.r)
            self.transform(self.g["pauldron_r"], Bone(a, start, u @ v))

        def pulse(self, a, b, c, d):
            key = (a, b, c, d)
            return super().pulse(*phases.get(key, key)) * gains.get(key, 1)

    motion.Gunner = Firewatch
    return motion
