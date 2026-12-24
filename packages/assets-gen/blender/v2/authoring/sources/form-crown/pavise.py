"""Atelier / Tower guard. Run from Blender in background; see pavise_issue.py."""

import sys
from math import cos, exp, pi, sin
from pathlib import Path

import bpy
from mathutils import Matrix
from mathutils import Vector as V

here = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [
    str(here),
    str(here.parent / "form-oath"),
    str(here.parent / "form-guard"),
    str(here.parent / "form-study"),
]
from pavise_arms import link, mace, pavise
from regalia import Forge, X, angles, disk, dyes, paint, seq
from works import attach, collect, view


def materials():
    plate = paint("Burnished iron", (0.217, 0.215, 0.231), 0.81, 0.339, 316, 0.41)
    return (plate, *dyes()[1:])


def peaked_helm():
    steel, gold, _, bright = materials()
    shadow = paint("Slit", (0.004, 0.004, 0.007), 0.04, 0.69)

    def p(a, t, d=0):
        u = cos(1.569 * t)
        ridge = 0.012 * exp(-abs(sin(a)) * 16)
        return V(
            (
                ((0.106 - 0.011 * t) * u + d) * sin(a),
                -0.072 - ((0.138 + ridge) * u + d) * cos(a) + 0.020 * t,
                1.627
                + (0.039 * cos(a) + 0.009 * exp(-abs(a) * 6)) * u
                + 0.167 * sin(1.569 * t)
                + 0.026 * t**5,
            )
        )

    circle = seq(128, -pi, pi)[:-1]
    f = Forge()
    f.panel([[p(a, t) for a in circle] for t in seq(48)], steel)
    link(f, "Spangenhelm • sallet", "head", 0.003)
    f = Forge()
    f.panel([[p(a, t, 0.002) for a in circle] for t in seq(5, 0, 0.032)], gold)
    f.pipe([p(a, 0, 0.003) for a in circle], 0.0026, bright, True)
    for a in angles(20):
        f.stud(p(a if a <= pi else a - pi * 2, 0.023, 0.003), 0.0036, bright)
    blade = [
        [p(0, t, 0.002) + X * (u * 0.006 * (1 - t**4)) for u in (-1, 1)]
        for t in seq(34, 0.023, 1)
    ]
    f.panel(blade, gold, False)
    f.pipe([p(0, t, 0.004) for t in seq(35)], 0.0021, bright)
    for s in (-1, 1):
        disk(f, p(1.45 * s, 0.125), X * s, 0.019)
    link(f, "Spangenhelm • brow binding", "head")

    # Projecting bevor with an inset black ocular and folded chin seam.
    def chin(a, t, d=0):
        front = cos(a)
        peak = exp(-abs(a) * 3.3)
        r = 0.097 + 0.015 * t + d
        y = 0.122 + 0.014 * t + 0.014 * sin(pi * t) + 0.024 * peak + d
        return V(
            (
                r * sin(a),
                -0.074 - y * front,
                1.562 - 0.037 * peak + t * (0.045 + 0.035 * front + 0.042 * peak),
            )
        )

    f = Forge()
    f.panel([[chin(a, t) for a in circle] for t in seq(35)], steel)
    link(f, "Spangenhelm • bevor", "head", 0.003)
    f = Forge()
    f.panel(
        [
            [chin(a, 1, -0.009).lerp(p(a, 0, -0.008), t) for a in circle]
            for t in (-0.32, 1.28)
        ],
        shadow,
    )
    f.pipe([chin(a, 1) for a in circle], 0.003, gold, True)
    f.pipe([chin(a, 0) for a in circle], 0.0026, gold, True)
    f.pipe([chin(0, t, 0.001) for t in seq(25)], 0.002, bright)
    for s in (-1, 1):
        for i in range(6):
            a = s * (0.187 + i * 0.103)
            f.pipe([chin(a, t, 0.0014) for t in seq(8, 0.46, 0.768)], 0.0033, shadow)
            f.stud(chin(a, 0.235), 0.0026, bright)
    link(f, "Spangenhelm • breaths", "head")


