"""The Ward Drum. From a one-yard audience hall to a three-storey registry."""
from math import cos, sin, tau

from east_asia_roofs import badge, lamp, plinth, post, screen, stairs, tiles


def _drum(k, x, y, z, r, lintel):
    """Horizontal barrel suspended under a lintel; a pale hide in a red shell."""
    def hoop(offset, radius):
        return [(x+r*radius*cos(tau*i/16), y+offset*r, z+r*radius*sin(tau*i/16))
                for i in range(16)]

    back = hoop(.46, .92)
    k.panel(back[::-1], 'oak')
    for offset, radius, mat in [(.04, 1., 'madder'), (-.33, .95, 'oxblood'),
                                (-.47, .95, 'gold'), (-.47, .81, 'tar'),
                                (-.46, .74, 'honey')]:
        front = hoop(offset, radius)
        k.join(back, front, mat)
        back = front
    k.panel(back, 'felt')
    # Worn hide and hammered brass tacks, not a painted bullseye.
    k.panel(hoop(-.471, .193), 'lime')
    for i in range(8):
        a = tau * (i+.5)/8
        u, v = x + cos(a)*r*.811, z + sin(a)*r*.811
        head = [(u + cos(j*tau/6)*r*.067, y-.474*r, v + sin(j*tau/6)*r*.067)
                for j in range(6)]
        for j in range(6):
            k.panel([head[j-1], head[j], (u, y-.514*r, v)], 'gold')
    for sign in (-1, 1):
        k.beam((x+r*.57*sign, y, z+r*.774), (x+r*.94*sign, y, lintel),
               .043, .045, 'gold')
    k.beam((x-r*1.192, y-r*.53, z-r*.79), (x-r*.64, y-r*.53, z-r*.37),
           .041, .043, 'cut')
    k.box((x-r*.642, y-r*.53, z-r*.37), (.076, .087, .093), 'tar')


def _steps(k, tier, floor, w):
    plinth(k, 0., .727, w, 1.978, floor)
    k.box((0, .723, .102), (w+.081, 2.024, .14), 'sill')
    if tier:
        k.box((0, .724, floor-.118), (w+.021, 1.993, .064), 'sill')
    reach = .673 + tier*.114
    end = -.259 - reach
    stairs(k, 0., end, 1.048, reach, floor, 4+tier)
    for v in (-1, 1):
        x = v*.543
        k.beam((x, end, .115), (x, -.264, floor+.103), .129, .136, 'chalk', bevel=True)
        for y, base in ((end, .047), (-.263, floor-.099)):
            k.box((x, y, base+.098), (.154, .164, .201), 'quarry')
            k.box((x, y, base+.19), (.183, .192, .061), 'chalk')
    length = end+1.826
    for i in range(4):
        y = end - length*(i+.5)/4
        k.box((0., y, .056), (.94, length*.25-.012, .022), 'quarry' if i%2 else 'chalk')


def _door(k, y, floor, h):
    k.box((0., y, floor+h/2), (1.094, .069, h), 'shade')
    for sign in (-1, 1):
        k.box((sign*.238, y-.041, floor+h*.445), (.46, .055, h*.89), 'oxblood')
        for f in (.19, .76):
            k.box((sign*.238, y-.074, floor+h*f), (.45, .032, .051), 'tar')
        k.box((sign*.063, y-.107, floor+h*.478), (.057, .039, .084), 'gold')
    k.box((0., y-.06, floor+h), (1.185, .17, .096), 'cut')


def _audience(k, tier):
    floor = (.344, .475, .607)[tier]
    w = (2.951, 3.211, 3.457)[tier]
    eave = (1.885, 1.982, 2.071)[tier]
    _steps(k, tier, floor, w)
    wall = w*.5-.176
    k.box((0., .869, (eave+floor)/2), (wall*2, 1.283, eave-floor), 'plaster')
    k.box((0., .864, floor+.116), (wall*2+.048, 1.331, .201), 'oak')
    _door(k, .224, floor+.008, eave-floor-.354)
    for sign in (-1, 1):
        x = sign*wall
        for y in (.218, 1.479):
            k.box((x, y, (eave+floor)/2), (.107, .109, eave-floor), 'oxblood')
        for p in (.658, wall):
            post(k, sign*p, -.086, floor, eave-.08, .126, ornate=tier < 2 or p == .658)
        screen(k, x, .845, floor+.338, .853, .606, side=sign, wood='oxblood')
        screen(k, sign*(.65+wall)*.5, .207, floor+.322,
               wall-.84, .595, wood='oxblood')
        k.box((x, .867, eave-.13), (.144, 1.467, .154), 'oxblood')
        if not tier:
            badge(k, x, -.174, eave-.198, .305, .57)
        lamp(k, sign*.714, -.319, eave-.132, .405)
    k.box((0., -.052, eave-.141), (w+.041, .213, .142), 'oxblood')
    k.box((0., -.165, eave-.073), (w+.132, .383, .104), 'tar')
    k.box((0., -.213, eave-.22), (.771, .105, .192), 'jade')
    k.box((0., -.268, eave-.215), (.494, .021, .063), 'gold')
    tiles(k, (0., .726, eave), (3.429, 3.632, 3.774)[tier], 2.213,
          (.791, .473, .461)[tier], .194, 'coal',
          detail=1 if tier == 2 else 2, hip=.222, gilt=True)


