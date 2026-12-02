"""Skin profiles and in-place motion for the reviewed predator meshes."""

from dataclasses import dataclass
from math import cos, pi, sin, tau

from land_animal_motion import WALK_PHASE, folded_leg, rest_motion
from sheep_motion import eased


def blend(start, end, value):
    return eased((value - start) / (end - start))


def leg_axis(leg, z):
    _, hip, hip_z, knee, knee_z, ankle, ankle_z = leg
    if z < knee_z:
        amount = min(1, max(0, (z - ankle_z) / (knee_z - ankle_z)))
        return ankle + (knee - ankle) * amount
    amount = min(1, (z - knee_z) / (hip_z - knee_z))
    return knee + (hip - knee) * amount


@dataclass(frozen=True)
class Predator:
    SOURCE_WITHERS: float
    SHOULDER_HEIGHT: float
    BONES: dict
    LEGS: dict
    WALK_FRAMES: int
    attack_frames: int
    stride: float
    swing_height: float
    neck_start: float
    neck_end: float
    head_end: float
    ear_base: float
    jaw_top: float
    tail_range: tuple
    forepaw_swipe: bool = False
    tusk_strike: bool = False

    SOURCE_YAW = 0.0
    TRIANGLE_LIMIT = 4500

    @property
    def clips(self):
        return {"idle": 60, "walk": self.WALK_FRAMES, "attack": self.attack_frames, "death": 36}

    def weights(self, x, y, z):
        if self.tail_range:
            tail = blend(*self.tail_range, y) * max(blend(.60, .78, z), blend(.78, .86, y))
            if tail > 0:
                return {"Torso": 1 - tail, "Tail": tail}

        name, leg = min(
            self.LEGS.items(),
            key=lambda pair: (x - pair[1][0]) ** 2 + (y - leg_axis(pair[1], z)) ** 2,
        )
        _, _, hip_z, _, knee_z, _, ankle_z = leg
        distance = abs(y - leg_axis(leg, z))
        along = (1 - blend(hip_z - .21, hip_z + .10, z)) * (1 - blend(.13, .29, distance))
        if along > 0 and (z < .55 or y > self.neck_start - .02):
            paw = 1 - blend(ankle_z - .022, ankle_z + .055, z)
            shin = 1 - blend(knee_z - .072, knee_z + .072, z)
            return {"Torso": 1 - along, name: along * (1 - shin),
                    name + "Shin": along * shin * (1 - paw), name + "Hoof": along * shin * paw}

        axis = y - .30 * (z - .84)
        neck = blend(self.neck_start, self.neck_end, axis)
        head = blend(self.neck_end, self.head_end, axis)
        if head < 1:
            return {"Torso": 1 - neck, "Neck": neck * (1 - head), "Head": neck * head}
        ear_side = "EarL" if x < self.BONES["Head"][0][0] else "EarR"
        ear_x, ear_y, _ = self.BONES[ear_side][0]
        ear = blend(self.ear_base, self.ear_base + .09, z)
        ear *= 1 - blend(.054, .14, abs(x - ear_x))
        ear *= 1 - blend(.08, .19, abs(y - ear_y))
        jaw_y = self.BONES["Jaw"][0][1]
        jaw = blend(jaw_y + .015, jaw_y - .15, y) * blend(self.jaw_top, self.jaw_top - .10, z)
        return {"Head": (1 - ear) * (1 - jaw), ear_side: ear, "Jaw": (1 - ear) * jaw}

    def animate(self, pose, name, t, legs, soles):
        if name == "death":
            self.fall(pose, t, legs, soles)
            return

        phase = tau * t
        if name == "idle":
            rest_motion(pose, phase)
        elif name == "walk":
            pose["Torso"].location.z = -.013 + .009 * sin(2 * phase) ** 2
            pose["Neck"].rotation_euler.x = .043 * sin(2 * phase + .4)
            pose["Head"].rotation_euler.x = -.030 * sin(2 * phase + .4)
            pose["Tail"].rotation_euler.y = .13 * sin(phase)
        else:
            wind_up = blend(0, .28, t) * blend(.50, .32, t)
            strike = blend(.28, .49, t) * blend(.88, .52, t)
            pose["Torso"].location.y = .025 * wind_up - .065 * strike
            pose["Torso"].location.z = -.05 * wind_up - .015 * strike
            pose["Neck"].rotation_euler.x = -.18 * wind_up + .34 * strike
            pose["Head"].rotation_euler.x = -.21 * strike
            pose["Jaw"].rotation_euler.x = -.36 * wind_up - .18 * strike
            if self.forepaw_swipe:
                pose["Torso"].rotation_euler.y = -.11 * wind_up + .10 * strike
                pose["Neck"].rotation_euler.z = -.17 * wind_up + .15 * strike
            if self.tusk_strike:
                pose["Torso"].location.y = .028 * wind_up - .09 * strike
                pose["Neck"].rotation_euler.x = .20 * wind_up - .27 * strike
                pose["Head"].rotation_euler.x = .13 * wind_up - .19 * strike
                pose["Jaw"].rotation_euler.x = -.10 * wind_up - .13 * strike

        torso = pose["Torso"]
        for leg, stance in legs.items():
            stride, lift, tip = 0, 0, 0
            if name == "walk":
                offset = (t + WALK_PHASE[leg]) % 1
                support = .68 if self.forepaw_swipe else .64
                if offset < support:
                    stride = self.stride * (2 * offset / support - 1)
                else:
                    swing = (offset - support) / (1 - support)
                    stride = self.stride * (1 - 2 * eased(swing))
                    lift = self.swing_height * sin(pi * swing) ** 1.35
                    tip = -.15 * sin(tau * swing)
            elif name == "attack" and self.forepaw_swipe and leg == "ForeL":
                stride = .025 * wind_up - .095 * strike
                lift = .08 * wind_up + .125 * strike
                tip = -.26 * strike
            ankle_y, ankle_z = stance[-2:]
            folded_leg(pose, leg, stance, ankle_y + stride - torso.location.y,
                       ankle_z - soles[leg] + lift - torso.location.z, tip)

    def fall(self, pose, t, legs, soles):
        fold = blend(.09, .58, t)
        roll = blend(.26, .82, t)
        pose["Torso"].rotation_euler = (.17 * fold, -1.53 * roll, -.20 * roll)
        pose["Torso"].location.x = (.18 if self.forepaw_swipe else .12) * roll
        pose["Neck"].rotation_euler.x = .38 * fold - .18 * roll
        pose["Head"].rotation_euler.x = -.13 * fold
        pose["Jaw"].rotation_euler.x = -.16 * fold
        for leg, stance in legs.items():
            ankle_y, ankle_z = stance[-2:]
            hip_z = stance[2]
            tuck = (.52 if leg.endswith("L") else .40) * fold
            folded_leg(pose, leg, stance, ankle_y + (.052 if leg.startswith("Fore") else -.067) * fold,
                       ankle_z - soles[leg] + (hip_z - ankle_z) * tuck, -.16 * fold)


