"""Cutting patterns in bind-pose mm. x is left, y is up, z is forward."""
import numpy as np

HEAD = {"HorseHead": 1.}


def surface(shell):
    """Frontmost hit at a given horizontal and vertical coordinate."""
    p = shell[:, 0]
    u, v = shell[:, 1] - p, shell[:, 2] - p
    det = u[:, 0]*v[:, 1] - u[:, 1]*v[:, 0]
    valid = np.abs(det) > 1.e-7
    den = np.where(valid, det, 1.)

    def hit(x, y):
        a = ((x-p[:, 0])*v[:, 1] - (y-p[:, 1])*v[:, 0]) / den
        b = (u[:, 0]*(y-p[:, 1]) - u[:, 1]*(x-p[:, 0])) / den
        mask = valid & (a >= 0) & (b >= 0) & (a+b <= 1.)
        if not mask.any():
            raise ValueError(f"No cheek at {x}:{y}")
        return np.max((p[:, 2] + a*u[:, 2] + b*v[:, 2])[mask])
    return hit


def boss(rig, center, side):
    """Small convex concho where the noseband meets the cheek strap."""
    tip = rig.add(center+[side*11., 0., 0.], [side, 0., 0.], "brass", HEAD)
    circle = []
    for angle in np.arange(6)*np.pi/3.:
        d = np.array([0., np.sin(angle), np.cos(angle)])
        circle.append(rig.add(center+d*14., [side, *d[1:]], "brass", HEAD))
    for i in range(6):
        a, b = circle[i], circle[(i+1)%6]
        rig.tri.append((tip, b, a) if side > 0 else (tip, a, b))


def rein(rig, boss_center, side):
    """Triangular leather cord, swept on a bowed curve, not an edge-on quad."""
    grip = rig.palm + np.array([side*6., 0., 0.])
    start = boss_center + np.array([side*4., 0., 0.])
    # A pair curves around the crest, then closes to the same hand. Each end
    # follows its own rigid contact and the middle follows the blended bones.
    # The left rein must travel around the wide side of the neck before
    # crossing to the hand. Drive its two intermediate guides off the saddle,
    # not the wrist: the rider leans and lowers that wrist during a charge.
    raised = rig.style == "west_europe" and rig.heavy
    prev = None
    for t, flare, lift in ((0., 0., 0.), (.23, 36., -8.), (.5, 52., -6.),
                           (.76, 39., 9.), (.91, 21., 7.), (.97, 7., 2.)):
        p = start*(1.-t) + grip*t + [side*flare, lift, 0.]
        bones = {"HorseHead": 1.-t, "Hand.L": t}
        if side < 0 and 0. < t < .97:
            p[0] = { .23: -121., .5: -131., .76: -109., .91: -61. }[t]
            guide = { .23: .05, .5: .27, .76: .68, .91: .80 }[t]
            bones = {"HorseHead": (1.-t)*(1.-guide), "Hand.L": t*(1.-guide), "Withers": guide}
            if t >= .76:
                p[1] = (666. if t == .76 else 685.) + (53. if raised else 0.)
                p[2] = 239. if t == .76 else 180.
            if rig.style != "west_europe":
                # Shorter heads tuck farther under the horse on a fall.
                # Let the first link turn with the cheek; keep the dorsal
                # guide forward enough for the last link to roll freely.
                if t == .23:
                    p = start*(1.-t) + grip*t + [-71.75, -16., 0.]
                    bones = {"HorseHead": 1.-t, "Hand.L": t}
                elif t == .91:
                    p[2] = 208.
        elif side < 0 and t == .97:
            p = grip + [-39., 19., -12.]
        ring = []
        for angle in np.arange(3)*2.*np.pi/3.:
            n = np.array([np.sin(angle), np.cos(angle), .13*np.cos(angle)])
            ring.append(rig.add(p+n*7.0, n, "trim", bones))
        if prev is not None:
            # Preserve a consistent radial winding along the whole tube even
            # when a sharply folded hand turns its end nearly perpendicular.
            for i in range(3):
                j = (i+1)%3
                rig.tri.extend([(prev[i],prev[j],ring[i]), (prev[j],ring[j],ring[i])])
        prev = ring
    # Let the last hand-bound point taper into the palm. A terminal open
    # ring would be twisted inside out when the wrist rolls in the charge.
    tip = rig.add(grip, [0.,0.,-1.], "leather", {"Hand.L":1.})
    for i in range(3):
        rig.tri.append((prev[i], prev[(i+1)%3], tip))


