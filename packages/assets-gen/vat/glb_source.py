"""Import desktop GLB assets with their original primitive vertex indices."""

from dataclasses import dataclass
from hashlib import sha256
import json
import struct

import bpy
import numpy as np


VERTEX_ID = "_EMPIRE_VAT_ID"
JSON_CHUNK = 0x4E4F534A
BIN_CHUNK = 0x004E4942
TEAM_COLOR = "MAT_TEAM_COLOR"
TEAM_COLOR_MASK = "COLOR_0.r"


def scene_mesh_nodes(document):
    def walk(index):
        node = document["nodes"][index]
        if "mesh" in node:
            yield index
        for child in node.get("children", []):
            yield from walk(child)

    for root in document["scenes"][document.get("scene", 0)]["nodes"]:
        yield from walk(root)


def annotate_glb(source, destination):
    raw = source.read_bytes()
    magic, version, size, json_size, kind = struct.unpack_from("<4sIIII", raw)
    if (magic, version, size, kind) != (b"glTF", 2, len(raw), JSON_CHUNK):
        raise ValueError(f"Invalid GLB header in {source}")
    document = json.loads(raw[20:20 + json_size])
    bin_offset = 20 + json_size
    bin_size, kind = struct.unpack_from("<II", raw, bin_offset)
    if kind != BIN_CHUNK or bin_offset + 8 + bin_size != size or len(document["buffers"]) != 1:
        raise ValueError(f"Expected one packed GLB buffer in {source}")
    binary = bytearray(raw[bin_offset + 8:])
    clips = {
        action["name"]: max(document["accessors"][sampler["input"]]["max"][0]
                            for sampler in action["samplers"])
        for action in document.get("animations", [])
    }
    if not clips or len(clips) != len(document["animations"]):
        raise ValueError("The source must have unique named glTF animations")

    bindings = []
    first = 0
    for node_index in list(scene_mesh_nodes(document)):
        node = document["nodes"][node_index]
        mesh_index = node["mesh"]
        original = document["meshes"][mesh_index]
        # Keep the source mesh accessor IDs in the binding table, and let each
        # annotated instance carry its own flattened vertex range.
        primitives = []
        for primitive_index, primitive in enumerate(original["primitives"]):
            attributes = primitive["attributes"].copy()
            if primitive.get("mode", 4) != 4 or "NORMAL" not in attributes or "extensions" in primitive:
                raise ValueError("VAT expects desktop GLB triangle primitives with unpacked normals")
            accessor = attributes["POSITION"]
            count = document["accessors"][accessor]["count"]
            end = first + count
            if end > 2**24:
                raise ValueError("The Blender import marker needs exactly representable float32 vertex IDs")
            view_index = len(document["bufferViews"])
            document["bufferViews"].append({"buffer": 0, "byteOffset": len(binary), "byteLength": 4 * count, "target": 34962})
            attributes[VERTEX_ID] = len(document["accessors"])
            document["accessors"].append({"bufferView": view_index, "componentType": 5126, "count": count, "type": "SCALAR"})
            binary.extend(np.arange(first, end, dtype="<f4").tobytes())
            material = primitive.get("material")
            material_name = document["materials"][material].get("name") if material is not None else None
            bindings.append({
                "node": node_index, "mesh": mesh_index, "primitive": primitive_index,
                "positionAccessor": accessor, "vertexOffset": first, "vertexCount": count,
                "isTeamColor": material_name == TEAM_COLOR,
            })
            region = primitive.get("extras", {}).get("empireRegion")
            if isinstance(region, str):
                bindings[-1]["region"] = region
            if primitive.get("extras", {}).get("empireTeamColorAttribute") == TEAM_COLOR_MASK:
                bindings[-1]["teamColorAttribute"] = TEAM_COLOR_MASK
            primitives.append({**primitive, "attributes": attributes})
            first = end
        node["mesh"] = len(document["meshes"])
        document["meshes"].append({**original, "primitives": primitives})

    document["buffers"][0]["byteLength"] = len(binary)
    encoded = json.dumps(document, separators=(",", ":")).encode("utf-8")
    encoded += b" " * (-len(encoded) % 4)
    with destination.open("wb") as stream:
        stream.write(struct.pack("<4sIIII", b"glTF", 2, 28 + len(encoded) + len(binary), len(encoded), JSON_CHUNK))
        stream.write(encoded)
        stream.write(struct.pack("<II", len(binary), BIN_CHUNK))
        stream.write(binary)
    return first, clips, bindings, sha256(raw).hexdigest()


