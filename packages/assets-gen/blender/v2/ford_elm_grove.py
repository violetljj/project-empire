"""White elm habit: fluted roots, a long vase-shaped fork, loose sprays of blossom."""
from math import cos, sin, tau
from ford_botany import crown


def radial(p, a, r, h=0.):
    return p[0]+cos(a)*r, p[1]+sin(a)*r, p[2]+h


def twig(k, path, sides, bark):
    # Horizontal growth rings keep forks joined as they turn up to the light.
    rings = [[radial(p, tau*i/sides, r) for i in range(sides)] for p, r in path]
    for base, top in zip(rings, rings[1:]):
        for i in range(sides):
            k.panel([base[i-1], base[i], top[i], top[i-1]], bark[i % len(bark)])


def spray(k, rng, p, r, h, side, light, flecks=0):
    """A scallop of leaves with a ragged skirt and an uneven, sunlit crown."""
    if r>.07:
        variant={'herb':6,'blossom':5,'sage':5 if side=='sage' else 7}.get(light,4)
        crown(k,rng,p,r,h,variant)
        return
    a = rng.random()*tau
    top = radial(p, a, .18*r, h*.79)
    bottom = radial(p, a+2., .13*r, -.68*h)
    ring = [radial(p, a+i*tau/6, rng.uniform(.74,1.21)*r, rng.uniform(-.4,.43)*h)
            for i in range(6)]
    for i, pt in enumerate(ring):
        k.panel([ring[i-1], pt, top], light if rng.random() < .83 else side)
        k.panel([pt, ring[i-1], bottom], side)
    for i in range(flecks):
        # Small paired leaflets, tilted off the sides of the canopy.
        q = ring[i*2%6]
        t = a+i*tau/3
        tip = radial(q, t, .31*r, rng.uniform(.24,.56)*h)
        left = radial(q, t+1.3, .21*r, .39*h)
        right = radial(q, t-1.3, .21*r, .19*h)
        k.panel([q, right, tip, left], light)


def elm(k, rng, root, h, specimen=False):
    # Limb distances are fractions of height, not a uniform mesh scale:
    # terrace trees have shorter arms to avoid touching the gallery.
    bark = ('cut','chalk','plaster','chalk','stone','chalk')
    angle = rng.uniform(0.,tau)
    def point(a, r, z):
        p = radial(root,a,r*h,z*h)
        return p if specimen else (p[0],root[1]+(p[1]-root[1])*.49,p[2])
    waist = point(angle, .025, .193)
    fork = point(angle+2.6,.022,.305 if specimen else .38)
    leader = point(angle+.6,.048,.615)
    twig(k, [(root,.084*h), (waist,.046*h), (fork,.057*h), (leader,.029*h),
             (point(angle,.065,.93),.009*h)], 9 if specimen else 6, bark)
    for i in range(9 if specimen else 4):
        t = angle+i*tau/(9 if specimen else 4)
        twig(k, [(point(t,.158,.001),.017*h), (point(t+.14,.072,.042),.036*h),
                 (waist,.021*h)], 5 if specimen else 3, bark)
    count = 17 if specimen else 7
    for i in range(count):
        t = angle+i*2.4
        f = i/(count-1)
        reach = (.458-.303*f if specimen else .415-.275*f) + rng.uniform(-.028,.028)
        z = .62+.32*f+rng.uniform(-.037,.037)
        base = fork if f<.66 else leader
        knee = point(t+.17, reach*.44, z-(.223 if specimen else .151))
        bud = point(t, reach, z)
        twig(k, [(base,(.034 if specimen else .024)*h), (knee,.019*h), (bud,.006*h)],
             6 if specimen else 4, bark)
        for j in range(3 if specimen else 1):
            tt = t+(-.5 if not j else j*.31)
            elbow = point(tt, reach*.74, z-.053)
            end = point(tt, reach*.88, z+.036)
            twig(k, [(knee,.013*h), (elbow,.008*h), (end,.003*h)], 4, bark)
            spray(k,rng,end,.099*h,.061*h,'sage','blossom',2)
        # A canopy is built from tiers of overlapping sprays. Deeper olive
        # shadows under the tips keep the blossom distinct from the bark.
        spray(k,rng,bud,.113*h,.069*h,'leaf','sage')
        n = 8 if specimen else 4
        for j in range(n):
            u = j*2.4+t
            r = .12*(j/n)**.5
            q = radial(bud,u,r*h,(.069-.52*r+rng.uniform(-.015,.018))*h)
            shade = 'sage' if j < n*.58 else 'turf'
            spray(k,rng,q,rng.uniform(.041,.078)*h,.043*h,shade,
                  'blossom' if rng.random()<.78 else 'sage',3 if specimen else 1)


def bouquet(k,rng,p,r,pigment):
    """Low cushion herbs, with foxglove and upright silver spires mixed in."""
    crown(k,rng,p,r,1.32*r,6 if pigment=='herb' else 7 if pigment in ('gold','sage') else 4)
    phase = rng.random()*tau
    for i in range(2):
        a = phase+2.4*i
        bud = radial(p,a,r*.35,r*rng.uniform(.66,1.27))
        tip = radial(bud,a,r*.34,rng.uniform(.29,.66)*r)
        left = radial(bud,a+1.57,r*.16)
        right = radial(bud,a-1.57,r*.16)
        front = radial(bud,a,.16*r,.07*r)
        for b,c in ((right,front),(front,left),(left,right)):
            k.panel([p,c,b],'leaf')
            k.panel([b,c,tip],pigment)
