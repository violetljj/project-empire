"""Remounts at rest, separate from the animated cavalry. Local +X is the nose.

A compact fitted coat, a visible gap under the neck, heel of the hock behind
the stifle and a distinct hoof wall matter even when a mount is 45 px long.
"""
from math import cos, sin, tau


def horse(k, xy, heading, scale, coat, *, relaxed=False, cloth=None):
    c, s = cos(heading)*scale, sin(heading)*scale
    mane = 'mane'

    def p(x, y, z):
        return xy[0]+x*c-y*s, xy[1]+y*c+x*s, .035+scale*z

    def rod(a, b, r, mat):
        k.beam(p(*a), p(*b), r*scale, r*scale, mat)

    def loft(n, sections, mat, axis='up'):
        rings = []
        for x, y, z, w, depth in sections:
            ring = []
            for j in range(n):
                u = w*cos(j*tau/n)
                v = depth*sin(j*tau/n)
                if axis == 'up':
                    ring.append(p(x+u, y+v, z))
                elif axis == 'forward':
                    ring.append(p(x, y+u, z+v))
                else:
                    ring.append(p(x+.8*v, y+u, z+.6*v))
            rings.append(ring)
        k.panel(rings[0][::-1], mat)
        for a, b in zip(rings, rings[1:]):
            k.join(a, b, mat)
        k.panel(rings[-1], mat)

    # Barrel, croup, withers. The flank tucks up ahead of the haunch.
    loft(10, [(x, 0, z, width, height) for x, z, width, height in [
        (-.492,.673,.073,.107),(-.431,.682,.154,.186),(-.324,.69,.187,.201),
        (-.187,.673,.169,.159),(-.049,.65,.19,.193),(.085,.655,.196,.207),
        (.208,.675,.177,.213),(.311,.683,.149,.196),(.394,.7,.088,.145)]],
        coat, 'forward')
    # The off hind hoof rests farther forward, with one stifle flexed.
    for side in (-1,1):
        y = .108*side
        for fore in (True, False):
            offset = side*.041 if fore else side*(-.07 if relaxed else .046)
            ankle = (.257 if fore else -.363)+offset
            knee = (.231 if fore else -.386)+offset*.64
            upper = .207 if fore else -.291
            sock = 'grey_mare' if (side > 0) != fore and coat != 'grey_mare' else mane
            loft(6, [(ankle+.029,y,0,.063,.044), (ankle+.013,y,.058,.042,.033)], mane)
            loft(6, [(ankle+.013,y,.052,.038,.03), (ankle-.008,y,.099,.041,.038),
                     (ankle,y,.18,.029,.026)], sock)
            loft(6, [(ankle,y,.171,.029,.025), (knee,y,.311,.049,.036),
                     (knee+.004,y,.35,.047,.042), (upper,y,.478,.081,.061),
                     (upper-.004 if fore else -.351,y*.89,.593,.128,.09),
                     (.264 if fore else -.342,y*.84,.729,.114,.079)], coat)
    for y in (-.026, .026):
        loft(6, [(-.653+y, y*1.61, .234, .014,.009),(-.606, y*1.33,.37,.047,.031),
                 (-.556,y,.635,.042,.027),(-.499,y,.783,.067,.033),
                 (-.408,y,.83,.041,.033)], mane)

    # Two poses use different curves through neck, poll and head. Neither
    # detaches the jaw or bends an already-finished model to reach a manger.
    if relaxed:
        neck = [(.198,.59,.118,.102),(.331,.701,.172,.149),(.443,.772,.174,.126),
                (.557,.832,.137,.095),(.647,.857,.087,.081)]
    else:
        neck = [(.191,.611,.123,.107),(.252,.756,.176,.144),(.308,.921,.146,.12),
                (.377,1.058,.117,.082),(.451,1.101,.081,.068)]
    loft(9, [(x,0,z,r,t) for x,z,r,t in neck], coat)
    loft(7, [(x-r+.014,0,z+.01,.051,.055) for x,z,r,t in neck[1:]], mane)
    x, z = neck[-1][:2]

    def face(t, y=0, h=0):
        return x+.6*t+.8*h, y, z-.8*t+.6*h

    loft(8, [(*face(t, h=h), w, d) for t, h, w, d in [
        (-.054,.0,.072,.061),(.028,.012,.107,.121),(.116,.015,.1,.113),
        (.226,.043,.073,.075),(.308,.049,.068,.069)]], coat, 'down')
    loft(7, [(*face(t, h=.047), w, d) for t,w,d in
             [(.293,.07,.072),(.341,.073,.069),(.376,.054,.043)]], 'shade', 'down')
    loft(8, [(*face(t, h=.043), w, d) for t,w,d in
             [(.223,.081,.085),(.246,.08,.083)]], 'gold', 'down')
    for a in (-1, 1):
        loft(5, [(x-.016,a*.051,z+.05,.046,.034), (x-.021,a*.065,z+.122,.035,.026),
                 (x+.017,a*.088,z+.193,.006,.003)], coat)
        rod(face(.041,a*.098,.039),face(.255,a*.071,.062),.016,'gold')
        rod(face(.074,a*.081,.079),face(.086,a*.102,.081),.029,'shade')
        rod(face(.31,a*.052,.082),face(.332,a*.058,.083),.018,'tar')
    for t,u in ((.026,.1),(.1,.213)):
        def blaze(d):
            return .138 if d < .05 else .133 if d < .19 else .121
        rod(face(t,h=blaze(t)),face(u,h=blaze(u)),.027,'linen')

    if not cloth:
        return
    # Woven pad draped across the back, not a rider or a unit banner.
    for a in (-1,1):
        for b,d in zip((0,.84,1.54,2.04),( .84,1.54,2.04,2.21)):
            def seat(u,t):
                return p(u, a*.211*sin(t), .669+.205*cos(t)+.016*u)
            k.sheet([seat(-.19,b), seat(.126,b), seat(.126,d), seat(-.19,d)],
                    'honey' if b > 2 else cloth)
    loft(8, [(-.011,0,.839,.147,.14),(-.011,0,.903,.139,.134)],'tar')
    for u in (-.14,.102):
        rod((u,-.089,.879),(u,.089,.939),.053,'oak')
