"""Rock-space limestone bedding and cipollino. Bake once, not per pixel at runtime."""

import numpy as np

from nature_ore import Strata, clamp, mix


def carbonate(x, y, z, rich):
    stone = Strata(x, y, z, 253 if rich else 502)
    cloud, sand, grit = stone.cloud, stone.grain, stone.dust
    smoke = .58*x + .36*y + .64*z + .083*cloud + .021*sand + .005*grit
    fold = stone.warp + .03*stone.field(6, 13)
    cut = stone.seam(smoke + .01*sand, .231, .007) * clamp(.85 - .68*cloud)
    cracks = stone.seam(fold + .005*sand, .077, .0049) * clamp(.67 + .70*cloud)
    dust = clamp((.131 - z)*7.4 - .28*cloud)
    if rich:
        # A single deep ribbon that curls round the stone. The fine pale
        # stringer in its centre survives the weathering of the softer rim.
        wave = .625*x - .302*y + .36*z + .108*stone.field(4, 5) + .021*sand
        quartz = stone.seam(wave-.016, .352, .0075)
        wide = stone.seam(wave, .352, .037 + .021*clamp(cloud + .1))
        fork = stone.seam(wave+.063*cloud + .052*fold, .176, .009)
        core = stone.seam(wave, .352, .009)
        smoke = clamp(.35*wide + .639*core + .51*fork + .50*cut + .145*cracks - .49*quartz)
        pigment = mix((.863,.862,.825), (.121,.209,.284), smoke)
        pigment = mix(pigment, (.612,.465,.282), .43*wide*clamp(.93*cloud + .25*sand))
        pigment *= (1. + .075*cloud + .052*sand + .064*grit)[:, None]
        relief = .063*grit + .077*sand - .157*cut - .15*cracks - .18*smoke + .092*quartz
        rough = .525 + .14*grit + .185*smoke
    else:
        # Bedding planes sink into a colder, darker substrate. Wisps of
        # ochre marl break up the blue chalk without looking like ore.
        coarse = stone.seam(fold, .166, .012)
        ripple = stone.seam(fold-.018, .166, .014)
        chip = stone.seam(.77*x-.18*y+.501*z+.04*sand, .27, .008)
        blocks = stone.field(14, 9)
        joints = clamp(.536*coarse + .382*cracks + .57*cut + .27*chip*clamp(.47+.57*cloud))
        dry = clamp(.564 + .41*blocks + .37*sand + .26*cloud)
        chalk = mix((.378,.462,.514), (.788,.808,.808), dry)
        tone = .997 + .088*cloud + .11*grit + .116*ripple - .796*joints
        pigment = chalk * tone[:, None]
        marl = clamp(.32 + .77*cloud + .221*sand - .36*grit)
        pigment = mix(pigment, (.655,.555,.402), marl*(.27 + .11*blocks))
        relief = .119*grit + .099*blocks + .084*sand - .596*joints + .106*ripple
        rough = .76 + .11*grit + .28*joints
    pigment = mix(pigment, (.277,.259,.213), dust*.74)
    pigment *= (1.+.045*stone.freckle)[:, None]
    return pigment, rough, np.zeros_like(z), relief + .052*stone.freckle
