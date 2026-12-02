"""Author on the imported bind rig and append tracks to its original GLB."""

from dataclasses import dataclass
from math import ceil, radians, sqrt
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1] / "vat"), str(HERE.parent)]

from glb_source import BlenderSource, annotate_glb, gltf_to_blender
from single_mesh import Glb
from villagers.motion import _place_end, _target_rotation


AUTHOR_FPS = 60
GLTF_TO_BLENDER = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
BLENDER_TO_GLTF = GLTF_TO_BLENDER.transposed()
FORWARD = Vector((0, -1, 0))
SIDE = Vector((1, 0, 0))
UP = Vector((0, 0, 1))


def quaternion(xyzw):
    x, y, z, w = xyzw
    return Quaternion((w, x, y, z)).normalized()


def xyzw(value):
    return (value.x, value.y, value.z, value.w)


def node_matrices(doc, channels=None):
    channels = channels or {}
    worlds, parents = {}, {}

    def visit(index, parent):
        node = doc["nodes"][index]
        values = channels.get(index, {})
        local = (Matrix(np.array(node["matrix"]).reshape(4, 4).T) if "matrix" in node else
                 Matrix.LocRotScale(Vector(values.get("translation", node.get("translation", (0, 0, 0)))),
                                    quaternion(values.get("rotation", node.get("rotation", (0, 0, 0, 1)))),
                                    Vector(values.get("scale", node.get("scale", (1, 1, 1))))))
        parents[index] = parent
        worlds[index] = worlds[parent] @ local if parent is not None else local
        for child in node.get("children", []):
            visit(child, index)

    for root in doc["scenes"][doc.get("scene", 0)]["nodes"]:
        visit(root, None)
    return worlds, parents


def source_keys(glb, animation, seconds):
    action = next(action for action in glb.document["animations"] if action["name"] == animation)
    values = {}
    for channel in action["channels"]:
        sampler = action["samplers"][channel["sampler"]]
        target = channel["target"]
        keys = glb.array(sampler["input"]).ravel()
        vectors = glb.array(sampler["output"])
        name = target["path"]
        i = int(np.searchsorted(keys, seconds, side="right"))
        if i == 0 or i == len(keys) or sampler.get("interpolation") == "STEP":
            value = vectors[max(0, i - 1)]
        else:
            if sampler.get("interpolation", "LINEAR") != "LINEAR":
                raise ValueError(f"Unsupported pose source interpolation in {animation}")
            k = (seconds - keys[i - 1]) / (keys[i] - keys[i - 1])
            left, right = vectors[i - 1:i + 1]
            if name == "rotation":
                value = xyzw(quaternion(left).slerp(quaternion(right), k))
            else:
                value = left + k * (right - left)
        values.setdefault(target["node"], {})[name] = value
    return values


def retain_streams(glb):
    """Only append accessors. Existing model, material, skin and clip indices stay stable."""
    glb.document["bufferViews"] = list(glb.source_views)
    glb.document["accessors"] = list(glb.source_accessors)
    glb.binary = bytearray(glb.source_binary[:glb.document["buffers"][0]["byteLength"]])


def skinned_points(glb, bone_name):
    """Find reference vertices whose skin binding belongs to the named joint."""
    nodes = glb.document["nodes"]
    joints = glb.document["skins"][0]["joints"]
    joint = next(i for i, index in enumerate(joints) if nodes[index]["name"] == bone_name)
    groups = []
    for mesh in glb.document["meshes"]:
        for part in mesh["primitives"]:
            attrs = part["attributes"]
            ids = glb.array(attrs["JOINTS_0"])
            weights = glb.array(attrs["WEIGHTS_0"])
            dominant = weights.argmax(axis=1)
            row = np.arange(len(ids))
            own = (ids[row, dominant] == joint) & (weights[row, dominant] > .8)
            xyz = glb.array(attrs["POSITION"])
            groups.append(gltf_to_blender(xyz[own]))
    points = np.unique(np.concatenate(groups), axis=0)
    if not len(points):
        raise ValueError(f"No geometry bound to {bone_name}")
    return points


@dataclass
class Weapon:
    bone: str
    grip: Vector
    axis: Vector
    tip: Vector