PROFILES = {
    "gray_wolf": Predator(
        SOURCE_WITHERS=1.04, SHOULDER_HEIGHT=.58,
        BONES={
            "Torso": ((.015, .04, .77), None),
            "Neck": ((.017, -.31, .82), "Torso"),
            "Head": ((.049, -.650, 1.016), "Neck"),
            "Jaw": ((.063, -.730, .930), "Head"),
            "EarL": ((-.075, -.704, 1.132), "Head"),
            "EarR": ((.145, -.713, 1.131), "Head"),
            "Tail": ((.014, .68, .828), "Torso"),
        },
        LEGS={
            "ForeL": (-.142, -.335, .709, -.288, .480, -.356, .133),
            "ForeR": (.100, -.298, .707, -.196, .480, -.242, .125),
            "HindL": (-.149, .551, .754, .430, .491, .478, .122),
            "HindR": (.090, .602, .751, .565, .459, .716, .127),
        },
        WALK_FRAMES=25, attack_frames=25, stride=.076, swing_height=.057,
        neck_start=-.265, neck_end=-.482, head_end=-.686,
        ear_base=1.13, jaw_top=.948, tail_range=(.688, .895),
    ),
    "brown_bear": Predator(
        SOURCE_WITHERS=1.17, SHOULDER_HEIGHT=.90,
        BONES={
            "Torso": ((.027, .06, .80), None),
            "Neck": ((.004, -.35, .859), "Torso"),
            "Head": ((.006, -.605, .943), "Neck"),
            "Jaw": ((.016, -.725, .818), "Head"),
            "EarL": ((-.123, -.661, 1.036), "Head"),
            "EarR": ((.166, -.693, 1.040), "Head"),
            "Tail": ((.050, .848, .75), "Torso"),
        },
        LEGS={
            "ForeL": (-.215, -.375, .700, -.292, .421, -.350, .147),
            "ForeR": (.220, -.363, .690, -.249, .407, -.319, .132),
            "HindL": (-.151, .573, .684, .487, .440, .597, .152),
            "HindR": (.196, .690, .683, .618, .436, .777, .152),
        },
        WALK_FRAMES=34, attack_frames=34, stride=.095, swing_height=.064,
        neck_start=-.352, neck_end=-.493, head_end=-.654,
        ear_base=1.033, jaw_top=.844, tail_range=(), forepaw_swipe=True,
    ),
    "wild_boar": Predator(
        SOURCE_WITHERS=1.08, SHOULDER_HEIGHT=.71,
        BONES={
            "Torso": ((.012, .072, .748), None),
            "Neck": ((.027, -.342, .698), "Torso"),
            "Head": ((.069, -.561, .722), "Neck"),
            "Jaw": ((.088, -.692, .554), "Head"),
            "EarL": ((-.070, -.528, .940), "Head"),
            "EarR": ((.155, -.552, .938), "Head"),
            "Tail": ((.093, .842, .729), "Torso"),
        },
        LEGS={
            "ForeL": (-.114, -.257, .573, -.231, .380, -.308, .119),
            "ForeR": (.109, -.235, .573, -.151, .378, -.126, .118),
            "HindL": (-.126, .565, .590, .469, .397, .548, .120),
            "HindR": (.069, .678, .591, .703, .377, .826, .113),
        },
        WALK_FRAMES=28, attack_frames=27, stride=.078, swing_height=.052,
        neck_start=-.358, neck_end=-.484, head_end=-.621,
        ear_base=.923, jaw_top=.571, tail_range=(.830, .926), tusk_strike=True,
    ),
}
