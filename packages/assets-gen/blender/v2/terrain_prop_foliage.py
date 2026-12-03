"""River reeds, tall meadow grass and woody undergrowth, with authored wind weights."""

from math import cos, sin, sqrt, tau
from random import Random

from mathutils import Vector

from terrain_prop_materials import fiber
from terrain_prop_mesh import blade, stem


def axis(angle):
    return Vector((cos(angle), sin(angle), 0))


def reed_clump(variant):
    rng = Random(24011 + 193*variant)
    green = fiber("Reed leaf", (.22,.26,.13), (.43,.47,.22))
    straw = fiber("Bleached reed blade", (.32,.25,.13), (.60,.52,.30))
    cane = fiber("Reed cane", (.23,.24,.11), (.44,.42,.22), two_sided=False)
    plume = fiber("Dry reed plume", (.34,.26,.16), (.55,.44,.28), two_sided=False)
    for i in range(13 + variant):
        angle = i*2.39996 + .25*variant
        spread = .28*sqrt(i/15)
        root = axis(angle) * spread
        root.y *= (.70,1.05,.79)[variant]
        root.z = .006
        fallen = i in (3, 8, 11)
        heading = axis(angle + rng.uniform(-.55,.70))
        if variant == 1:
            heading = (heading + Vector((.7,.17,0))).normalized()
        high = rng.uniform(.66,1.10) * (.38 if fallen else 1)
        drift = rng.uniform(.095,.26) * (1.96 if fallen else 1)
        knee = root + .34*drift*heading + Vector((0,0,.52*high))
        tip = root + drift*heading + Vector((0,0,high))
        radius = rng.uniform(.007,.012)
        stem("Knuckled reed cane", (root,knee,tip), (radius,.77*radius,.43*radius), (0,.48,.85), cane)
        plume_axis = (tip-knee).normalized()
        stem("Tapered river reed plume", (tip, tip+.042*plume_axis+.013*heading, tip+.124*plume_axis+.044*heading),
             (.011,.027 if i % 3 else .022,.0038), (.85,.93,1), plume)
        for side, attach in ((-1,.30),(1,.62)):
            side_dir = axis(angle + side*rng.uniform(.7,1.60))
            start = root.lerp(knee, attach/.52) if attach < .52 else knee.lerp(tip, (attach-.52)/.48)
            length = rng.uniform(.16,.33) * (1.13 if side<0 else .89)
            a = start + .32*length*side_dir + Vector((0,0,.29*length))
            b = start + .65*length*side_dir + Vector((0,0,.27*length))
            c = start + length*side_dir + Vector((0,0,-.08*length if fallen else .09*length))
            blade("Bending reed leaf", (start,a,b,c), (.009,.021,.014), (attach,.62,.81,1),
                  axis(angle + side*1.08 + 1.22), straw if fallen or i % 6 == 1 else green)


def tall_grass_clump(variant):
    rng = Random(25531 + 311*variant)
    leaf = fiber("Meadow grass", (.20,.24,.125), (.44,.46,.24))
    age = fiber("Faded grass", (.28,.25,.14), (.55,.49,.29))
    seed = fiber("Meadow seed panicle", (.29,.245,.13), (.57,.50,.30), two_sided=False)
    n = 24 + variant*2
    for i in range(n):
        angle = i * 2.39996 + variant*.63
        d = sqrt(i/n)
        root = axis(angle) * (.24+.017*variant)*d
        root.y *= (1.00,.62,1.18)[variant]
        root.z = .004
        sweep = axis(angle + rng.uniform(-.55,.55))*.65 + Vector((.21*variant,-.11,0))
        height = rng.uniform(.33,.58) * (1 - .27*d)
        curl = rng.uniform(.14,.30)*(d+.26)
        m = root + .22*curl*sweep + Vector((0,0,.46*height))
        upper = root + .61*curl*sweep + Vector((0,0,.88*height))
        tip = root + curl*sweep + Vector((0,0,height * (.90 if i % 3 else .73)))
        width = rng.uniform(.012,.023)
        blade("Folded meadow grass", (root,m,upper,tip), (.30*width,width,.60*width), (0,.39,.75,1),
              axis(angle+1.13), age if i % (4-variant) == 1 else leaf, ridge=.32)
        if i % 4 == 0:
            head = tip + .041*sweep + Vector((0,0,.036))
            stem("Drooping seed stalk", (root,upper,head), (.0046,.0030,.0021), (0,.66,.90), seed, sides=3)
            for j, offset in enumerate((-.015,.012)):
                end = head + (.028+.009*j)*sweep + Vector((offset,-offset,.022-.012*j))
                stem("Heavy meadow seeds", (head,head.lerp(end,.51),end), (.004,.013,.003), (.90,.96,1), seed, sides=3)


def island_edge_shrub(variant):
    rng = Random(28417 + 271*variant)
    leaf = fiber("Woodland edge leaves", (.16,.22,.095), (.36,.42,.205))
    tender = fiber("New shrub growth", (.22,.27,.12), (.46,.50,.26))
    bark = fiber("Dry shrub bark", (.20,.164,.10), (.37,.32,.21), two_sided=False)
    for i in range(7 + variant):
        a = i*2.39996 + .54*variant
        away = axis(a)
        lash = axis(a+1.25)
        foot = .09*away + Vector((0,0,.009))
        height = rng.uniform(.46,.77) * (1 -.09*variant)
        spread = rng.uniform(.28,.44) * (1 + .12*variant)
        knee = foot + .27*spread*away + Vector((0,0,.42*height))
        top = foot + spread*away + Vector((0,0,height))
        tip = top + .09*away + Vector((0,0,-.052))
        stem("Forked woody shrub stem", (foot,knee,top,tip), (.016,.012,.006,.0027), (0,.25,.74,1), bark)
        for j in range(8):
            rate = .37 + .084*j
            start = knee.lerp(top, rate)
            side = -1 if j % 2 else 1
            reach = away*rng.uniform(.04,.09) + side*lash*rng.uniform(.08,.15)
            rise = rng.uniform(-.035,.075) + .012*variant
            stop = start + reach + Vector((0,0,rise))
            middle = start.lerp(stop,.55) + Vector((0,0,.025))
            width = rng.uniform(.026,.055)
            blade("Pointed leaf on the shrub fringe", (start,middle,stop), (.22*width,width),
                  (.33+.48*rate,.79,1), (away*.77 + lash*.63).normalized(),
                  tender if (i+j+variant) % 5<2 else leaf, ridge=.24)
        offset = (0.12 + .02*variant)*lash
        outer = knee.lerp(top,.53) + offset + Vector((0,0,.10))
        stem("Fine branching shrub tip", (knee, knee.lerp(outer,.54), outer), (.007,.004,.002), (.26,.61,1), bark, sides=3)
        for sign in (-1,1):
            back = outer + sign*.085*away + .037*lash + Vector((0,0,-.034))
            blade("Tender leaf at a branch fork", (outer.lerp(knee,.20),outer,back), (.016,.035), (.60,.83,1), lash, tender)