def cuirass():
    steel, gold, _, bright = materials()
    circle = seq(112, -pi, pi)[:-1]

    def point(a, t, d=0):
        # Rounded upper mass, narrows just above the sword belt.
        u = sin(t * pi * 0.83)
        w = 0.158 + 0.064 * u + d
        depth = (
            0.129
            + 0.043 * u
            - 0.026 * u * max(0, -cos(a))
            + 0.009 * exp(-abs(a) * 11)
            + d
        )
        return V((w * sin(a), -0.037 - depth * cos(a), 1.072 + 0.365 * t))

    f = Forge()
    f.panel([[point(a, t) for a in circle] for t in seq(56)], steel)
    link(f, "Chest | vaulted plackart", "spine_03", 0.005)
    f = Forge()
    for layer in range(3):

        def line(a, t, layer=layer):
            reach = 0.32 + layer * 0.14 + 0.25 * t - 0.272 * abs(sin(a)) ** 0.81
            return point(a, reach, 0.007 - t * 0.004 + 0.001 * layer)

        rows = [[line(a, t) for a in circle] for t in seq(7, -0.15, 0.01)]
        f.panel(rows, steel)
        f.pipe(rows[-1], 0.0025, gold, True)
        for a in (-1.147, -0.55, 0, 0.55, 1.147):
            f.stud(line(a, -0.09), 0.0035, bright)
    f.pipe([point(0, t, 0.009) for t in seq(36, 0, 0.78)], 0.0034, gold)
    link(f, "Chest | fan chasing", "spine_03")
    f = Forge()
    f.panel(
        [
            [V((0.079 * sin(a), -0.052 - 0.09 * cos(a), z)) for a in circle]
            for z in seq(7, 1.421, 1.599)
        ],
        paint("Charcoal", (0.015, 0.013, 0.016)),
    )
    f.panel(
        [
            [
                V(
                    (
                        0.193 * sin(a) * (1 - t),
                        -0.042 - 0.157 * cos(a) * (1 - t),
                        1.434 + 0.016 * t,
                    )
                )
                for a in circle
            ]
            for t in seq(10, 0, 0.78)
        ],
        steel,
    )
    link(f, "Head | throat mail", "neck_01")
    from sentinel_mail import mail

    rows = [
        [V((0.079 * sin(a), -0.052 - 0.09 * cos(a), z)) for a in angles(52)]
        for z in seq(11, 1.497, 1.58)
    ]
    mail("Head | riveted throat", rows)["joint"] = "neck_01"
    # Gorget with two nested articulations in front of the padded coif.
    f = Forge()
    for k in range(3):

        def collar(a, t, k=k):
            r = 0.173 - 0.033 * k - 0.036 * t
            point = exp(-abs(a) * 2.4)
            return V(
                (
                    r * sin(a),
                    -0.05 - (r + 0.015) * cos(a),
                    1.432 + 0.032 * k + 0.037 * t - (0.052 - 0.019 * k) * point,
                )
            )

        rows = [[collar(a, t) for a in circle] for t in seq(14)]
        f.panel(rows, steel)
        f.pipe(rows[0], 0.0042, gold, True)
        f.pipe(rows[1], 0.0017, bright, True)
        for a in (-0.73, 0.73, -2.09, 2.09):
            f.stud(collar(a, 0.21), 0.0042, bright)
    link(f, "Head | fan gorget", "neck_01", 0.0035)


def pauldrons(s):
    steel, gold, _, bright = materials()
    f = Forge()
    for i in reversed(range(4)):
        # A bell-shaped cap, then three falling lames. Increase coverage
        # on the shield side, leaving space to raise the other arm.
        def point(a, t, i=i):
            radius = 0.136 + s * 0.006 - 0.005 * i
            if i == 0:
                r = radius * cos(1.568 * t)
                z = 1.399 + radius * 0.9 * sin(1.568 * t)
            else:
                r = radius * (1 - 0.145 * t)
                z = 1.399 - 0.047 * i + t * 0.076
            return V(
                (
                    s * (0.215 + 0.02 * i + 0.90 * r * sin(a)),
                    -0.014 - r * cos(a),
                    z + r * (0.2 * abs(sin(a)) ** 0.85 - 0.16),
                )
            )

        rows = [[point(a, t) for a in angles(80)] for t in seq(36 if not i else 12)]
        f.panel(rows, steel, True, s < 0)
        f.pipe(rows[0], 0.0054, gold, True)
        f.pipe(rows[1], 0.0017, bright, True)
        for a in (0.24, pi - 0.24, 1.57):
            f.stud(point(a, 0.14 if i else 0.063), 0.005, bright)
    link(f, "Upper arm | bell lames", "upperarm_l" if s > 0 else "upperarm_r", 0.0035)


def tabard(o):
    # Cut two long swallow points into the cloth above the knees. Keep the
    # linked hauberk straight behind the wool and pin every vertex at the belt.
    for v in o.data.vertices:
        p = v.co
        drape = max(0, min(1, (1.06 - p.z) / 0.362))
        p.z -= drape**2 * (0.085 - 0.39 * abs(p.x))
        p.x *= 1 + 0.035 * drape
        p.y = (p.y + 0.038) * (1 - 0.032 * drape) - 0.038
    o.data.update()