def fit_harness(rig):
    front = surface(rig.horse)
    # The western courser's poll is one head higher than the small eastern
    # charger. Work relative to its own muzzle rather than the common root.
    western = rig.style == "west_europe"
    dy, dz = ((69., 43.) if rig.heavy else (-5., -16.)) if western else (0., 0.)
    left = -46. if western else -53.
    right = 40.
    for side, edge in ((-1., left), (1., right)):
        center = np.array([edge, 555.+dy, 445.+dz])
        boss(rig, center, side)
        rein(rig, center, side)
        # Wide strap follows the cheekbone, clear of the eye. Return over
        # the poll, joining the browband above, rather than a loose end.
        prev = None
        path = [(555.,445.,edge), (590.,425.,-86. if side < 0 else 39.),
                (626.,392.,-99. if side < 0 else 42.),
                (682.,358.,-92. if side < 0 else 23.),
                (701.,368.,-68. if side < 0 else 5.)]
        for h, z, x in path:
            if western and side < 0 and h > 555.:
                x += 12.
            row = [rig.add([x, h+dy+sign*5., z+dz+sign*9.], [side,.1,.1], "umber", HEAD)
                   for sign in (-1.,1.)]
            if prev:
                rig.join(prev, row)
            prev = row

    def bar(h, x0, half, paint, gap, peak=0., side=False):
        row = []
        for i in (-1., -.52, 0., .52, 1.):
            x = x0 + half*i
            y = h+dy+peak*(1.-abs(i))
            if side and abs(i) == 1.:
                x = left if i < 0 else right
                z = 445.+dz
            else:
                z = front(x,y) + gap + 4.*(1.-abs(i))
            row.append(rig.add([x,y,z],[i,.48,1.],paint,HEAD))
        return row

    # Continuously fitted noseband with a contrasting binding.
    for lo, hi, paint in ((543.,561.,"leather"),(561.,568.,"brass")):
        rig.join(bar(lo,-5.,48.,paint,6.,side=True), bar(hi,-5.,48.,paint,6.,side=True))
    if rig.heavy:
        # Shallow ridge over the nasal bone; the forged edge rises into a point.
        rows = [(566., -5., 11., 9., -6.), (610., -12., 22., 11., 0.),
                (656., -24., 34., 11., 4.), (676., -28., 39., 13., 11.)]
        if western:
            rows = [(h, x+1., r, g, d) for h,x,r,g,d in rows]
        prev = None
        metal = "pewter" if rig.style != "ironforge_guild" else "steel"
        for h,x,r,g,d in rows:
            row = bar(h,x,r,metal,g,d)
            if prev:
                rig.join(prev,row)
            prev = row
        rig.join(bar(*rows[-1][:3],"brass",13.,11.),
                 bar(686.,-28.+int(western),39.,"brass",13.,12.))


