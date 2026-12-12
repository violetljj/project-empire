"""Garrison halls, sleeping lofts and open muster courts."""
from math import cos, sin, pi, tau

from artisan_quarters_joinery import SIDES


def west_europe(k):
    # The formerly solid return now opens right through to the barrack
    # passage. A row of oak arches projects out over the coursed footing.
    k.box((0, .282, .331), (2.441, 1.548, .089), "tar")
    for s in SIDES:
        x = s*1.242
        k.box((x, .28, .472), (.088, 1.611, .302), "stone")
        k.box((x, .28, 1.157), (.124, 1.637, .17), "stone")
        for i in range(4):
            y = -.477+i*.497
            k.post(x, y, .325, 1.234, .091, shoe="chalk")
            if i:
                v = y-.253
                for r in SIDES:
                    k.beam((x+s*.02, v+r*.203, .92), (x+s*.02, v+r*.071, 1.096), .088, .067, "oak")
                    k.box((x, v+r*.058, .824), (.042, .038, .495), "cut")
                k.box((x+s*.034, v, .614), (.156, .409, .069), "chalk")
        for j in range(7):
            y = -.365+j*.216
            k.box((x+s*.033, y, .436), (.117, .188, .099 if j % 2 else .159),
                  "chalk" if j % 3 == 0 else "stone")
        k.rail((x, -.563), (x, 1.097), 1.13, "oak", .091)
        k.box((s*.587, .341, .57), (.561, 1.155, .114), "oak")
        k.box((s*.587, .587, .675), (.487, .55, .088), "reed")
        for y in (-.113, .77):
            k.box((s*.587, y, .436), (.538, .066, .171), "oak")
        k.beam((s*.865, -1.142, .934), (s*.582, -1.142, 1.119), .076, .077, "cut")
        k.box((s*.865, -1.132, .642), (.101, .104, 1.098), "oak")
        k.box((s*.865, -1.132, .195), (.162, .168, .192), "stone")

    # A deep, vaulted counting porch above the existing banner. Roof floats
    # are avoided by extending both sides of the dormer inside the main roof.
    for s in SIDES:
        k.box((s*.386, -.721, 1.676), (.101, .934, .606), "oak")
        k.box((s*.386, -.741, 1.733), (.117, .869, .214), "stone")
        k.box((s*.386, -1.175, 1.738), (.131, .138, .53), "oak")
    k.box((0, -.716, 1.535), (.814, .986, .135), "tar")
    k.box((0, -.578, 1.784), (.726, .166, .426), "tar")
    for j in range(-2, 3):
        k.box((j*.115, -1.127, 1.751), (.036, .048, .377), "cut")
    k.rail((-.417, -1.165), (.417, -1.165), 1.606, "oak", .087)
    k.gable_end(0, -1.226, .937, 1.951, .471)
    k.roof(0, -.66, 1.276, 1.042, 2.008, .46, "slate", cross=True, ribs=5, steps=3)
    for s in SIDES:
        u = s*1.194
        k.box((u, -.822, 1.18), (.177, .103, .188), "cut")
        k.beam((u, -1.082, .841), (u, -.79, 1.199), .064, .086, "oak")
        k.box((u, -1.102, .934), (.157, .142, .08), "stone")
    k.box((-.722, .819, 1.792), (.271, .296, .694), "stone")
    k.box((-.722, .819, 2.106), (.312, .336, .063), "chalk")
    k.box((-.722, .819, 2.155), (.206, .205, .062), "tar")


