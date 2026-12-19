"""Xuanyao: three straight axes carry the eight-sided sky storey.

The open stair splits round a carved processional ramp; the low side courts
lead into a cloister, not flanking watch towers. Only the upper crown is round.
"""
from math import cos, sin, pi

from east_asia_roofs import tiles, screen, lamp
from wonder_orbits import silk

Y = .739


def _dais(k):
    # Set back the deep foundation from the stair nose. The upper porch and
    # the lateral galleries return onto the same white stone course.
    for y, w, d, z, h, m in [
            (.224, 6.716, 6.291, .183, .321, 'stone'),
            (.388, 6.553, 5.836, .415, .246, 'quarry'),
            (.692, 6.396, 5.141, .662, .387, 'stone'),
            (.782, 6.438, 5.017, .906, .147, 'sill'),
            (.796, 6.583, 5.084, 1.052, .169, 'chalk')]:
        k.box((0., y, z), (w, d, h), m)
    # Stairs stretch through cuts in the lower courses, with the actual
    # upper stonework terminating at the stair landing.
    for s in (-1, 1):
        for j in range(12):
            rise = .0893*(j+1)
            k.box((.811*s, -3.356+j*.138, .044+rise/2),
                  (.962, .138, rise), 'chalk' if j % 3 else 'quarry')
        for x, w in ((s*.336, .113), (s*1.342, .164)):
            a = x-w*.5
            k.extrude([(a, -3.433, .038), (a, -1.701, .038),
                       (a, -1.701, 1.211), (a, -3.433, .143)], (w, 0., 0.), 'quarry')
            k.beam((x, -3.385, .176), (x, -1.724, 1.217), w+.052, .088, 'plaster')
        for j in range(4):
            y = -3.297+j*.478
            z = .197+j*.297
            x = 1.367*s
            k.box((x, y, z+.15), (.163, .151, .467), 'chalk')
            k.drum((x, y, z+.353), .139, .082, .127, 6, 'plaster')
            k.drum((x, y, z+.473), .087, .028, .096, 6, 'chalk')
        k.beam((s*1.366, -3.334, .483), (s*1.366, -1.832, 1.412),
               .112, .094, 'plaster')
        # Long returns use one upright every other stone rather than a fence.
        for y in (-1.342, -.388, .661, 1.727, 2.898):
            k.box((3.126*s, y, .801), (.249, .219, .582), 'quarry')
            k.box((3.126*s, y, 1.34), (.139, .14, .44), 'chalk')
            k.box((3.126*s, y, 1.573), (.198, .208, .107), 'plaster')
        for z, w in ((1.192, .152), (1.488, .088)):
            k.box((3.124*s, .768, z), (w, 4.468, w), 'quarry')
    # A narrow dragon-cloud relief is cut into the smooth, unwalked ramp.
    k.beam((0., -3.423, .076), (0., -1.68, 1.176), .628, .116, 'plaster')
    def cloud(u, t):
        return u, -3.437+1.737*t, .145+1.093*t
    for j in range(9):
        t = .051+.093*j
        k.beam(cloud(.153*sin(11*t), t), cloud(.153*sin(11*(t+.093)), t+.093),
               .079, .061, 'chalk')
        if not j % 2:
            k.beam(cloud(-.217, t+.054), cloud(-.121, t+.011), .061, .04, 'quarry')
            k.beam(cloud(.177, t+.012), cloud(.223, t+.076), .049, .044, 'quarry')


def _cloister(k, sign):
    """Lower processional lane. The stair remains open down the central axis."""
    x = 2.437*sign
    k.box((x, -2.38, .276), (1.721, 1.755, .479), 'stone')
    k.box((x, -2.373, .529), (1.782, 1.812, .118), 'chalk')
    k.box((x+sign*.531, -2.261, 1.134), (.161, 1.444, 1.13), 'plaster')
    for u in (-.577, .577):
        for y in (-3.014, -2.449, -1.721):
            k.box((x+u, y, 1.143), (.129, .134, 1.177), 'oxblood')
            k.box((x+u, y, 1.634), (.279, .192, .137), 'oak')
        k.box((x+u, -2.334, 1.761), (.223, 1.705, .146), 'oxblood')
    k.box((x, -2.351, 1.839), (1.482, 1.923, .119), 'tar')
    k.box((x, -3.053, 1.692), (1.294, .162, .148), 'oxblood')
    tiles(k, (x, -2.344, 1.927), 1.844, 2.081, .557, .174, 'moss_tile',
          axis='y', hip=.308, detail=0, gilt=True)
    silk(k, 'east_asia', (x, -3.201, 1.713), .821, 1.054)
    for a in (-1, 1):
        k.box((x+a*.541, -3.091, .747), (.225, .215, .356), 'quarry')