def blender_to_gltf(vectors):
    return vectors[:, (0, 2, 1)] * np.array((1, 1, -1), dtype=np.float32)


def gltf_to_blender(vectors):
    return vectors[:, (0, 2, 1)] * np.array((1, -1, 1), dtype=np.float32)


def unit_vectors(vectors):
    magnitude = np.linalg.norm(vectors, axis=-1, keepdims=True)
    return vectors / np.maximum(magnitude, 1e-10)


@dataclass
class Part:
    object: bpy.types.Object
    ids: np.ndarray
    first_corner: np.ndarray


class BlenderSource:
    def __init__(self, marked, count, fps, *, scene=None):
        if scene is None:
            bpy.ops.wm.read_factory_settings(use_empty=True)
        else:
            bpy.context.window.scene = scene
        self.scene = bpy.context.scene
        self.scene.render.fps = fps
        self.scene.render.fps_base = 1.0
        bpy.ops.import_scene.gltf(filepath=str(marked), merge_vertices=False, disable_bone_shape=True)
        self.parts = []
        for obj in self.scene.objects:
            if obj.type != "MESH" or VERTEX_ID not in obj.data.attributes:
                continue
            marker = obj.data.attributes[VERTEX_ID]
            values = np.empty(len(obj.data.vertices), dtype=np.float32)
            marker.data.foreach_get("value", values)
            ids = values.astype(np.int32)
            if not np.array_equal(ids, values):
                raise ValueError(f"Nonintegral VAT vertex ID after importing {obj.name}")
            vertices = np.empty(len(obj.data.loops), dtype=np.int32)
            obj.data.loops.foreach_get("vertex_index", vertices)
            first_corner = np.full(len(ids), len(vertices), dtype=np.int32)
            np.minimum.at(first_corner, vertices, np.arange(len(vertices), dtype=np.int32))
            self.parts.append(Part(obj, ids, first_corner))
        actual = np.sort(np.concatenate([part.ids for part in self.parts]))
        if not np.array_equal(actual, np.arange(count)):
            raise ValueError("Blender import did not preserve every original primitive vertex ID")
        self.count = count
        self.fps = fps

    def select_clip(self, name):
        loaded = False
        for obj in self.scene.objects:
            for data in (obj, getattr(obj.data, "shape_keys", None)):
                animation = getattr(data, "animation_data", None)
                if animation is None:
                    continue
                animation.action = None
                for track in animation.nla_tracks:
                    track.mute = True
                    if track.name == name and track.strips:
                        animation.action = track.strips[0].action
                        animation.action_slot = track.strips[0].action_slot
                        loaded = True
        if not loaded:
            raise ValueError(f"Blender could not find the imported glTF clip {name}")

    def sample(self, seconds):
        frame = float(seconds) * self.fps
        whole = int(frame)
        self.scene.frame_set(whole, subframe=frame - whole)
        depsgraph = bpy.context.evaluated_depsgraph_get()
        positions = np.empty((self.count, 3), dtype=np.float32)
        normals = np.empty_like(positions)
        for part in self.parts:
            evaluated = part.object.evaluated_get(depsgraph)
            mesh = evaluated.data
            local = np.empty((len(part.ids), 3), dtype=np.float32)
            mesh.vertices.foreach_get("co", local.ravel())
            corners = np.empty((len(mesh.loops), 3), dtype=np.float32)
            mesh.corner_normals.foreach_get("vector", corners.ravel())
            world = np.asarray(evaluated.matrix_world, dtype=np.float32)
            positions[part.ids] = blender_to_gltf(local @ world[:3, :3].T + world[:3, 3])
            normal_matrix = np.linalg.inv(world[:3, :3])
            normals[part.ids] = unit_vectors(blender_to_gltf(corners[part.first_corner] @ normal_matrix))
        return positions, normals

    def triangle_area_mm2(self, vertex, positions):
        for part in self.parts:
            indices = np.flatnonzero(part.ids == vertex)
            if len(indices):
                # The imported topology is triangulated and the armature preserves it.
                first = int(part.first_corner[indices[0]])
                triangle = part.object.data.polygons[first // 3]
                a, b, c = positions[part.ids[list(triangle.vertices)]]
                return float(np.linalg.norm(np.cross(b - a, c - a)) * 0.5e6)
        raise ValueError(f"Imported mesh does not contain VAT vertex {vertex}")
