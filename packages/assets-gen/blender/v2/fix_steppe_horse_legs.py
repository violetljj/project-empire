"""Repair the bent shin tubes of the already-authored Steppe heavy cavalry."""

import argparse
from collections import defaultdict
from pathlib import Path
import sys

import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1] / "vat"), str(HERE.parent), str(HERE)]

from regiment_rig import retain_streams
from single_mesh import Glb
from vat_bake import run


MODELS = ("v2_knight_steppe_nomad", "v2_standard_bearer_heavy_cavalry_steppe_nomad")
LEGS = ("Front.L", "Front.R", "Hind.L", "Hind.R")


def signed_volume(triangles):
    a, b, c = triangles.transpose(1, 0, 2)
    return float(np.einsum("ij,ij->", a, np.cross(b, c))) / 6


def close_loops(boundary, points):
    """Use temporary end caps to tell outward from inward on an open leg tube."""
    edges = dict(boundary)
    if len(edges) != len(boundary):
        raise ValueError("Horse limb has a branched boundary")
    while edges:
        start = next(iter(edges))
        ring = [start]
        end = edges.pop(start)
        while end != start:
            ring.append(end)
            end = edges.pop(end)
        points_on_ring = points[ring]
        center = points_on_ring.mean(axis=0)
        yield np.stack((np.roll(points_on_ring, -1, axis=0), points_on_ring,
                        np.broadcast_to(center, points_on_ring.shape)), axis=1)


def outward(points, faces):
    sides = defaultdict(list)
    for index, (a, b, c) in enumerate(faces):
        for x, y in ((a, b), (b, c), (c, a)):
            sides[min(x, y), max(x, y)].append((index, x, y))
    neighbors = [[] for _ in faces]
    boundary = defaultdict(list)
    for owners in sides.values():
        if len(owners) == 1:
            index, x, y = owners[0]
            boundary[index].append((x, y))
        elif len(owners) == 2:
            (a, x, _), (b, y, _) = owners
            neighbors[a].append((b, x == y))
            neighbors[b].append((a, x == y))
        else:
            raise ValueError("Horse limb has a nonmanifold edge")

    flip = {}
    for start in range(len(faces)):
        if start in flip:
            continue
        stack = [start]
        flip[start] = False
        component = []
        while stack:
            at = stack.pop()
            component.append(at)
            for neighbor, same_edge_direction in neighbors[at]:
                reverse = flip[at] != same_edge_direction
                if neighbor in flip:
                    if flip[neighbor] != reverse:
                        raise ValueError("Horse limb cannot be oriented consistently")
                else:
                    flip[neighbor] = reverse
                    stack.append(neighbor)
        shell = faces[component].copy()
        inverted = [i for i, face in enumerate(component) if flip[face]]
        shell[inverted] = shell[inverted][:, [0, 2, 1]]
        ends = [(y, x) if flip[face] else (x, y) for face in component for x, y in boundary.get(face, ())]
        xyz = points - points[shell].mean(axis=(0, 1))
        volume = signed_volume(xyz[shell]) + sum(signed_volume(cap) for cap in close_loops(ends, xyz))
        if volume < 0:
            for index in component:
                flip[index] = not flip[index]
    return np.asarray([flip[index] for index in range(len(faces))])


def overwrite(glb, index, values):
    accessor = glb.source_accessors[index]
    view = glb.source_views[accessor["bufferView"]]
    start = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
    raw = values.tobytes()
    if view.get("byteStride") or len(raw) + accessor.get("byteOffset", 0) > view["byteLength"]:
        raise ValueError("Expected packed streams for the horse limb repair")
    glb.binary[start:start + len(raw)] = raw


def repair(source, destination):
    glb = Glb(source)
    doc = glb.document
    primitive, = doc["meshes"][0]["primitives"]
    attrs = primitive["attributes"]
    front = primitive["extras"]["empireFrontTriangles"]
    positions = glb.array(attrs["POSITION"])
    indices = glb.array(primitive["indices"]).reshape(-1, 3).copy()
    _, first, welded = np.unique(np.round(positions, 5), axis=0, return_index=True, return_inverse=True)
    names = [doc["nodes"][node]["name"] for node in doc["skins"][0]["joints"]]
    joints = glb.array(attrs["JOINTS_0"])
    weights = glb.array(attrs["WEIGHTS_0"])
    reversed_faces = []
    for leg in LEGS:
        pair = [names.index(leg), names.index(leg + ".lower")]
        leg_vertex = np.all((weights <= 1e-6) | np.isin(joints, pair), axis=1)
        faces = np.flatnonzero(np.all(leg_vertex[indices[:front]], axis=1))
        if not len(faces):
            raise ValueError(f"Missing faces for {leg}")
        flip = outward(positions[first].astype(np.float64), welded[indices[faces]])
        reversed_faces.extend(faces[flip])
        print(f"{source.stem} {leg}: oriented {len(faces)} faces, reversed {int(flip.sum())}", flush=True)
    if not reversed_faces:
        raise ValueError(f"{source.stem}: no reversed limb triangles found")

    flip = np.zeros(len(indices), dtype=bool)
    flip[reversed_faces] = True
    indices[flip] = indices[flip][:, [0, 2, 1]]
    changed = np.unique(indices[flip])
    shared = np.intersect1d(changed, indices[~flip])
    normals = glb.array(attrs["NORMAL"]).copy()
    tangents = glb.array(attrs["TANGENT"]).copy()
    old = normals[changed].copy()
    normals[changed] *= -1
    if len(shared):
        a, b, c = positions[indices].transpose(1, 0, 2)
        face_normals = np.cross(b - a, c - a)
        accumulated = np.zeros_like(normals)
        np.add.at(accumulated, indices.ravel(), np.repeat(face_normals, 3, axis=0))
        averaged = accumulated[shared]
        normals[shared] = averaged / np.linalg.norm(averaged, axis=1, keepdims=True)
    new = normals[changed]
    tangents[changed, 3] *= np.where(np.sum(old * new, axis=1) < 0, -1, 1)
    tangent = tangents[changed, :3]
    tangent -= new * np.sum(tangent * new, axis=1, keepdims=True)
    tangents[changed, :3] = tangent / np.linalg.norm(tangent, axis=1, keepdims=True)
    if not np.isfinite(tangents[changed]).all() or not np.isfinite(new).all():
        raise ValueError(f"{source.stem}: could not reconstruct limb normals and tangents")
    retain_streams(glb)
    overwrite(glb, primitive["indices"], indices)
    overwrite(glb, attrs["NORMAL"], normals)
    overwrite(glb, attrs["TANGENT"], tangents)
    glb.write(destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("ids", nargs="+", choices=MODELS)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    if args.models.resolve() == args.output.resolve():
        parser.error("Use a separate output directory")
    args.output.mkdir(parents=True, exist_ok=True)
    for identity in args.ids:
        target = args.output / (identity + ".glb")
        repair(args.models / target.name, target)
        run(target, args.output / "vat" / identity, 30, False)


if __name__ == "__main__":
    main()