def _chamber(k):
    """The great hall: outer peristyle, deep door frame, and brackets in shadow."""
    k.box((0., Y, 1.946), (4.427, 2.908, 1.661), 'oxblood')
    for x in (-1.718, -.939, .939, 1.718):
        screen(k, x, -.728, 1.447, .563, .919, wood='cut')
    for sign in (-1, 1):
        for y in (-.206, .738, 1.719):
            screen(k, sign*2.221, y, 1.423, .672, .911, side=sign, wood='cut')
        for x in (-2.57, -1.526, -.615, .615, 1.526, 2.57):
            y = Y+sign*1.869
            k.box((x, y, 1.996), (.183, .183, 1.801), 'oxblood')
            k.drum((x, y, 1.126), .164, .142, .226, 6, 'quarry')
            k.box((x, y, 2.623), (.401, .253, .177), 'cut')
            k.box((x, y, 2.771), (.244, .657, .159), 'oxblood')
        for y in (-.236, .709, 1.681):
            x = 2.567*sign
            k.box((x, y, 1.918), (.198, .194, 1.639), 'oxblood')
            k.box((x, y, 1.261), (.273, .284, .242), 'chalk')
            k.box((x, y, 2.714), (.619, .262, .191), 'cut')
        k.box((2.632*sign, Y, 2.785), (.194, 4.203, .168), 'oxblood')
        k.box((2.796*sign, .647, 2.799), (.208, 1.023, .14), 'tar')
        silk(k, 'east_asia', (2.941*sign, .647, 2.798), .871, 1.455, (0., sign))
        lamp(k, 1.039*sign, -1.148, 2.72, .617)
    k.box((0., -.776, 1.949), (1.134, .139, 1.64), 'shade')
    for i in (-1, 1):
        k.box((i*.241, -.851, 1.859), (.471, .092, 1.438), 'oak')
        k.box((i*.093, -.909, 1.855), (.107, .064, .131), 'gold')
    for z in (1.367, 2.224):
        k.box((0., -.919, z), (.99, .063, .113), 'tar')
    for h, w, d, dz, m in [(2.807, 5.597, 4.241, .184, 'oxblood'),
                            (2.932, 5.727, 4.381, .124, 'cut'),
                            (3.022, 5.876, 4.483, .202, 'tar')]:
        k.box((0., Y, h), (w, d, dz), m)
    k.box((0., -1.416, 2.828), (1.602, .167, .374), 'tar')
    k.box((0., -1.507, 2.829), (1.473, .057, .282), 'gold')
    for i in (-1, 0, 1):
        k.box((i*.338, -1.546, 2.826), (.144, .031, .148), 'oxblood')
    tiles(k, (0., Y, 3.151), 6.541, 5.025, .926, .41, 'coal',
          detail=1, hip=.283, gilt=True)