def shell(rig):
    """Dished pauldrons with rolled rims above a separate dipped back yoke."""
    east = rig.style == "east_asia"
    forge = rig.style == "ironforge_guild"
    wool = rig.style == "steppe_nomad"
    rim = "flax" if wool else "pewter" if forge else "brass"
    outer = "steel" if rig.heavy else "leather"
    # arc centres, transverse and sagittal radius, height, lateral slope
    shape = [(53., 22., 30., 806., 0.), (82., 45., 61., 801., 6.),
             (97., 60., 77., 778., 13.), (97., 62., 78., 767., 14.),
             (92., 59., 73., 749., 19.), (94., 63., 73., 741., 19.),
             (97., 48., 68., 738., 20.)]
    if not rig.heavy:
        shape = [(x-3.,r-6.,s-4.,h-10.,slope) for x,r,s,h,slope in shape]
    if east:
        shape = [(x, r+3., s, h, .3*slope-3.) for x,r,s,h,slope in shape]
    if wool:
        shape = [(x+3., r+4., s, h-6., slope) for x,r,s,h,slope in shape]
    # One courser sits 6 cm higher at the stirrup and shoulder.
    lift = 62. if rig.heavy and rig.style == "west_europe" else 0.
    count = 6 if wool or forge else 7
    for side in (-1., 1.):
        suffix = ".L" if side > 0 else ".R"

        def panel(index, paint):
            column = []
            center, rx, rz, h, slope = shape[index]
            for a in np.linspace(-.85, np.pi+.85, count):
                x,z = np.sin(a), np.cos(a)
                p = [side*(center+rx*x), h+lift-slope*x, rz*z+(-24. if side < 0 else 6.)]
                n = [side*x, (1.75,1.15,.65,.26,.35,.15,-1.)[index], z]
                arm = .14+.54*max(0.,x)*(index/6.)
                weights = {"Clavicle"+suffix: .81-arm, "Arm"+suffix: arm, "Chest": .19}
                column.append(rig.add(p, n, paint, weights))
            return column

        paint = (outer, "team", rim, outer, rim, "charcoal")
        for i,key in enumerate(paint):
            rig.join(panel(i,key), panel(i+1,key))

    # The back piece stops shy of the belt, leaving heraldry on the spine visible.
    for top, bottom, paint in ((810.,778.,"charcoal"), (778.,766.,rim)):
        def fall(h):
            row = []
            for i in range(-2,3):
                p = [i*52., h+lift-(2-abs(i))*12., -95.+abs(i)*7.-(810.-h)*.18]
                n = [.4*i, .6, -1.]
                row.append(rig.add(p,n,paint,{"Chest":.75, "Neck":.25}))
            return row
        rig.join(fall(top),fall(bottom))


def barding(rig):
    """Split lamellar caparison. Scalloped hems free the rider's boot and knees.

    The old sheet was coupled to the feet and tail. Both leaves now hang from
    the saddle tree, with the front and rear edges curving back into the horse.
    """
    # longitudinal knot, top, hem, transverse scale
    rear = [(-373.,476.,327.,.62),(-332.,548.,268.,.91),(-268.,574.,251.,1.),
            (-207.,581.,241.,1.),(-143.,566.,256.,.97),(-75.,547.,289.,.94)]
    fore = [(76.,535.,296.,.94),(125.,548.,262.,.98),(173.,557.,272.,.96),
            (222.,550.,297.,.79),(262.,535.,362.,.47)]
    for side in (-1.,1.):
        for knots in (rear,fore):
            def row(t, radius, paint):
                line = []
                for i,(z,top,hem,scale) in enumerate(knots):
                    y = (1.-t)*top + t*hem
                    x = -11. + side*(radius*scale + 3.*(i%2))
                    p = [x,y,z]
                    n = [side, .12 if t > .35 else .65, (.34 if z>0 else -.34)*(1.-scale)]
                    line.append(rig.add(p,n,paint,{"Withers":1.}))
                return line

            # Fold the top under the saddle. Lower lames overlap the upper
            # edges of the next course, creating real ridges under moving light.
            profile = [(0.,24.),(.20,151.),(.36,164.),(.40,173.),(.43,163.),
                       (.62,172.),(.66,179.),(.68,169.),(.76,175.),(.93,177.),(1.,182.)]
            colors = ("charcoal","steel","pewter","charcoal","steel","pewter","charcoal",
                      "brass","team","brass")
            prev = None
            for i,(a,b,key) in enumerate(zip(profile,profile[1:],colors)):
                upper = prev if i and colors[i-1] == key else row(*a,key)
                lower = row(*b,key)
                rig.join(upper, lower)
                prev = lower