def weapon_axis(glb):
    doc = glb.document
    worlds, _ = node_matrices(doc)
    palette = {doc["nodes"][i]["name"]: i for i in doc["skins"][0]["joints"]}
    bone = "Hand.R" if "Hand.R" in palette else "Fore.R"
    origin = np.asarray((GLTF_TO_BLENDER @ worlds[palette[bone]]).translation)
    points = skinned_points(glb, bone)
    candidates = points[points[:, 2] > origin[2] + .16]
    if len(candidates) < 3:
        raise ValueError(f"Could not find a raised weapon on {bone}")
    # The highest blade point is outside the fist, apron and flag bindings.
    tip = candidates[candidates[:, 2].argmax()]
    direction = tip - origin
    direction = direction / np.linalg.norm(direction)
    local = points - origin
    projection = local @ direction
    close = np.linalg.norm(local - projection[:, None] * direction, axis=1) < .042
    shaft = points[close]
    center = shaft.mean(axis=0)
    axis = np.linalg.svd(shaft - center, full_matrices=False)[2][0]
    if np.dot(axis, direction) < 0:
        axis = -axis
    grip = center + axis * np.dot(origin - center, axis)
    end = grip + axis * max((shaft - grip) @ axis)
    return Weapon(bone, Vector(grip), Vector(axis), Vector(end))


class RegimentRig:
    def __init__(self, source, reference, scratch):
        self.glb = Glb(source)
        marked = scratch / "pose-input.glb"
        count, self.durations, _, _ = annotate_glb(source, marked)
        self.source = BlenderSource(marked, count, AUTHOR_FPS)
        self.armature, = (obj for obj in self.source.scene.objects if obj.type == "ARMATURE")
        self.bones = self.armature.pose.bones
        self.world = self.armature.matrix_world.copy()
        self.to_rig = self.world.inverted()
        self.weapon = weapon_axis(reference)
        self.joints = self.glb.document["skins"][0]["joints"]
        self.names = {i: self.glb.document["nodes"][i]["name"] for i in self.joints}
        self.static, self.parents = node_matrices(self.glb.document)
        self.base("idle", 0)
        reference_worlds, _ = node_matrices(self.glb.document, source_keys(self.glb, "idle", 0))
        self.axes = {i: (self.world @ self.bones[name].matrix).inverted() @ GLTF_TO_BLENDER @ reference_worlds[i]
                     for i, name in self.names.items()}
        self.idle_keys = source_keys(self.glb, "idle", 0)
        self.bone_rest = {bone.name: (self.world @ bone.bone.matrix_local).copy() for bone in self.bones}

    def update(self):
        bpy.context.view_layer.update()

    def base(self, clip, seconds):
        self.source.select_clip(clip)
        t = float(seconds) * AUTHOR_FPS
        frame = int(t)
        self.source.scene.frame_set(frame, subframe=t - frame)
        self.update()

    def pose(self):
        return {bone.name: bone.matrix_basis.copy() for bone in self.bones}

    def blend(self, other, weight):
        for name, old in other.items():
            bone = self.bones[name]
            loc, rot, scale = bone.matrix_basis.decompose()
            start, turn, size = old.decompose()
            bone.matrix_basis = Matrix.LocRotScale(loc.lerp(start, weight), rot.slerp(turn, weight), scale.lerp(size, weight))
        self.update()

    def matrix(self, name):
        return self.world @ self.bones[name].matrix

    def point(self, name, rest_point):
        return self.matrix(name) @ self.bone_rest[name].inverted() @ rest_point

    def turn(self, name, degrees, axis=SIDE):
        self.rotate(name, Quaternion(axis, radians(degrees)))

    def rotate(self, name, delta, pivot=None):
        old = self.matrix(name)
        center = old.translation if pivot is None else pivot
        turn = Matrix.Translation(center) @ delta.to_matrix().to_4x4() @ Matrix.Translation(-center)
        self.bones[name].matrix = self.to_rig @ turn @ old
        self.update()

    def shift(self, name, movement):
        self.bones[name].matrix = self.to_rig @ Matrix.Translation(movement) @ self.matrix(name)
        self.update()

    def at(self, name):
        return self.matrix(name).translation

    def place(self, names, target, pole, rotation=None):
        limb = tuple(self.bones[name] for name in names)
        end = self.to_rig.to_quaternion() @ rotation if rotation is not None else None
        _place_end(limb, self.to_rig @ target, pole=self.to_rig.to_3x3() @ pole, end_rotation=end)
        self.update()

    def aim_weapon(self, aim, target=None):
        weapon = self.weapon
        previous = self.matrix(weapon.bone)
        turn = self.weapon_direction().rotation_difference(aim.normalized())
        axis = turn @ previous.to_quaternion()
        if target is not None and weapon.bone == "Hand.R":
            offset = self.bone_rest[weapon.bone].inverted() @ weapon.grip
            self.place(("Arm.R", "Fore.R", "Hand.R"), target - axis @ offset,
                       Vector((-.65, .45, -.30)), axis)
        else:
            self.rotate(weapon.bone, turn)
        return self.point(weapon.bone, weapon.grip)

    def weapon_direction(self):
        weapon = self.weapon
        motion = self.matrix(weapon.bone).to_quaternion() @ self.bone_rest[weapon.bone].to_quaternion().inverted()
        return motion @ weapon.axis

    def ground_sample(self, name):
        points = skinned_points(self.glb, name)
        low = points[:, 2].min()
        return Vector(points[points[:, 2] <= low + .008].mean(axis=0))

    def place_hoof(self, name, bind_tip, target, weight):
        start, end = self.bones[name], self.bones[name + ".lower"]
        upper = end.head - start.head
        lower = self.to_rig @ self.point(end.name, bind_tip) - end.head
        toward = self.to_rig @ target - start.head
        a, b = upper.length, lower.length
        direction = toward.normalized()
        length = min(a + b - .0002, max(abs(a - b) + .0002, toward.length))
        reach = (a*a + length*length - b*b) / (2*length)
        pole = self.to_rig.to_3x3() @ (-FORWARD)
        bend = (pole - direction * pole.dot(direction)).normalized()
        raised = direction * reach + bend * sqrt(max(0, a*a - reach*reach))
        lower_target = direction * length - raised
        old_hinge, old_cannon = start.matrix.to_quaternion(), end.matrix.to_quaternion()
        hinge = old_hinge.slerp(upper.rotation_difference(raised) @ old_hinge, weight)
        cannon = old_cannon.slerp(lower.rotation_difference(lower_target) @ old_cannon, weight)
        _target_rotation(start, start.parent.matrix.to_quaternion(), hinge)
        _target_rotation(end, hinge, cannon)
        self.update()

    def transforms(self):
        worlds = {i: BLENDER_TO_GLTF @ self.matrix(name) @ self.axes[i] for i, name in self.names.items()}
        rows = {}
        for i in self.joints:
            parent = self.parents[i]
            parent_world = worlds.get(parent, self.static.get(parent, Matrix.Identity(4)))
            loc, rot, scale = (parent_world.inverted() @ worlds[i]).decompose()
            rows[i] = {"translation": tuple(loc), "rotation": xyzw(rot), "scale": tuple(scale)}
        return rows

    def verify_import(self):
        actual = self.transforms()
        worlds, _ = node_matrices(self.glb.document, actual)
        desired, _ = node_matrices(self.glb.document, self.idle_keys)
        if max((worlds[i].translation - desired[i].translation).length for i in self.joints) > .00002:
            raise ValueError("Authored Blender rig did not round-trip to the original node basis")