def _lantern(k):
    # The lower eaves cross a squared gallery; the upper eaves spring from
    # eight alternating lacquered piers and translucent silk lights.
    k.box((0., Y, 4.049), (3.953, 2.937, 1.422), 'oxblood')
    for s in (-1, 1):
        for x in (-1.779, -.913, 0., .913, 1.779):
            k.box((x, Y+s*1.496, 4.067), (.726, .111, .831), 'shade')
            k.box((x, Y+s*1.548, 4.117), (.579, .079, .672), 'plaster')
            k.box((x, Y+s*1.594, 4.138), (.067, .047, .763), 'cut')
        for y in (-.791, .0, .791):
            k.box((2.016*s, Y+y, 4.097), (.1, .592, .799), 'tar')
            k.box((2.061*s, Y+y, 4.132), (.077, .492, .633), 'plaster')
            k.box((2.119*s, Y+y, 4.157), (.063, .052, .693), 'cut')
        for y in (Y-1.527, Y+1.527):
            k.box((2.097*s, y, 4.091), (.206, .197, 1.092), 'oxblood')
            k.box((2.097*s, y, 4.519), (.444, .323, .172), 'cut')
    k.box((0., Y, 3.753), (4.343, 3.367, .151), 'tar')
    k.box((0., Y, 3.889), (4.314, 3.348, .112), 'oxblood')
    k.box((0., Y, 4.558), (4.644, 3.677, .161), 'oxblood')
    k.box((0., Y, 4.743), (4.738, 3.761, .225), 'tar')
    tiles(k, (0., Y, 4.886), 5.524, 4.539, .793, .392, 'moss_tile',
          detail=1, hip=.329, gilt=True)
    # The rising side ends of the main ridge bracket the octagonal lantern.
    for s in (-1, 1):
        k.beam((1.366*s, Y, 5.676), (1.641*s, Y, 5.919), .106, .112, 'gold')
        k.beam((1.634*s, Y, 5.92), (1.694*s, Y, 6.073), .089, .088, 'gold')
        k.beam((1.675*s, Y, 6.061), (1.581*s, Y, 6.051), .063, .073, 'gold')
    k.drum((0., Y, 5.148), 1.594, 1.562, .431, 8, 'tar')
    k.drum((0., Y, 5.514), 1.63, 1.619, .113, 8, 'oxblood')
    k.drum((0., Y, 5.622), 1.388, 1.388, .744, 8, 'linen')
    for j in range(8):
        a = j*pi/4.
        x, y = 1.464*cos(a), Y+1.464*sin(a)
        k.box((x, y, 5.951), (.174, .18, .789), 'oxblood')
        k.box((x, y, 6.282), (.357, .341, .188), 'cut')
        k.beam((x, y, 6.221), (x*1.32, Y+(y-Y)*1.32, 6.494),
               .166, .147, 'oxblood')
        a += pi/8
        k.beam((1.35*cos(a), Y+1.35*sin(a), 5.596),
               (1.35*cos(a), Y+1.35*sin(a), 6.379), .118, .123, 'oak')
    k.drum((0., Y, 6.208), 1.518, 1.608, .196, 8, 'oxblood')
    k.drum((0., Y, 6.376), 1.707, 1.746, .131, 8, 'tar')
    _sky(k)


def _sky(k):
    """Crown of eight curved tile fans. Ridge lines climb back towards a pearl."""
    def q(i, u, t):
        a, b = i*pi/4, (i+1)*pi/4
        r = .113+2.039*t
        h = 6.586+1.023*(1.-t)**1.84+.391*t*t*abs(2*u-1)**3
        return (r*((1-u)*cos(a)+u*cos(b)), Y+r*((1-u)*sin(a)+u*sin(b)), h)
    for i in range(8):
        for a, b in ((0., .258), (.258, .5), (.5, .742), (.742, 1.)):
            for t, end in ((0., .36), (.36, .688), (.688, 1.)):
                k.panel([q(i, a, t), q(i, a, end), q(i, b, end), q(i, b, t)], 'jade')
            l, r = q(i, a, 1.), q(i, b, 1.)
            m, n = (*l[:2], l[2]-.106), (*r[:2], r[2]-.106)
            k.panel([l, m, n, r], 'gold')
            k.panel([m, (0., Y, 6.416), n], 'tar')
        for t, end in ((0., .36), (.36, .688), (.688, 1.)):
            k.beam(q(i, 0., t), q(i, 0., end), .104, .089, 'gold')
        x, y, z = q(i, 0., 1.)
        k.beam((x, y, z-.044), (x*1.032, Y+(y-Y)*1.032, z+.158), .086, .085, 'gold')
    for z, r, t, h, mat in [(7.427, .281, .223, .183, 'tar'),
                            (7.595, .267, .191, .113, 'gold'),
                            (7.691, .161, .229, .159, 'copper'),
                            (7.843, .233, .122, .157, 'gold'),
                            (7.993, .105, .018, .24, 'gold')]:
        k.drum((0., Y, z), r, t, h, 10, mat)


def palace(k):
    _dais(k)
    _chamber(k)
    _lantern(k)
    for s in (-1, 1):
        _cloister(k, s)
