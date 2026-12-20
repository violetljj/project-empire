"""Trailing thyme and grape ivy spilling over Hearthford's gallery rail."""
from math import pi, sin
from random import Random

from ford_botany import card


# Centre, spread, lowest point below the deck, occasional blossom. Leave
# a long rest over narrow arches and a clear view of the bell and dyers.
# Stores carry a moving sample over the centre and a flag to the right.
PATCHES = {
    ('arch', 2): ((.64, .54, .34, 7),),
    ('arch', 3): ((-1.19, .48, .47, 4), (-.69, .41, .08, 7), (.85, .61, .22, 5)),
    ('arbor', 1): ((-.16, .50, .31, 6),),
    ('arbor', 2): ((-.57, .74, .59, 6), (.46, .43, .13, 7)),
    ('arbor', 3): ((-.94, .65, .26, 5), (.26, .49, .20, 6), (.93, .89, .64, 6)),
    ('sheaf', 2): ((-.804, .32, .44, 4), (-.37, .46, .07, 5)),
    ('granary', 2): ((.30, .42, .085, 7),),
    ('herbal', 2): ((-.79, .33, .31, 6), (-.29, .54, .086, 4)),
}


def build(k, w, z, variant):
    patches = PATCHES.get((variant, w), ())
    rng = Random(895*w + sum(map(ord, variant)))
    r = rng.uniform
    for x, spread, drop, bloom in patches:
        # Root the crown in the bed, folding it over the lip in a shallow
        # fan. Bend each card within the original stone cornice envelope,
        # since the exporter derives the anchor from the mesh extrema.
        def leaves(cx, low, high, width, dye, depth, slope, lean, tint):
            card(k, (cx, 0., z+low), width, high-low, 0., dye, lean, tint)
            skew = r(-.005,.005)
            k.verts[-4:] = [
                (max(-w*.5+.007, min(w*.5-.007, u)),
                 depth + (slope if i>=2 else 0.) + (skew if i in (0,3) else -skew), h)
                for i,(u,_,h) in enumerate(k.verts[-4:])
            ]

        count = 3 if spread<.45 else (5 if spread>.65 else 4)
        drift = r(-.075,.075)
        for i in range(count):
            t = (i+.5)/count
            cx = x+spread*(t-.5)
            width = spread/count*r(1.47,1.94)
            dye = bloom if i%3==1 else 4
            leaves(cx,.238,r(.371,.516),width,dye,-.966,r(.116,.23),r(-.061,.054),r(.86,1.08))
            # A few sunlit tips turn sideways across the crown.
            leaves(cx,.193,r(.344,.443),width*.99,4,-.979,r(.026,.055),drift,r(.88,1.03))
            # Let one runner outgrow its neighbours. Overlap the next
            # tuft before the previous sprite narrows into its cutout.
            length = drop*(.22+.78*sin(t*pi)**2)*r(.62,.91)
            if i==count//2:
                length=drop
            sections = 1 if length<.12 else (3 if length>.34 else 2)
            for j in range(sections):
                u,v = j/sections, (j+1)/sections
                low = .23-v*(length+.23)
                high = .32-u*(length+.23)
                dx=drift if drop<.30 or variant in ('arch','arbor') else drift*.36
                leaves(cx+dx*v,low,high,width*(1.14-.53*v),4 if j else dye,
                       -.979+r(0.,.004),r(-.001,.003),-dx/sections,r(.84,1.04))
