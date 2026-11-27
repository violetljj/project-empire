"""Saddle, stride and combat beats fitted to the actual hoof surfaces (24 fps)."""
from math import acos, atan2, cos, degrees, hypot, pi, radians, sin, sqrt, tau

from mathutils import Vector


# Rear hoof, diagonal pair, leading fore: the asymmetric three-beat canter.
BEATS = (("Hind.R", 0.), ("Hind.L", .275), ("Front.R", .275), ("Front.L", .55))


def hoof_binds(p):
    mesh = next(o for o in p.rig.children if o.type == "MESH")
    binds = {}
    for name, _ in BEATS:
        lower = name + ".lower"
        group = mesh.vertex_groups[lower].index
        foot = [v.co for v in mesh.data.vertices if any(w.group == group and w.weight > .5 for w in v.groups)]
        hip, knee = (p.bones[b].bone.head_local for b in (name, lower))
        depth = hip.z - min(v.z for v in foot)
        sole = [v for v in foot if v.z < hip.z - .90 * depth]
        center = sum(sole, Vector()) / len(sole)
        binds[name] = hip, knee, center, sole, depth
    return binds


def plant(p, name, f, bind, pitch, surge, heave, offset, clearance, fold=None):
    """Solve sagittal reach at the sole centre and height at its lowest rolled edge."""
    hip, knee, center, sole, _ = bind
    pivot = p.bones["Withers"].bone.head_local
    c, s = cos(radians(pitch)), sin(radians(pitch))
    hy = pivot.y + c*(hip.y-pivot.y) - s*(hip.z-pivot.z) + surge
    hz = pivot.z + s*(hip.y-pivot.y) + c*(hip.z-pivot.z) + heave

    dy, dz = center.y + offset - hy, clearance - hz
    if fold is None:
        # Let the long stride open and fold the knee rather than compressing the
        # whole leg. Keep a small contact bend when a hoof rolls over its toe.
        uy, uz = knee.y-hip.y, knee.z-hip.z
        ly, lz = center.y-knee.y, center.z-knee.z
        upper, lower = hypot(uy, uz), hypot(ly, lz)
        interior = atan2(uy*lz-uz*ly, uy*ly+uz*lz)
        centre_height = dz + center.z - min(v.z for v in sole)
        limit = sqrt(max(0., ((upper+lower)*1.012)**2 - centre_height**2))
        dy = max(-limit, min(limit, dy))
        cosine = (dy*dy + centre_height**2 - upper**2 - lower**2)/(2*upper*lower)
        angle = degrees(acos(max(-1., min(1., cosine))))
        hinge = (angle if name.startswith("Front") else -angle) - degrees(interior)
        fold = max(0., min(78., hinge)) if name.startswith("Front") else min(0., max(-78., hinge))
    shin = radians(fold)
    c, s = cos(shin), sin(shin)
    uy, uz = knee.y - hip.y, knee.z - hip.z

    def bent(v):
        y, z = v.y - knee.y, v.z - knee.z
        return uy + c*y - s*z, uz + s*y + c*z

    cy, cz = bent(center)
    corners = [bent(v) for v in sole]
    # a=scale*cos(angle), b=scale*sin(angle). The loaded heel/toe can change
    # as it rolls, so select the support corner against the newly solved angle.
    a, b = 1., 0.
    prior = None
    for _ in range(4):
        corner = min(corners, key=lambda yz: b*yz[0] + a*yz[1])
        if corner == prior:
            break
        prior = corner
        sy, sz = corner
        det = cy*sy + cz*sz
        a, b = (dy*sy + cz*dz)/det, (cy*dz - sz*dy)/det
    stretch = hypot(a, b)
    p.key(name, "scale", f, (stretch,)*3)
    p.turn(name, f, degrees(atan2(b, a)) - pitch)
    p.turn(name + ".lower", f, fold)


