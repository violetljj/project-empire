"""The Yew Court. Three closed tiles square, Z up and the lane at -Y.

The trimmed yew limbs are the eave beams, the string ties their feet
together and the arrow is the king post. There is no house behind them.
"""
from math import cos, sin, tau

from ford_river_kit import lathe
from ford_spur_wood import banner, loft, roof


def yard(k):
    plan = [(-1.48, -1.19), (-1.26, -1.48), (.87, -1.48), (1.48, -.92),
            (1.48, 1.25), (1.21, 1.48), (-1.29, 1.48), (-1.48, 1.23)]
    k.extrude([(x, y, 0.) for x, y in plan], (0, 0, .063), 'loam')
    # Half a bay of planking is raised on dressed footings. Leave the
    # other half in beaten earth with just the shooting line picked out.
    k.box((-.798, .01, .103), (1.28, 2.51, .166), 'sill')
    for n in range(11):
        k.box((-.797, (n-5)*.233, .194), (1.304, .228, .052),
              'oak' if n % 4 else 'cut')
    for i in range(4):
        k.box((-.78+(i-1.5)*.246, -1.325, .095), (.239, .227, .139),
              'quarry' if i % 2 else 'fossil')
        k.box((.036+i*.267, -1.026, .063), (.257, .151, .041), 'sill')
    for y in (-.83, -.711):
        k.box((.535, y, .072), (1.362, .04, .035), 'reed')
    for i in range(6):
        k.box((1.387, -.823+i*.218, .071), (.146, .21, .062), 'sill' if i%3 else 'quarry')
    for i in range(5):
        k.box((.065+.239*i, 1.302, .325), (.234, .273, .071), 'fossil')


def stave(k, x, y, z, h, bow):
    # Unstrung laminates held upright on the seasoning rails.
    knots = [-1., -.76, -.31, .31, .76, 1.]
    path = [(x+bow*(1.-t*t), y+.043*t, z+.5*h*(1.+t)) for t in knots]
    loft(k, path, (0, 1, 0), [.022, .037, .046, .046, .037, .022], .041, 'cut')
    k.box((x+bow*.92, y, z+h*.5), (.058, .057, .192), 'tar')


def ribs(k):
    knots = [-1., -.86, -.73, -.56, -.31, 0., .31, .56, .73, .86, 1.]
    heights = [1.67, 1.495, 1.516, 1.712, 1.943, 2.037,
               1.943, 1.712, 1.516, 1.495, 1.67]

    def tile(u, v):
        # The ridge is rounder than the recurved edge. Both ends flare
        # upward, exposing the truss and keeping the lower eaves dark.
        a = abs(v)
        ridge = 2.774-.43*u*u
        eave = heights[knots.index(u)]+.102
        return (-.798+v*.619, 1.328*u, eave+(ridge-eave)*(1.-a)*(1.-.31*a))

    roof(k, tile, knots, [-1., -.545, 0., .545, 1.], .068, material='copper')
    for s in (-1, 1):
        x = -.798+s*.564
        arm = [(x, 1.328*t, h) for t, h in zip(knots, heights)]
        width = [.073, .097, .134, .159, .148, .177, .148, .159, .134, .097, .073]
        loft(k, arm, (1, 0, 0), width, .132, 'oxblood')
        loft(k, [(x+s*.066, y, z) for _, y, z in arm], (1, 0, 0),
             .042, .018, 'cut')
        for t in (-1, 1):
            k.box((x, t*.978, .306), (.222, .254, .308), 'quarry')
            k.box((x, t*.978, .473), (.246, .269, .072), 'fossil')
            k.beam((x, t*.978, .414), (x, t*.964, 1.52), .13, .151, 'oak')
            k.beam((x, t*.971, 1.05), (x, t*.599, 1.82), .083, .085, 'cut')
            k.beam((x, t*1.321, 1.66), (x, 0, 1.228), .026, .026, 'linen')
            k.box((x, t*1.32, 1.66), (.16, .093, .111), 'gold')
        k.box((x, 0, 1.62), (.087, .089, .942), 'cut')
        k.box((x, 0, 1.934), (.153, .204, .166), 'gold')
    for t in (-1, 1):
        y = .975*t
        k.box((-.798, y, 1.449), (1.243, .13, .145), 'oak')
        k.beam((-.798, y, 1.455), (-.798, y, 2.411), .115, .106, 'oak')
        for s in (-1, 1):
            k.beam((-.798+s*.534, y, 1.468), (-.798, y, 2.164), .068, .081, 'cut')
        k.box((-.798, y, 1.934), (.191, .218, .083), 'tar')
        # Forged broadheads at either end of the ridge.
        y = 1.224*t
        k.box((-.798, y, 2.564), (.067, .061, .46), 'tar')
        for s in (-1, 1):
            k.extrude([(-.798, y+.026, 2.775), (-.798+s*.163, y+.026, 2.669),
                       (-.798, y+.026, 3.061)][::s], (0, -.052, 0), 'gold')
        k.box((-.798,y,2.652),(.093,.081,.048),'gold')
    banner(k, -.798, -1.091, 1.941, .422, .625)
    banner(k, -.798, 1.096, 1.941, .413, .513)


