"""Fit the original mounted shooting beat to the revised steppe rider's hands."""

import bpy
from mathutils import Quaternion, Vector

from unit_motion import Pose, STRIKE
from units_motion import follow_bowstring, place_hand


def fit_bow_draw(rig, palms):
    pose = Pose(rig)
    pose.clear()
    rig.animation_data.action = bpy.data.actions["attack"]
    jaw = rig.data.bones["Head"].head_local + Vector((-.046, -.056, .019))
    aiming = palms["L"] + Vector((.040, -.085, .077))
    for frame, charge, released in STRIKE:
        lead = min(1, max(0, charge + released))
        left = palms["L"].lerp(aiming, lead)
        right = palms["R"].lerp(jaw, charge)
        right += Vector((-.026, .012, .021)) * max(0, released)
        wrist = place_hand(pose, frame, "L", palms["L"], left)
        place_hand(pose, frame, "R", palms["R"], right)
        cant = Quaternion((0, 1, 0), -.20*lead)
        pose.key("BowGrip", "rotation_euler", frame, (wrist.inverted() @ cant).to_euler("XYZ"))
    pose.ease()
    follow_bowstring(pose, palms, 0, Vector(), STRIKE[-1][0])
    pose.ease()
    pose.clear()
    bpy.context.scene.frame_set(1)