def canter(p, kind):
    cart = kind == "trade_cart"
    bow = "UpperString" in p.bones or "BowGrip" in p.bones
    size = .34 if cart else 1.
    binds = hoof_binds(p)
    for i in range(73 if cart else 25):
        t, f = (i % 24)/24, i + 1
        a = tau*t
        pitch = -5.75*cos(a - .5)
        surge = -size*.018*sin(a)
        heave = size*(-.020 + .016*(1 - cos(a)))
        flight = size*.037*sin(pi*(t - .85)/.15)**2 if t > .85 else 0.
        p.move("Withers", f, y=surge, z=heave + (flight if cart else 0.))
        if not cart:
            p.move("Root", f, z=flight)
        p.turn("Withers", f, pitch)
        p.turn("HorseHead", f, 13*sin(a - .97), 0, 2.4*cos(a))
        p.turn("Tail", f, -9-13*cos(a - .8), 0, 25*sin(a - 1.05))
        for name, beat in BEATS:
            u = (t - beat) % 1
            lift = sin(pi*(u-.30)/.70) if u > .30 else 0.
            depth = binds[name][-1]
            # The loaded hoof sweeps backwards relative to the moving body.
            # During recovery it clears the ground and passes its opposite leg.
            reach = depth*.43*sin(tau*(u-.15))
            goal = depth*.17*lift**1.6
            plant(p, name, f, binds[name], pitch, surge, heave, reach, goal)
        if cart:
            continue
        # Rider and stirrup joints are siblings. Move them together; the hands
        # and all bow fittings inherit a single rotating chest reference.
        post = .5 - .5*cos(a - .49)
        p.move("Chest", f, y=-.012*post, z=.025*post)
        p.turn("Chest", f, 9-1.38*pitch, 2*cos(a - .40), -3.7*sin(a))
        p.turn("Head", f, -5+.48*pitch, -1.1*cos(a - .40), 2.3*sin(a))
        for side in ("L", "R"):
            p.move("Thigh."+side, f, y=-.012*post, z=.025*post)
            p.turn("Thigh."+side, f, -6*post)
            p.turn("Shin."+side, f, 10*post)
        if not bow:
            # The rein hand gives as the nose dips; the elbow absorbs most of
            # the arc. The heavier weapon trails the shoulder by a later beat.
            give = cos(a-.56)
            p.turn("Arm.L", f, 3.8*give, 0, .8*sin(a))
            p.turn("Fore.L", f, -3.1*cos(a-.78))
            # The scout's sword has its own Chest socket in the riding clip.
            if "Sword" not in p.bones:
                p.turn("Arm.R", f, 5.2*cos(a-.84), 1.4*sin(a-.60))
                p.turn("Fore.R", f, -3.7*cos(a-1.12))


def mounted_idle(p, kind):
    """A breathing flank, a delayed tail swish and a single paw returning to its mark."""
    size = .34 if kind == "trade_cart" else 1.
    binds = hoof_binds(p)
    for i in range(73):
        t, f = i/72, i+1
        breath = (1-cos(2*tau*t)) * .5
        shift = sin(tau*t)
        snort = sin(pi*(t-.19)/.18)**2 if .19 < t < .37 else 0.
        swish = sin(tau*(t-.45)/.27) * sin(pi*(t-.45)/.27)**2 if .45 < t < .72 else 0.
        paw = sin(pi*(t-.57)/.29)**2 if .57 < t < .86 else 0.
        pitch = -1.75*breath - 1.4*paw
        surge, heave = .005*size*shift, size*(.007*breath - .004*paw)
        p.move("Withers", f, y=surge, z=heave)
        p.turn("Withers", f, pitch)
        p.turn("HorseHead", f, 6*breath-7.5*snort, 2.4*snort, -5.3*shift)
        p.turn("Tail", f, 3.7*breath-6*swish, 0, 6*shift+33*swish)
        for name, bind in binds.items():
            lifted = paw if name == "Front.L" else 0.
            fold = (2.5*breath + 21*lifted) * (1 if name.startswith("Front") else -1)
            plant(p, name, f, bind, pitch, surge, heave,
                  -.046*size*lifted, .062*size*lifted, fold)


def mounted_attack(p, kind, keys):
    """Horse braces and rider closes the stirrups on the original weapon contact clock."""
    binds = hoof_binds(p)
    for (start, wa, ha), (end, wb, hb) in zip(keys, keys[1:]):
        for f in range(start, end + (end == keys[-1][0])):
            t = (f-start)/(end-start)
            t = t*t*(3-2*t)
            wind, hit = wa+(wb-wa)*t, ha+(hb-ha)*t
            pitch = -6*wind + 5*hit
            surge, heave = .022*wind - .041*hit, .010*wind - .017*hit
            p.move("Withers", f, y=surge, z=heave)
            p.turn("Withers", f, pitch)
            p.turn("HorseHead", f, -10*wind+11*hit, -2.2*wind, -4*wind+5*hit)
            p.turn("Tail", f, -7*wind+10*hit, 0, 17*wind-24*hit)
            for name, bind in binds.items():
                front = name.startswith("Front")
                lead = name == "Front.L"
                lift = max(0., wind) * (.076 if lead else .018 if front else 0.)
                # The lead hoof lands ahead of its bind mark and withdraws during
                # recovery. The rear pair stay planted to carry the rider's weight.
                advance = -.045*wind-.055*hit if lead else .008*wind if front else 0.
                fold = (24 if lead else 11)*wind + 5*hit if front else -8*wind-3*hit
                plant(p, name, f, bind, pitch, surge, heave, advance, lift, fold)
            if "Chest" in p.bones:
                p.move("Chest", f, y=.007*wind-.022*hit, z=-.012*wind+.007*hit)
                for side, sign in (("L", -1), ("R", 1)):
                    p.move("Thigh."+side, f, y=.007*wind-.018*hit, z=-.012*wind+.007*hit)
                    p.turn("Thigh."+side, f, -5*wind+4*hit, sign*(2*wind+3.5*hit))
                    p.turn("Shin."+side, f, 9*wind-7*hit)
