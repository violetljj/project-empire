"""Royal heavy longbow: field tunic, vambraces, greaves, bow shoes and gold risers."""

from math import cos, pi, sin, tau

from ranger import profile
from ranger_kit import Maker, V, X, Y, lin
from royal_hunt import done


def tunic(colors):
    def pt(a, t, u=0):
        w, b, y = profile(
            [
                (0, 0.206, 0.146, -0.048),
                (0.18, 0.181, 0.139, -0.044),
                (0.36, 0.145, 0.111, -0.049),
                (0.59, 0.166, 0.142, -0.044),
                (0.75, 0.182, 0.131, -0.034),
                (0.93, 0.198, 0.103, -0.023),
                (1, 0.078, 0.08, -0.024),
            ],
            t,
        )
        s, c = sin(a), cos(a)
        z = 0.881 + 0.49 * t + 0.004 * sin(3 * a + t * 2) * (0.77 + t)
        pleat = (
            0.0032 * cos(16 * a + t * 3)
            + 0.0027 * sin(9 * a - t * 7)
            + 0.006 * sin(11 * a) * max(0, 1 - t * 4)
        )
        return V(((w + u + pleat) * s, y - (b + u + pleat) * c, z))

    q = Maker(colors)
    q.grid([[pt(a, t) for a in lin(121, 0, tau)[:-1]] for t in lin(51)], "cream", True)
    for a in [-1.41, 1.41]:
        q.tube([pt(a, t, 0.001) for t in lin(36)], 0.0021, "brass", 8)
    q.tube([pt(a, 0.006, 0.001) for a in lin(99, 0, tau)[:-1]], 0.004, "gilt", 8, True)
    done(q, "Waxed doublet", "spine_02")

    # Split coat over the waist belt, forming a swallow-tail at the front.
    def tab(u, t, r=0):
        a = u * (0.45 + 0.215 * t + 0.111 * cos(2 * pi * t))
        drop = 0.083 * (1 - abs(u)) * (1 - t) ** 4
        return pt(a, t, r + 0.009) + V((0, -0.009 * (1 - t) ** 2, -drop))

    q = Maker(colors)
    q.grid([[tab(u, t) for u in lin(42, -1, 1)] for t in lin(45)], "azure")
    done(q, "King's surcoat", "spine_02")
    q = Maker(colors)
    for sign in [-1, 1]:
        q.grid([[tab(sign * u, t, 0.0028) for u in lin(4, 0.901, 1)] for t in lin(42)[::sign]], "brass")
        for u in [0.899, 1]:
            q.tube([tab(sign * u, t, 0.003) for t in lin(48)], 0.0018, "gilt", 8)
        for t in lin(18, 0.021, 0.96):
            q.button(tab(sign * 0.949, t, 0.003), -Y, 0.0025, "gilt")
    q.grid([[tab(u, t, 0.002) for u in lin(41, -1, 1)] for t in lin(3, 0, 0.019)], "brass")
    q.tube([tab(u, 0.002, 0.003) for u in lin(50, -1, 1)], 0.003, "gilt")
    done(q, "Surcoat braid", "spine_02")
    q = Maker(colors)
    for i in range(3):
        y = 0.412 + i * 0.071
        q.tube([tab(u, y, 0.003) for u in lin(18, -0.78, 0.78)], 0.0052, "deep")
        for s in [-1, 1]:
            q.button(tab(0.69 * s, y, 0.006), -Y, 0.008, "gilt")
        q.button(tab(0, y, 0.007), -Y, 0.009, "brass")
    done(q, "Clasps", "spine_02")


def footwear(colors, rig, s):
    side = "_l" if s > 0 else "_r"
    shin = rig.pose.bones["calf" + side]

    def point(u, t, r=0):
        ankle = shin.tail
        c = ankle.lerp(shin.head, 0.204 + t * 0.573)
        z = 0.018 * (1 - abs(u)) * (t**4 - (1 - t) ** 4)
        w, b = profile(
            [
                (0, 0.043, 0.077),
                (0.27, 0.053, 0.080),
                (0.68, 0.067, 0.086),
                (0.81, 0.06, 0.086),
                (1, 0.076, 0.098),
            ],
            t,
        )
        return c + V(((w + r) * sin(1.32 * u), -0.012 - (b + r - 0.021 * abs(u)) * cos(1.32 * u), z))

    q = Maker(colors)
    q.grid([[point(u, t) for u in lin(25, -1, 1)] for t in lin(29)], "iron")
    q.tube([point(0, t, 0.001) for t in lin(29)], 0.003, "steel")
    for k in [-1, 1]:
        q.tube([point(k, t) for t in lin(23)], 0.003, "brass")
    for t in [0.01, 0.211, 0.748, 0.978]:
        q.grid([[point(u, v, 0.003) for u in lin(26, -1, 1)] for v in (t, t + 0.022)], "brass")
        q.tube([point(u, t, 0.005) for u in lin(26, -1, 1)], 0.0019, "gilt")
        for a in [-0.74, 0.74]:
            q.button(point(a, t, 0.004), V((a, -1, 0)), 0.0048)
    done(q, "Wind greave" + side, "calf" + side)