def nordic_viking(k):
    # Walled stave gallery with a high, airy second tier. Keep the turf
    # hall and yard visible between the raking boards of the new lodge.
    x, y = .881, .93
    for s in SIDES:
        u = x+s*.328
        for r in SIDES:
            k.post(u, y+r*.386, .053, 1.131, .098)
            k.box((u, y+r*.386, .713), (.128, .132, .087), "cut")
            k.beam((u, y+r*.371, .649), (u, y+r*.218, .961), .063, .081, "cut")
        for z in (.327, .491, .994):
            k.rail((u, y-.429), (u, y+.429), z, "oak", .073)
        k.rail((x-.394, y+s*.398), (x+.394, y+s*.398), .964, "oak", .091)
    k.box((x, y, 1.009), (.88, .882, .099), "tar")
    k.roof(x, y, 1.063, 1.008, 1.149, .452, "reed", cross=True, sweep=.054, ribs=5)
    k.gable_end(x, y-.511, .924, 1.154, .434)
    for s in SIDES:
        k.beam((x+s*.432, y-.518, 1.159), (x-s*.169, y-.518, 1.774), .066, .072, "cut")
        k.beam((x-s*.169, y-.518, 1.774), (x-s*.23, y-.518, 1.92), .056, .084, "oak")
    # Lapped side gallery above the existing hall. Tie the sod into the
    # existing rising deck in four jointed runs.
    for s in SIDES:
        for j in range(5):
            u = -1.356+j*.407
            h = .077 if j in (0, 4) else -.015
            k.beam((u, .786, 1.423+h), (u, .786+s*.322, 1.151+h*.4), .041, .043, "oak")
            k.beam((u, .786+s*.322, 1.151+h*.4), (u, .786+s*.659, .808), .041, .043, "oak")
        k.beam((-.56+s*.59, .786, 1.438), (-.56+s*.871, .786, 1.756), .077, .091, "cut")
        k.beam((-.56+s*.871, .786, 1.736), (-.56+s*.827, .786, 1.897), .067, .078, "oak")
        k.post(-.548+s*.318, -.279, .052, .735, .066)
        k.rail((-.548+s*.318, -.313), (-.548+s*.318, .237), .688)
    k.roof(-.548, -.054, .608, .826, .743, .271, "oak", cross=True, ribs=3)
    k.rail((-.98, -.38), (-.125, -.38), .682, "cut")
    k.gable_end(-.548, -.375, .79, .717, .261)
    k.box((.91, -.589, .123), (.76, .307, .109), "stone")


def east_asia(k):
    # Upper room for the watch: daylight visible between the columns. Leave
    # the original street pennant in front of the lower covered entry.
    for s in SIDES:
        for r in SIDES:
            u, v = s*.543, .655+r*.293
            k.post(u, v, 1.32, 1.991, .082, "clay")
            k.box((u, v, 1.926), (.208, .154, .082), "oak")
            k.beam((u, v, 1.816), (u+s*.143, v+r*.107, 2.012), .075, .087, "clay")
            k.box((u+s*.136, v+r*.103, 2.008), (.078, .071, .049), "gold")
        k.rail((-.618, .655+s*.302), (.618, .655+s*.302), 1.959, "clay", .091)
        k.rail((s*.538, .322), (s*.538, 1.003), 1.623, "oak", .075)
        for i in range(5):
            x = (i-2)*.177
            k.box((x, .655+s*.286, 1.678), (.04, .039, .188), "clay")
        k.rail((-.577, .655+s*.286), (.577, .655+s*.286), 1.746, "cut", .043)
    k.box((0, .66, 1.572), (1.24, .663, .174), "oak")
    k.roof(0, .655, 1.673, 1.104, 2.023, .359, "slate", hip=.608, sweep=.113,
           trim="blue", ribs=6, steps=3)
    for s in SIDES:
        k.beam((s*.421, .655, 2.397), (s*.568, .655, 2.473), .066, .067, "slate")
        k.beam((s*.568, .655, 2.473), (s*.543, .655, 2.554), .057, .059, "blue")
        k.post(s*1.214, -.969, .195, .821, .128, "stone", "chalk")
        k.box((s*1.214, -.969, .819), (.24, .235, .074), "slate")
        k.post(s*.806, -.962, .054, .913, .096, "clay")
        k.box((s*.806, -.965, .86), (.219, .167, .066), "cut")
        k.rail((s*.806, -.991), (s*1.231, -.991), .488, "oak")
        k.rail((s*.806, -.991), (s*1.231, -.991), .207, "oak")
        k.beam((s*.806, -.981, .723), (s*.624, -.981, .889), .059, .072, "oak")
    k.rail((-.967, -.966), (.967, -.966), .917, "clay", .107)
    k.box((0, -1.031, .888), (.427, .074, .176), "oak")
    k.box((0, -1.074, .89), (.351, .035, .127), "clay")
    k.box((0, -1.091, .89), (.073, .027, .078), "gold")
    k.roof(0, -.957, 2.057, .629, .991, .267, "slate", hip=.786, sweep=.091,
           trim="blue", ribs=6, steps=2)
    for v in (-1.323, -1.128, -.927):
        k.box((0, v, .078), (1.365, .182, .054), "stone")