def _drum_storey(k, tier):
    # Raising the drum from the side lodge to the public axis is the upgrade.
    top = 2.972 if tier == 1 else 3.126
    base = 2.013 if tier == 1 else 2.138
    w = 2.141 if tier == 1 else 2.396
    k.box((0., .748, (base+top)/2), (w, 1.124, top-base), 'oxblood')
    k.box((0., .149, top-.503), (.932, .089, .903), 'shade')
    for sign in (-1, 1):
        x = sign*(w*.5-.064)
        for u in (.467*sign, x):
            k.box((u, .082, (base+top)/2), (.113, .267, top-base), 'oxblood')
            k.box((u, .015, top-.176), (.174, .236, .097), 'cut')
        screen(k, (x+sign*.46)*.5, .163, top-.691, abs(x)-.639, .41,
               wood='oxblood', paper='felt')
        screen(k, sign*w*.5, .705, top-.627, .877, .351, side=sign)
    k.box((0., .074, top-.093), (w+.145, .477, .103), 'tar')
    k.box((0., -.15, top-.165), (w, .06, .061), 'gold')
    _drum(k, 0., -.004, top-.566, .344 if tier == 1 else .385, top-.077)
    tiles(k, (0., .698, top), 2.837 if tier == 1 else 3.021, 1.852,
          .554 if tier == 1 else .36, .181, 'jade', gilt=True, hip=.214,
          detail=2 if tier == 1 else 1)


def _register(k):
    # The crown is set back behind the drum. It earns its third eave rather
    # than stacking a miniature copy on a point.
    k.box((0., .766, 3.491), (1.538, .982, .666), 'oxblood')
    k.box((0., .778, 3.441), (1.599, 1.042, .056), 'tar')
    for sign in (-1, 1):
        screen(k, sign*.344, .258, 3.482, .591, .206, paper='felt')
        screen(k, sign*.775, .751, 3.491, .606, .181, side=sign, paper='felt')
        k.box((sign*.67, .253, 3.721), (.158, .296, .131), 'cut')
    k.box((0., .244, 3.766), (1.765, .251, .097), 'oxblood')
    tiles(k, (0., .691, 3.823), 2.268, 1.513, .454, .19, 'coal', detail=2,
          gilt=True, hip=.273)


def _lodge(k, sign, tier):
    """The clerks' rooms turn inward and frame an open forecourt."""
    x = sign*1.402
    top = (1.245, 1.284, 1.439)[tier]
    width = .775
    # A low, exposed revenue table on the right; the first drum hangs opposite it.
    k.box((x, -.68, top*.472), (width, .771, top*.944-.064), 'plaster')
    k.box((x, -.685, .172), (width+.071, .84, .28), 'stone')
    k.box((x, -1.065, top*.473), (.666, .065, top*.789), 'shade')
    k.box((x, -.983, top-.084), (.82, 1.338, .089), 'oxblood')
    for u in (-.34, .34):
        post(k, x+u, -1.522, .032, top-.059, .089)
        k.box((x+u, -.464, top*.53), (.081, .08, top*.852), 'oxblood')
    if not tier and sign < 0:
        _drum(k, x, -1.349, .731, .317, 1.15)
    else:
        k.box((x, -1.348, .208), (.597, .345, .322), 'oak')
        k.box((x, -1.327, .389), (.651, .413, .062), 'cut')
        k.box((x-.09, -1.325, .479), (.31, .214, .119), 'linen')
        if tier < 2:
            screen(k, x, -1.111, .608, .418, .351, wood='cut')
            k.pot(x+.15, -1.368, .426, .086, .199, 'slate')
    if tier == 2:
        k.box((x+sign*.392, -.688, 1.197), (.099, .763, .103), 'oxblood')
        k.box((x+sign*.388, -1.028, .743), (.103, .102, 1.079), 'oxblood')
    screen(k, x+sign*.391, -.726, .505, .406, .43 if tier == 2 else .332, side=sign)
    tiles(k, (x, -.972, top), 1.042, 1.693, .342, .098,
          'slate', detail=1 if not tier else 0, axis='y', hip=.25)


def _gateway(k, tier):
    top = 1.167 if tier == 1 else 1.247
    for sign in (-1, 1):
        post(k, sign*.686, -1.545, .032, top-.046, .116, ornate=tier == 1)
        badge(k, sign*.683, -1.689, top-.102, .25, .44)
    k.box((0., -1.531, top-.126), (1.722, .194, .159), 'oxblood')
    k.box((0., -1.614, top-.071), (1.787, .245, .052), 'tar')
    k.box((0., -1.642, top-.21), (.613, .053, .129), 'gold')
    tiles(k, (0., -1.542, top), 1.923, .686, .269, .069, 'jade',
          detail=0, hip=.241)


def town(k, variant):
    tier = ('dark', 'feudal', 'castle').index(variant)
    _audience(k, tier)
    for sign in (-1, 1):
        _lodge(k, sign, tier)
    if tier:
        _drum_storey(k, tier)
        _gateway(k, tier)
    if tier == 2:
        _register(k)