def bracer(colors, rig, s):
    side = "_l" if s > 0 else "_r"
    bone = rig.pose.bones["lowerarm" + side]
    axis = bone.vector.normalized()
    a = axis.cross(X * s).normalized()
    b = axis.cross(a)

    def pt(t, u, r=0):
        v = s * (-1.47 + u * 2.94)
        center = bone.head.lerp(bone.tail, 0.196 + t * 0.684)
        rad = 0.066 - 0.016 * t + r
        return (
            center
            + (b * cos(v) + a * sin(v)) * rad
            + axis * (0.018 * sin(pi * u) ** 3 * (t**7 - (1 - t) ** 6))
        )

    # Rotate the guard so its embossed lacquered panel faces away from the wrist.
    a = -a
    b = -b
    q = Maker(colors)
    q.grid([[pt(t, u) for u in lin(24)[::-s]] for t in lin(27)], "iron")
    for h in [0.026, 0.467, 0.927]:
        q.grid([[pt(v, u, 0.002) for u in lin(24)[::-s]] for v in [h, h + 0.047]], "brass")
        for u in [0.19, 0.81]:
            q.button(pt(h, u, 0.002), V((s, -1, 0)), 0.006, "gilt")
    for k in [0, 0.383, 0.617, 1]:
        q.tube([pt(t, k, 0.002) for t in lin(26)], 0.0027, "brass")
    done(q, "Wing guard" + side, "lowerarm" + side)


def stave(colors, bow):
    # The stave's neutral axis, grip and tips match the original drawn animation.
    # Laminate outward in the cross-section only, never by scaling the whole bow.
    verts = bow.data.vertices
    centers = []
    radii = []
    for i in range(221):
        ring = [verts[i * 20 + j] for j in range(20)]
        centre = sum((v.co for v in ring), V()) / 20
        centers.append(centre)
        t = abs(i - 110) / 110
        scale = 1 + 0.43 * min(1, max(0, (t - 0.101) * 6)) * min(1, (1 - t) * 14)
        for v in ring:
            v.co = centre + (v.co - centre) * scale
        radii.append([v.co.copy() - centre for v in ring])
    bow.data.update()
    q = Maker(colors)
    for s in [-1, 1]:

        def rim(i, j, k=1, s=s):
            idx = 110 + s * i
            return centers[idx] + radii[idx][j] * k

        for lo, hi, k in [
            (14, 20, "brass"),
            (22, 24, "gilt"),
            (61, 63, "brass"),
            (75, 80, "brass"),
            (82, 84, "gilt"),
        ]:
            q.grid([[rim(i, j, 1.094) for j in range(20)] for i in list(range(lo, hi + 1))[::s]], k, True)
            for i in [lo, hi]:
                q.tube([rim(i, j, 1.111) for j in range(20)], 0.00165, "gilt", 6, True)
        for j in [1, 11]:
            q.tube([rim(i, j, 1.022) for i in range(19, 81)], 0.00167, "gilt")
            for i in range(28, 81, 7):
                q.button(rim(i, j, 1.04), radii[i][j], 0.0028)
        for j in [5, 15]:
            q.grid(
                [[rim(i, (j + u) % 20, 1.036) for u in (-1, 0, 1)] for i in list(range(22, 83))[::s]], "deep"
            )
    done(q, "Bow laminations", "prop_l")


def alter(ob, colors):
    def swap(i, key):
        ob.data.materials[i] = colors[key]

    if ob.name.startswith("Longbow"):
        swap(1, "deep")
        swap(0, "bark")
        stave(colors, ob)
    elif "gathered ochre" in ob.name or "grained bracer" in ob.name:
        swap(0, "deep")
    elif "Garrison belt" in ob.name:
        for v in ob.data.vertices:
            v.co.y = -0.049 + (v.co.y + 0.049) * 1.14
            v.co.x *= 1.073
            v.co.z -= 0.031
    elif "Parted tabard" in ob.name or "Undercoat" in ob.name:
        for v in ob.data.vertices:
            v.co.z -= max(0, 0.941 - v.co.z) * (0.312 + 0.121 * sin(v.co.x * 31))
            v.co.x *= 1.074
    elif "Turned boot" in ob.name or "Leather shoe" in ob.name:
        for i, m in enumerate(ob.data.materials):
            if "Oxblood" in m.name:
                swap(i, "bark")
    elif "quiver" in ob.name:
        # Keep the shared shaft and vane slots. Increase carried height and fan the tails.
        swap(0, "deep")
        swap(9, "cream")
        ids = {i for face in ob.data.polygons if face.material_index == 6 for i in face.vertices}
        for i in ids:
            ob.data.vertices[i].co.y += 0.006
        for v in ob.data.vertices:
            s = max(0, v.co.z - 1.348)
            v.co += V((-0.066 - 0.202 * s, 0.069, 0.011 + 0.419 * s))
    elif "Field pouch" in ob.name:
        ob.location += V((-0.011, -0.025, -0.013))