def ironforge_guild(k):
    # A masonry clock passage links the formerly isolated brick wings.
    # Recess the clock into an open timber belfry high above the pennant.
    k.arch(0, -.481, .055, .692, .243, .113, .249, ("stone", "clay"), 9)
    k.arch(0, .129, .055, .692, .243, .113, .211, ("stone", "clay"), 9)
    k.box((0, -.177, 1.049), (.797, .824, .179), "clay")
    k.box((0, -.177, 1.151), (.898, .923, .071), "oak")
    for s in SIDES:
        for r in SIDES:
            u, v = s*.298, -.176+r*.317
            k.box((u, v, 1.364), (.091, .091, .673), "oak")
            k.box((u, v, 1.581), (.127, .131, .092), "cut")
        for i in range(3):
            k.box((s*.302, -.184+(i-1)*.123, 1.397), (.042, .043, .44), "oak")
        k.rail((-.387, -.176+s*.325), (.387, -.176+s*.325), 1.635, "oak", .091)
    for radius, y, mat in ((.221, -.526, "cut"), (.186, -.555, "shade"), (.134, -.564, "chalk")):
        k.panel([(radius*cos(i*tau/12), y, 1.409+radius*sin(i*tau/12)) for i in range(12)], mat)
    for x, z in ((-.068, 1.471), (.041, 1.534)):
        k.beam((0, -.575, 1.409), (x, -.575, z), .018, .028, "tar")
    k.roof(0, -.176, 1.083, .996, 1.687, .576, "jade", hip=.113, trim="oak", ribs=4)
    for s in SIDES:
        x = s*.66
        for t in SIDES:
            for i in range(7):
                y = -.694+i*.321
                a = (x, y, 1.134)
                b = (x+t*.248, y, .943)
                c = (x+t*.527, y, .689)
                k.beam(a, b, .029, .034, "blue")
                k.beam(b, c, .029, .034, "blue")
        k.gable_end(x, -.735, .937, .703, .438)
        for i in range(3):
            v = -.348+i*.623
            k.box((s*1.128, v, .458), (.047, .293, .214), "shade")
            for r in SIDES:
                k.box((s*1.154, v+r*.057, .458), (.036, .025, .22), "cut")
            k.box((s*1.142, v, .347), (.118, .336, .045), "stone")
    for i in range(4):
        k.box(((i-1.5)*.521, -.972, .072), (.493, .323, .065), "stone")


def byzantine_med(k):
    # A shaded colonnade on the inner side of the low forecourt; retain
    # both the older street gate and the open strip between it and the hall.
    for u in (-.976, -.48, .016):
        k.arch(u, -.492, .051, .411, .177, .071, .128, n=7)
    k.box((-.479, -.241, .713), (1.542, .659, .108), "chalk")
    k.box((-.73, -.613, .782), (.051, .18, .089), "oak")
    k.roof(-.479, -.232, 1.725, .856, .799, .259, "baked", hip=.623, trim="clay", ribs=6)
    for s in SIDES:
        k.box((-.477+s*.751, -.109, .512), (.085, .113, .329), "chalk")
        k.rail((-.477+s*.751, -.492), (-.477+s*.751, .158), .648, "oak", .092)
    # New polygonal upper lantern, built directly on the four old corner
    # merlons. Open between the amber stone arcades under the ribbed roof.
    x, y = .687, .441
    for s in SIDES:
        k.arch(x, y+s*.31, 1.108, 1.344, .218, .092, .139, n=7)
        for v in SIDES:
            u = x+s*.284
            k.box((u, y+v*.296, 1.292), (.146, .157, .339), "stone")
        k.rail((x+s*.292, y-.38), (x+s*.292, y+.383), 1.493, "chalk", .143)
        for j in range(3):
            v = y+(j-1)*.152
            k.box((x+s*.291, v, 1.283), (.068, .038, .312), "oak")
    k.box((x, y, 1.643), (.808, .815, .111), "chalk")
    def crown(i, r, z):
        return x+r*cos(i*tau/16), y+r*sin(i*tau/16), z
    profile = ((.428, 1.674), (.436, 1.759), (.361, 1.901), (.216, 2.013), (.029, 2.061))
    for j in range(16):
        for i, (a, b) in enumerate(zip(profile, profile[1:])):
            left = crown(j, *a)
            upper = crown(j, *b)
            k.panel([left, crown(j+1, *a), crown(j+1, *b), upper],
                    "clay" if not i else "baked")
            if not j % 2:
                k.beam(left, upper, .026, .033, "clay")
    k.box((x, y, 2.074), (.081, .081, .123), "gold")
    k.box((1.044, -.294, .183), (.149, .564, .24), "stone")
    k.box((1.044, -.294, .337), (.183, .602, .083), "chalk")
    for j in range(3):
        k.box((.558, -1.212+j*.202, .083), (.674, .196, .064), "stone")


