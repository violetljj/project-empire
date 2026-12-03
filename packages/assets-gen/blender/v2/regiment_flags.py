"""Fit the existing Steppe colours and standard to the missing regiment bearers."""

from copy import deepcopy

from mathutils import Matrix, Vector
import numpy as np

from glb_source import blender_to_gltf, gltf_to_blender
from regiment_rig import GLTF_TO_BLENDER, node_matrices, retain_streams, weapon_axis
from single_mesh import Glb


STEPPE_SPEAR = "v2_standard_bearer_spearman_steppe_nomad"
STEPPE_RIDER = "v2_standard_bearer_heavy_cavalry_steppe_nomad"
CLOTH = "MAT_TEAM_COLOR"
DECAL = "MAT_HERALDRY_STEPPE_NOMAD"


def joint_names(glb):
    doc = glb.document
    return [doc["nodes"][i]["name"] for i in doc["skins"][0]["joints"]]


def parts(glb):
    return glb.document["meshes"][0]["primitives"]


def region(part):
    return part.get("extras", {}).get("empireRegion")


def palette_material(source, target, name):
    original, output = source.document, target.document
    source_mat = next(mat for mat in original["materials"] if mat["name"] == name)
    material = deepcopy(source_mat)
    moved_images, moved_textures = {}, {}

    def mapped_texture(index):
        if index in moved_textures:
            return moved_textures[index]
        texture = deepcopy(original["textures"][index])
        image_idx = texture["source"]
        if image_idx not in moved_images:
            image = deepcopy(original["images"][image_idx])
            image["bufferView"] = target.append(source.view(image["bufferView"]))
            moved_images[image_idx] = len(output["images"])
            output["images"].append(image)
        texture["source"] = moved_images[image_idx]
        if "sampler" in texture:
            sampler = original["samplers"][texture["sampler"]]
            if sampler not in output["samplers"]:
                output["samplers"].append(sampler)
            texture["sampler"] = output["samplers"].index(sampler)
        moved_textures[index] = len(output["textures"])
        output["textures"].append(texture)
        return moved_textures[index]

    def remap(fields):
        for key, value in fields.items():
            if not isinstance(value, dict):
                continue
            if key.endswith("Texture") and "index" in value:
                value["index"] = mapped_texture(value["index"])
            else:
                remap(value)

    remap(material)
    extensions = material.get("extensions", {})
    if extensions:
        output["extensionsUsed"] = sorted(set(output.get("extensionsUsed", ())) | extensions.keys())
    index = len(output["materials"])
    output["materials"].append(material)
    return index


def copy_primitive(source, part, target, *, faces=None, fit=None, rigid=None, material=None):
    old = part["attributes"]
    rows = source.array(part["indices"]).reshape(-1, 3) if faces is None else faces
    used, indices = np.unique(rows, return_inverse=True)
    attributes = {}
    for name, index in old.items():
        acc = source.source_accessors[index]
        values = source.array(index)[used].copy()
        kind = acc["componentType"]
        if fit is not None and name == "POSITION":
            rotation, start, end, scale = fit
            xyz = (gltf_to_blender(values) - start) * scale
            values[:] = blender_to_gltf(xyz @ rotation.T + end)
        elif fit is not None and name in ("NORMAL", "TANGENT"):
            values[:, :3] = blender_to_gltf(gltf_to_blender(values[:, :3]) @ fit[0].T)
        elif rigid is not None and name == "JOINTS_0":
            values.fill(0)
            values[:, 0] = rigid
        elif rigid is not None and name == "WEIGHTS_0":
            values.fill(0)
            values[:, 0] = 1
        attributes[name] = target.accessor(values, kind, acc["type"], bounds=name == "POSITION")
    indices = indices.reshape(-1, 1).astype("<u2")
    return {**part, "attributes": attributes,
            "indices": target.accessor(indices, 5123, "SCALAR", bounds=True, index=True),
            "material": part["material"] if material is None else material}