def append_action(glb, name, duration, frames):
    step_count = max(1, ceil(duration * AUTHOR_FPS - 1e-5))
    ticks = np.linspace(0, duration, step_count + 1, dtype="<f4")
    samples = list(frames(ticks))
    if len(samples) != len(ticks):
        raise ValueError(f"Incomplete frame list for {name}")
    clock = glb.accessor(ticks.reshape(-1, 1), 5126, "SCALAR", bounds=True)
    del glb.document["bufferViews"][glb.document["accessors"][clock]["bufferView"]]["target"]
    action = {"name": name, "samplers": [], "channels": []}
    # Write constant channels too. Blender otherwise keeps the previous action's
    # unkeyed joint values when the baker switches directly between imported clips.
    for joint in samples[0]:
        for kind in ("translation", "rotation", "scale"):
            values = np.asarray([frame[joint][kind] for frame in samples], dtype="<f4")
            if kind == "rotation":
                for i in range(1, len(values)):
                    if np.dot(values[i], values[i - 1]) < 0:
                        values[i] *= -1
            data = glb.accessor(values, 5126, f"VEC{values.shape[1]}")
            del glb.document["bufferViews"][glb.document["accessors"][data]["bufferView"]]["target"]
            action["channels"].append({"sampler": len(action["samplers"]), "target": {"node": joint, "path": kind}})
            action["samplers"].append({"input": clock, "output": data, "interpolation": "LINEAR"})
    if not action["channels"]:
        raise ValueError(f"{name} contains no animated channels")
    glb.document["animations"].append(action)