def desert_oasis(k):
    # Ventilated wind tower on an earthen dormitory, with a sunken roof
    # court. Leave the striped awning and the eastern stair uncovered.
    u, v = -.791, .644
    k.box((u, v, 1.563), (.591, .564, .534), "stone")
    k.box((u, v, 1.822), (.647, .612, .08), "chalk")
    for s in SIDES:
        for r in SIDES:
            k.box((u+s*.237, v+r*.226, 1.993), (.109, .104, .49), "stone")
        for j in (-1, 0, 1):
            k.box((u+s*.237, v+j*.09, 2.032), (.081, .042, .398), "oak")
            k.box((u+j*.091, v+s*.224, 2.032), (.04, .074, .339), "oak")
        k.box((u+s*.253, v, 2.171), (.16, .561, .09), "cut")
        k.box((u, v+s*.243, 2.171), (.551, .158, .091), "cut")
        for j in range(7):
            x = -.13+(j-3)*.328
            k.box((x, .612+s*.537, 1.391), (.119, .107, .186), "stone")
        k.rail((-1.187, .612+s*.533), (.936, .612+s*.533), 1.466, "chalk", .084)
        k.box((-.13+s*1.043, .612, 1.408), (.098, 1.113, .173), "chalk")
    k.box((u, v, 2.267), (.729, .711, .116), "chalk")
    k.box((u, v, 2.331), (.591, .571, .043), "clay")
    # Open arches cut back to the right of the stair. The original wall is
    # recessed behind the uprights rather than brought to the plot edge.
    for j in (0, 1):
        k.arch(1.209, .291+j*.5, .069, .53, .157, .082, .109, ("stone", "chalk"), 7)
    k.box((1.226, .531, .853), (.423, .879, .095), "chalk")
    k.box((1.231, .531, .761), (.382, .879, .122), "stone")
    for j in range(4):
        k.box((1.37, .214+j*.211, .479), (.098, .076, .608), "oak")
    k.box((-.854, -1.144, .151), (.807, .193, .181), "stone")
    k.box((-.854, -1.144, .267), (.907, .224, .069), "chalk")
    for m in SIDES:
        k.post(-.87+m*.396, -1.131, .068, .391, .121, "stone", "chalk")