def bind_point(glb, name):
    doc = glb.document
    worlds, _ = node_matrices(doc)
    index = next(i for i in doc["skins"][0]["joints"] if doc["nodes"][i]["name"] == name)
    return GLTF_TO_BLENDER @ worlds[index]


def replace_pennant(target, joint):
    kept = []
    for part in parts(target):
        if region(part) == "SquadFlag":
            continue
        if region(part) == "HeraldryDecals":
            attrs = part["attributes"]
            weights = target.array(attrs["WEIGHTS_0"])
            dominant = target.array(attrs["JOINTS_0"])[np.arange(len(weights)), weights.argmax(axis=1)]
            faces = target.array(part["indices"]).reshape(-1, 3)
            faces = faces[~(dominant[faces] == joint).all(axis=1)]
            if len(faces):
                kept.append(copy_primitive(target, part, target, faces=faces))
        else:
            kept.append(part)
    return kept


def build_standard(identity, references, destination):
    def load(name):
        return Glb(references / (name + ".glb"))

    colour = load("v2_standard_bearer_light_cavalry_steppe_nomad")
    if identity == STEPPE_SPEAR:
        target = load("v2_spearman_steppe_nomad")
        donor = load("v2_standard_bearer_spearman_west_europe")
        src_axis, dst_axis = weapon_axis(donor), weapon_axis(target)
        joint = joint_names(target).index("Hand.R")
        bands = next(part for part in parts(donor) if region(part) == "HoistBindings")
        points = gltf_to_blender(donor.array(bands["attributes"]["POSITION"]))
        top = max((points - np.asarray(src_axis.grip)) @ np.asarray(src_axis.axis))
        anchor = src_axis.grip + src_axis.axis * (top - .01)
        shaft = dst_axis.tip - dst_axis.axis * .098
        transform = (np.asarray(src_axis.axis.rotation_difference(dst_axis.axis).to_matrix()),
                     np.asarray(anchor), np.asarray(shaft), .82)
        accessory_regions = {"FlagDecals", "SquadFlag", "HoistBindings"}
        retain_streams(target)
        visible = list(parts(target))
        trim = [.086, .046, .025, 1]
    elif identity == STEPPE_RIDER:
        target = load("v2_knight_steppe_nomad")
        donor = colour
        joint = joint_names(target).index("Pennant")
        a, b = (bind_point(model, "Pennant") for model in (donor, target))
        transform = (np.asarray((b.to_quaternion() @ a.to_quaternion().inverted()).to_matrix()),
                     np.asarray(a.translation), np.asarray(b.translation), 1)
        accessory_regions = {"FlagDecals", "SquadFlag", "StandardStaff"}
        retain_streams(target)
        visible = replace_pennant(target, joint)
        trim = [.128, .067, .032, 1]
    else:
        raise ValueError(f"{identity} is not a Steppe standard bearer")

    cloth, decal = (palette_material(colour, target, name) for name in (CLOTH, DECAL))
    plain = len(target.document["materials"])
    target.document["materials"].append({"name": "Standard bindings", "pbrMetallicRoughness": {
        "baseColorFactor": trim, "metallicFactor": 0, "roughnessFactor": .83,
    }})
    slot = {"FlagDecals": decal, "SquadFlag": cloth, "HoistBindings": plain, "StandardStaff": plain}
    for part in parts(donor):
        role = region(part)
        if role in accessory_regions:
            visible.append(copy_primitive(donor, part, target, fit=transform, rigid=joint, material=slot[role]))
    if not accessory_regions <= {region(part) for part in visible}:
        raise ValueError(f"{identity}: incomplete fitted flag")
    mesh = target.document["meshes"][0]
    mesh["name"] = identity
    mesh["primitives"] = visible
    for node in target.document["nodes"]:
        if "mesh" in node:
            node["name"] = identity
    target.write(destination)