def backstop(k):
    # A cross-braced wattle catcher turns the corner past the high butt.
    # Timber faces outwards on the return, not just towards the camera.
    for i in range(5):
        x = -.025+i*.297
        k.box((x, 1.318, .207), (.289, .197, .313), 'sill' if i % 2 else 'quarry')
    for i in range(7):
        k.box((.561, 1.314, .389+i*.101), (1.41, .078, .097), 'reed' if i%3 else 'cut')
    for x in (-.103, .567, 1.226):
        k.box((x, 1.318, .666), (.097, .156, .977), 'oak')
        k.box((x, 1.318, 1.158), (.139, .186, .061), 'cut')
    for x in (-.102, .563):
        for sign in (-1, 1):
            y = 1.384 + .017*sign
            k.beam((x, y, .689-sign*.322), (x+.661, y, .689+sign*.322), .038, .076, 'oak')
    k.box((.565, 1.312, 1.085), (1.536, .159, .089), 'cut')
    k.box((1.279, .887, .218), (.214, .881, .331), 'sill')
    for y in (.492, 1.252):
        k.box((1.283, y, .522), (.122, .126, .602), 'oak')
    for sign in (-1, 1):
        k.beam((1.289, .49, .57-sign*.181), (1.289, 1.265, .57+sign*.181),
               .055, .072, 'cut')
    k.box((1.284, .867, .792), (.13, .922, .066), 'oak')


def butt(k, x, y, h, radius, yaw, tilt, cuts):
    # Roped straw edge, painted linen face, timber backing. Each band
    # shares its seam with the next: no buried disks or coplanar decals.
    def p(u, v, d):
        across = v*sin(tilt)-d*cos(tilt)
        return (x+u*cos(yaw)-across*sin(yaw),
                y+u*sin(yaw)+across*cos(yaw), h+v*cos(tilt)+d*sin(tilt))

    def ring(r, d):
        return [p(radius*r*cos(tau*i/cuts), radius*r*sin(tau*i/cuts), d)
                for i in range(cuts)]

    last = ring(.905, -.126)
    k.panel(last[::-1], 'cut')
    for r, d, key in [(1., -.094, 'oak'), (1., -.022, 'reed'), (1.012, .015, 'tar'),
                      (1., .077, 'reed'), (.925, .109, 'straw'), (.805, .108, 'reed'),
                      (.62, .111, 'linen'), (.421, .113, 'bluecloth'),
                      (.228, .115, 'linen')]:
        row = ring(r, d)
        for i in range(cuts):
            k.panel([last[i-1], last[i], row[i], row[i-1]], key)
        last = row
    k.panel(last, 'madder')
    for sign in (-1, 1):
        a = p(radius*.57*sign, -radius*.842, -.038)
        b = p(radius*.29*sign, radius*.437, -.145)
        k.beam((a[0], a[1]-.053, .064), b, .084, .081, 'oak')
    k.beam((x, y+.354, .07), p(0, radius*.532, -.138), .074, .081, 'cut')
    k.beam(p(-radius*.68, -radius*.438, -.137),
           p(radius*.68, -radius*.438, -.137), .082, .102, 'oak')
    if radius > .42:
        for a,b in ((.052,.039),(-.169,.094)):
            k.beam(p(a,b,.114), p(a-.066,b-.012,.574), .021,.021,'tar')
            k.beam(p(a-.049,b-.008,.475), p(a-.066,b-.012,.574), .045,.036,'madder')


def bench(k):
    for x in (-1.289, -.958):
        for y in (-.758, .745):
            k.box((x,y,.388),(.076,.092,.379),'tar')
    k.box((-1.118,-.008,.597),(.458,1.72,.098),'cut')
    for z in (.721, 1.305):
        k.box((-1.252,0,z),(.078,1.986,.061),'oak')
    for i in range(6):
        stave(k, -1.314, -.669+i*.264, .636, .924+.126*(1.-abs(i-2.5)/2.5)+.032*sin(4*i), .126)
    # Split staves in a coopered bucket, with linen flight feathers.
    for x,y in ((-.368,-.635),(-.517,.643)):
        lathe(k,x,y,.218,[(.149,0),(.165,.12),(.157,.35),(.164,.406),(.128,.42),(.112,.303)],
              ['oak','cut','tar','oak','shade'],8)
        for i in range(6):
            a = tau*i/6
            top=(x+.144*cos(a),y+.144*sin(a),1.048+.084*sin(i*2.6))
            k.beam((x+.087*cos(a),y+.087*sin(a),.514),top,.026,.026,'reed')
            k.box((top[0],top[1],top[2]-.054),(.048,.038,.118),'linen' if i%2 else 'madder')


def build(k):
    yard(k)
    ribs(k)
    bench(k)
    backstop(k)
    butt(k, .443, .772, 1.286, .552, .39, .364, 20)
    butt(k, .993, -.096, .624, .357, .128, .466, 16)