def meso_sun(k):
    # Pierced comb in two steps spanning six small voids above the reeds;
    # branch stairs frame an open, not a plaster-filled, sun terrace.
    x, y = .881, .957
    k.box((.797, .132, .207), (.145, .162, .319), "stone")
    k.box((x, y, .209), (1.052, .935, .301), "stone")
    k.box((x, y, .391), (1.113, .98, .083), "chalk")
    for s in SIDES:
        for r in SIDES:
            u, v = x+s*.357, y+r*.304
            k.box((u, v, .743), (.176, .163, .686), "stone")
            for z in (.491, .98):
                k.box((u, v, z), (.221, .228, .101), "clay")
                k.box((u, v, z+.071), (.259, .253, .057), "jade")
        k.box((x, y+s*.309, 1.144), (.99, .272, .169), "chalk")
        k.box((x, y+s*.32, 1.248), (1.033, .289, .091), "clay")
        k.box((x+s*.337, y, 1.18), (.249, .761, .141), "stone")
    k.box((x, y, 1.309), (1.105, .947, .105), "chalk")
    for j in range(7):
        height = (.09, .212, .284, .39, .284, .212, .09)[j]
        u = x+(j-3)*.134
        k.box((u, y, 1.354+height*.5), (.083, .231, height), "jade")
        k.box((u, y, 1.354+height), (.145, .276, .08), "stone")
        k.box((u, y-.438, 1.227), (.108, .086, .09), "jade")
    for i in range(3):
        # The last lip meets the terrace at .4325, not the upper gallery.
        top = .064+(i+1)*(.4325-.064)/3
        k.box((x+.151, -.089+i*.231, top*.5), (.492, .258, top-.057), "stone")
        k.box((x+.151, -.109+i*.231, top-.018), (.51, .23, .036), "chalk")
    # Cane and ochre bindings follow the long main roof; the decorated
    # return runs over the entry without crossing into the training strip.
    for j in range(7):
        u = -.575+(j-3)*.276
        for s in SIDES:
            k.beam((u, .786, 1.217), (u, .786+s*.331, 1.04), .038, .04, "oak")
            k.beam((u, .786+s*.331, 1.04), (u, .786+s*.69, .785), .041, .047, "cut")
        k.box((u, .138, .698), (.117, .156, .131), "jade")
        k.box((u, .052, .698), (.069, .026, .073), "gold")
    k.rail((-1.399, .786), (.273, .786), 1.213, "oak", .072)
    for s in SIDES:
        for i in range(3):
            k.box((s*1.248, -.934+i*.332, .124), (.217, .319, .123), "stone")
        k.box((s*1.248, -1.163, .244), (.276, .253, .375), "clay")
        k.box((s*1.248, -1.163, .437), (.196, .183, .084), "jade")


def steppe_nomad(k):
    # Open yurt smoke crown: pierced lantern on radial staves with ribs
    # under a second weather cap. Original seam network and guy lines stay.
    def pt(i, r, z):
        return -.093+r*cos(i*tau/24), .24+r*.927*sin(i*tau/24), z
    for i in range(24):
        if not i % 3:
            k.beam(pt(i, .342, 1.918), pt(i, .354, 2.246), .049, .061, "oak")
            k.beam(pt(i, .353, 2.21), pt(i, .538, 2.249), .033, .056, "cut")
        for r0, z0, r1, z1, mat in ((.399, 2.184, .555, 2.228, "clay"),
                                    (.555, 2.228, .514, 2.291, "oak"),
                                    (.514, 2.291, .23, 2.398, "chalk"),
                                    (.23, 2.398, .088, 2.419, "reed")):
            k.panel([pt(i, r0, z0), pt(i+1, r0, z0), pt(i+1, r1, z1), pt(i, r1, z1)], mat)
        if not i % 3:
            k.beam(pt(i, .514, 2.294), pt(i, .09, 2.427), .033, .033, "cut")
        # Diamond-stitch valance over the existing rope hem.
        k.panel([pt(i, 1.195, 1.098), pt(i+1, 1.195, 1.098),
                 pt(i+1, 1.195, 1.203), pt(i, 1.195, 1.203)], "clay")
        low, high = pt(i+.5, 1.205, 1.113), pt(i+.5, 1.205, 1.197)
        k.panel([pt(i, 1.205, 1.159), low, high], "gold")
        k.panel([low, pt(i+1, 1.205, 1.159), high], "gold")
    # Deep entrance mat and a pegged, coloured lintel around the existing
    # felt awning; a pair of rolled chests lies outside of the entry path.
    k.box((-.098, -1.128, .122), (.678, .526, .095), "oak")
    k.box((-.098, -1.128, .176), (.557, .497, .019), "clay")
    for j in range(6):
        k.box((-.098, -1.338+j*.081, .189), (.504, .024, .012), "reed" if j % 2 else "jade")
    for s in SIDES:
        u = -.092+s*.393
        k.post(u, -1.226, .076, 1.033, .071, "cut", "tar")
        k.beam((u, -1.227, .751), (u-s*.197, -1.227, .993), .057, .049, "oak")
    k.rail((-.59, -1.228), (.405, -1.228), 1.019, "oak", .078)
    k.box((-.096, -1.236, 1.037), (.458, .114, .117), "clay")
    for j in range(2):
        v = -.443+j*.319
        k.box((1.164, v, .223), (.439, .266, .249), "oak")
        k.beam((.947, v, .384), (1.375, v, .384), .274, .092, "cut", True)
        for s in SIDES:
            k.box((1.164+s*.141, v, .275), (.039, .285, .33), "tar")