def build(root, out):
    bpy.ops.wm.open_mainfile(filepath=str(root / "Warden.blend"))
    sc = bpy.context.scene
    rig = bpy.data.objects["M.Rig"]
    rig.pose.bones["head"].scale = (0.965,) * 3
    # Narrow the existing under-armor mask to the open throat of this
    # sallet. The old chain coif concealed wider trapezius wedges.
    from pavise_socket import HAND

    hand = rig.pose.bones["hand_r"]
    hand.matrix = (
        Matrix.Translation(hand.head)
        @ Matrix(HAND.tolist()).to_4x4()
        @ hand.matrix.to_3x3().to_4x4()
    )
    bpy.context.view_layer.update()
    body = bpy.data.objects["M.Body"]
    lining = next(m for m in body.modifiers if m.type == "MASK")
    assert lining.invert_vertex_group
    concealed = body.vertex_groups[lining.vertex_group]
    concealed.add(
        [
            v.index
            for v in body.data.vertices
            if 1.42 < v.co.z < 1.525 and abs(v.co.x) < 0.18
        ],
        1.0,
        "REPLACE",
    )
    # Extend the lining to the sleeve, not the old flexed wrist boundary.
    for m in list(body.modifiers)[1:]:
        m.show_viewport = False
    bpy.context.view_layer.update()
    live = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
    assert len(live.data.vertices) == len(body.data.vertices)
    mask = next(m.vertex_group for m in body.modifiers if m.type == "MASK")
    glove = [
        v.index
        for v in live.data.vertices
        if v.co.x < -0.246 and 0.765 < v.co.z < 1.025
    ]
    body.vertex_groups[mask].remove(glove)
    exposed = set(glove)
    for face in body.data.polygons:
        if exposed.intersection(face.vertices):
            face.material_index = 1
    for m in list(body.modifiers)[1:]:
        m.show_viewport = True
    bpy.context.view_layer.update()
    for o in list(sc.objects):
        if o.name.startswith(
            (
                "Sword",
                "Escutcheon",
                "Upper arm",
                "Chest |",
                "Spangenhelm",
                "Head •",
                "Head |",
            )
        ):
            bpy.data.objects.remove(o, do_unlink=True)
        elif "Parted tabard" in o.name:
            tabard(o)
        elif o.name.startswith("Lower | pelvis |") and "belt" not in o.name:
            for vertex in o.data.vertices:
                p = vertex.co
                hem = max(0, min(1, (1.055 - p.z) / 0.342))
                p.z += 0.056 * hem
                p.y = (p.y + 0.038) * (1 - 0.064 * hem) - 0.038
    before = set(sc.objects)
    peaked_helm()
    cuirass()
    pauldrons(1)
    pauldrons(-1)
    pavise()
    mace()
    new = sorted(set(sc.objects) - before, key=lambda o: o.name)
    attach(new, rig)
    collect("02 • Tower guard", new)
    sc.name = "Aegis • Pavise"
    view(sc, (0.045, -0.19, 0.94), -12, 3, 2.045, 1392, 1640)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "Pavise.blend"), compress=True)


def proof(out, keys, size, samples):
    bpy.ops.wm.open_mainfile(filepath=str(out / "Pavise.blend"))
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.refresh_devices()
    for device in prefs.devices:
        device.use = device.type == "OPTIX"
    assert any(d.use for d in prefs.devices)
    sc = bpy.context.scene
    sc.cycles.device = "GPU"
    sc.cycles.use_denoising = True
    sc.cycles.samples = samples
    sc.render.use_persistent_data = True
    for key in keys:
        target, yaw, tilt, scale, aspect = {
            "Front": ((0.045, -0.19, 0.94), 0, 2, 2.02, 0.79),
            "Hero": ((0.045, -0.19, 0.94), -20, 5, 2.05, 0.86),
            "Rear": ((0.045, -0.19, 0.94), -151, 6, 2.04, 0.85),
            "Side": ((0.045, -0.19, 0.94), -90, 3, 2.04, 0.65),
            "Helm": ((-0.03, -0.084, 1.502), -27, 6, 0.742, 1),
            "Grip": ((-0.34, -0.163, 0.86), -45, 12, 0.317, 1),
            "Brace": ((0.389, -0.316, 1.116), 117, 9, 0.41, 1),
        }[key]
        view(sc, target, yaw, tilt, scale, round(size * aspect), size)
        sc.render.filepath = str(out / ("Pavise" + key + ".png"))
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    source, destination, mode, *opts = sys.argv[sys.argv.index("--") + 1 :]
    if mode == "build":
        build(Path(source), Path(destination))
    elif mode == "render":
        proof(Path(destination), opts[2:], int(opts[0]), int(opts[1]))
    elif mode == "extract":
        from extract import extract

        extract(Path(source), Path(destination), "Pavise")
