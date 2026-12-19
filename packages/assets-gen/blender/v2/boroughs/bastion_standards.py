"""Rod-hung military colours. A stiff embroidered panel between two loose pleats."""
from math import cos, sin, pi, tau


def badge(style, motif):
    """The eight field badges, in local cloth coordinates with positive Y upward."""
    if style == 'west_europe':
        # Broad-armed cross. One winding, not two intersecting ribbons.
        motif([(-.23, 1), (-.23, .24), (-.93, .24), (-.93, -.18),
               (-.23, -.18), (-.23, -1), (.23, -1), (.23, -.18), (.93, -.18),
               (.93, .24), (.23, .24), (.23, 1)])
    elif style == 'steppe_nomad':
        for lift in (-.95, -.09):
            motif([(-1, lift), (0, .57+lift), (1, lift), (1, .46+lift),
                   (0, 1.03+lift), (-1, .46+lift)])
    elif style == 'nordic_viking':
        motif([(-.96, .96), (-.87, -.19), (0, -.99), (.87, -.19), (.96, .96),
               (.43, .43), (.51, -.07), (0, -.46), (-.51, -.07), (-.43, .43)])
    elif style == 'byzantine_med':
        motif([(-.074, -1), (.074, -1), (.074, .77), (0, 1), (-.074, .77)])
        for s in (-1, 1):
            half = [(.20, -.73), (.72, -.39), (.92, .09), (.47, -.14),
                    (.88, .41), (.20, .84)]
            motif([(s*x, y) for x, y in half][::s])
    elif style == 'meso_sun':
        motif([(.55*cos(i*pi/6), .55*sin(i*pi/6)) for i in range(12)])
        for i in range(4):
            a, b = cos(i*pi/2), sin(i*pi/2)
            motif([(x*a-y*b, y*a+x*b)
                   for x,y in [(-.20, .66), (.20, .66), (.20, 1), (-.20, 1)]])
    elif style == 'desert_oasis':
        def crescent(t, inner):
            return .48-(1.-t*t)*(.97 if inner else 1.46), t*.96

        half = [i/5 for i in range(-5, 6)]
        motif([crescent(t, True) for t in half]+[crescent(t, False) for t in half[-2:0:-1]])
        motif([(.20, -.24), (.68, -.24), (.68, .24), (.20, .24)])
    elif style == 'east_asia':
        motif([(r*cos(i*pi/8), r*sin(i*pi/8)) for i in range(16)
               for r in [.31 if i % 2 else .65 if i % 4 else 1.]])
    elif style == 'ironforge_guild':
        for i in range(8):
            a, b = cos(i*tau/8), sin(i*tau/8)
            # Intersect the eight teeth at exact half-pitches. Only the diagonal
            # ones need an extra vertex to cut the square axle hole.
            q = 2**.5 - 1
            tooth = [(.30,-.30*q), (.68,-.68*q), (.68,-.158), (.98,-.158),
                     (.98,.158), (.68,.158), (.68,.68*q), (.30,.30*q)]
            if i % 2:
                tooth.append((.30*2**.5, 0.))
            motif([(x*a-y*b, y*a+x*b) for x,y in tooth])
    else:
        raise ValueError(style)


def standard(k, style, at, w, h, axis=(1., 0.)):
    """at: centre of the horizontal rod. Two lugs reach 135 mm back into the wall."""
    x, y, z = at
    ux, uy = axis

    def point(u, outward, rise):
        return x+u*ux+uy*outward, y+u*uy-ux*outward, z+rise

    reach = w*.5+.054
    # Set the tenon back inside each ferrule: no coplanar end-grain in the cap.
    k.beam(point(.013-reach, 0, 0), point(reach-.013, 0, 0), .036, .036, 'oak')
    for s in (-1, 1):
        a = s*w*.34
        k.beam(point(a, -.135, 0), point(a, .017, 0), .051, .045, 'tar')
        k.beam(point(a, -.117, -.087), point(a, -.027, 0), .033, .034, 'oak')
        k.beam(point(reach*s, 0, 0), point((reach-.037)*s, 0, 0), .052, .052, 'gold')
        k.beam(point(a, .017, .026), point(a, .017, -h*.069), w*.091, .012, 'linen')

    # The selvage buckles round the lugs. The central embroidered facing has one
    # flat, raked plane, so the crest can follow the cloth without a depth fight.
    def fabric(u, v):
        f = max(0., (abs(u)-.30)/.2)
        sway = min(1., max(0., (v-.694)/.306))
        fold = f*sin(8.9*f+v*1.78+u*2.9)*(.016+.009*v)
        if style in ('nordic_viking', 'byzantine_med', 'east_asia'):
            hem = .165*max(0., 1.-abs(u)*3.35)
        elif style in ('west_europe', 'meso_sun', 'desert_oasis'):
            hem = .121*abs(u)*2.
        else:
            hem = .073*abs(sin(u*6.283))
        return point(w*(u+(.009+u*.036)*sway), .012+.036*v+fold,
                     -h*(v-sway*hem-.016*sway*(.5-u)))

    xs = (-.5, -.43, -.35, -.30, 0., .30, .35, .43, .5)
    ys = (.053, .18, .69, .866, .907, .984)
    for a, b in zip(xs, xs[1:]):
        for j, (p, q) in enumerate(zip(ys, ys[1:])):
            k.sheet([fabric(a,p), fabric(a,q), fabric(b,q), fabric(b,p)],
                    'honey' if j == 3 else 'team')

    def motif(points):
        scale = min(.276*w, .235*h)
        k.panel([point(a*scale, .019+.036*(.434-b*scale/h), b*scale-.434*h)
                 for a, b in points], 'linen')
    badge(style, motif)
