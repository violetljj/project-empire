"""Village axe arcs in glTF space (+Y up, +Z forward).

The upper arm pitches from the shoulder and the forearm stays ahead of it.
Drive the hand and its socket together; aim the cutting edge around the grip,
not by bending the wrist backwards to point the head down at the work.
"""
from math import cos, radians, sin

from mathutils import Matrix, Vector

from army_grip import ease, track
from regiment_rig import node_matrices, source_keys


# Phase, upper and lower pitch from hanging, wrist flexion, haft elevation.
# The second tap is shorter. The free hand, knees and trunk keep the donor
# timing; their movement is not duplicated by the working arm.
REST = (6, 33, -8, 24)
TAPS = (
    (0., *REST), (.14, 39, 83, -4, 72), (.29, 73, 134, -6, 121),
    (.43, 30, 54, -18, 4),
    (.47, 27, 50, -18, 1), (.61, 57, 106, -3, 92),
    (.66, 54, 102, -3, 93), (.77, 23, 44, -18, -6),
    (.81, 22, 43, -18, -6), (.91, 17, 51, -7, 33), (1., *REST),
)
CHOP = (
    (0., *REST), (.16, 42, 91, -3, 77), (.36, 95, 152, -5, 141),
    (.43, 88, 142, -6, 139), (.57, 23, 44, -19, -8),
    (.66, 19, 40, -18, -9), (.82, 24, 64, -6, 44), (1., *REST),
)


def axes(direction, reference):
    along = direction.normalized()
    normal = along.cross(reference).normalized()
    return Matrix((along, normal.cross(along), normal)).transposed()


def down(angle, spread):
    return Vector((-spread, -cos(radians(angle)), sin(radians(angle))))


def stroke(keys, t):
    for a, b in zip(keys, keys[1:]):
        if t <= b[0]:
            weight = ease(t, a[0], b[0])
            return [x + (y-x)*weight for x, y in zip(a[1:], b[1:])]
    return REST


def axe_tracks(g):
    doc = g.document
    # The split anatomical palm has just been appended by army_grip.
    g.source_views = list(doc["bufferViews"])
    g.source_accessors = list(doc["accessors"])
    g.source_binary = memoryview(bytes(g.binary))
    nodes = {n["name"]: i for i, n in enumerate(doc["nodes"]) if "name" in n}
    arm, fore, hand, palm, finger, tool = [nodes[n] for n in (
        "Arm.R", "Fore.R", "Hand.R", "Palm.R", "Fingers.R", "WorkTool")]
    bind, parent = node_matrices(doc)
    outside = Vector((-1., 0., 0.))
    # Both axe sizes use the same handle and bevel axes in the bind mesh.
    shaft = axes(Vector((-.18, .957, .23)), Vector((-.74, .011, .67)))
    frames = {
        i: axes(bind[j].translation - bind[i].translation, outside)
        for i, j in ((arm, fore), (fore, hand), (hand, finger))
    }
    frames[tool] = shaft
    local = {i: basis.transposed() @ bind[i].to_quaternion().to_matrix()
             for i, basis in frames.items()}
    wrist = Vector(doc["nodes"][hand]["translation"])
    for action in doc["animations"]:
        name = action["name"]
        if name not in ("build", "gather", "attack"):
            continue
        clock = max((s["input"] for s in action["samplers"]), key=lambda i: len(g.array(i)))
        times = g.array(clock).ravel()
        turns = {i: [] for i in (arm, fore, hand, palm, tool)}
        for seconds in times:
            # Some tracks begin one frame late; VAT holds that first key at zero.
            t = 0. if seconds == times[0] else float(seconds / times[-1])
            upper, lower, bend, lift = stroke(TAPS if name == "build" else CHOP, t)
            world, _ = node_matrices(doc, source_keys(g, name, seconds))
            theta = radians(lift)
            poses = {
                arm: axes(down(upper, .40), outside),
                fore: axes(down(lower, .22), outside),
                hand: axes(down(lower + bend, .12), outside),
                tool: axes(Vector((-.06, sin(theta), cos(theta))),
                           Vector((0., -cos(theta), sin(theta)))),
            }
            absolute = {i: (basis @ local[i]).to_quaternion() for i, basis in poses.items()}
            absolute[parent[arm]] = world[parent[arm]].to_quaternion()
            absolute[palm] = absolute[hand]
            for i in turns:
                turns[i].append(absolute[parent[i]].inverted() @ absolute[i])
        for i, values in turns.items():
            track(g, action, clock, i, "rotation", values)
        # Keep the wrist at the cuff, including on the two contact frames.
        track(g, action, clock, palm, "translation", [wrist] * len(times))



def validate_axe(g):
    """Check the final GLB, not the intended controller angles."""
    doc = g.document
    nodes = {n["name"]: i for i, n in enumerate(doc["nodes"]) if "name" in n}
    joints = [nodes[n] for n in ("Arm.R", "Fore.R", "Palm.R", "Fingers.R", "Hand.R", "WorkTool")]
    for name in ("attack", "build", "gather"):
        action = next(a for a in doc["animations"] if a["name"] == name)
        times = max((g.array(s["input"]).ravel() for s in action["samplers"]), key=len)
        for t in times:
            pose, _ = node_matrices(doc, source_keys(g, name, t))
            shoulder, elbow, wrist, finger, socket, handle = [pose[i].translation for i in joints]
            fore = wrist - elbow
            # The elbow must not reverse, even between the two building taps.
            if (elbow-shoulder).cross(fore).x >= 0 or fore.angle(finger-wrist) > radians(25):
                raise ValueError(f"{name} {t:.3f}: check working elbow and wrist")
            grip = wrist.lerp(finger, .73)
            if (socket-wrist).length > .0001 or (handle-grip).length > .006:
                raise ValueError(f"{name} {t:.3f}: axe out of grip")
