"""Unworked limestone shelves and a split mass of statuary marble.

All blocks, including the fallen flakes, share the same bedding direction.
No view-specific fronts: an instance can be rotated to any heading on a map.
"""
from math import cos, sin
from random import Random

from nature_ore import outcrop
from stone_quarry_grain import carbonate


# Fault lines in plan, in the stone's local axes. The hollows in the long
# edges continue through the lip into the courses below.
PLATE = ((-.92,-.51),(-.64,-.87),(-.21,-.96),(.07,-.68),(.37,-.83),(.83,-.69),
         (1.,-.29),(.91,.12),(.97,.42),(.36,.97),(-.12,.76),(-.64,.82),(-1.,.19))
TOOTH = ((-.96,-.38),(-.52,-.69),(-.36,-.98),(.61,-.75),(.86,-.49),(.9,.12),
         (.49,.48),(.22,1.),(-.72,.78),(-.93,.32))
SPALL = ((-1.,-.28),(-.42,-.83),(.66,-.73),(1.,.08),(.53,.83),(-.47,.77),(-.94,.42))
WEDGE = ((-.96,-.52),(-.21,-.76),(.52,-.97),(1.,-.46),(.83,.37),(.08,1.),(-.8,.57))
FLAKE = ((-.87,-.52),(.345,-.9),(.99,-.14),(.46,.81),(-.71,.63))


class Quarry:
    def __init__(self, seed, *, compact=False):
        self.rng = Random(seed)
        self.points = []
        self.faces = []
        self.edges = Random(seed+301)
        self.compact = compact

    def ring(self, points, below):
        first = len(self.points)
        self.points.extend(points)
        row = list(range(first,len(self.points)))
        if below:
            for i in range(len(row)):
                self.faces.append((below[i-1], below[i], row[i], row[i-1]))
        else:
            self.faces.append(tuple(reversed(row)))
        return row

    def slab(self, shape, center, size, angle, tilt, *, lean=(0., 0.), split=0., fine=False,
             chips=1., inclined=False):
        """Extrude a cracked footprint around a broad cleavage plane.

        Grounded blocks start flat; on the loose plates both faces share
        the inclination. The smaller chips omit the thin bedding seams.
        """
        rng = self.rng.uniform
        x, y, z = center
        rx, ry, height = size
        c, s = cos(angle), sin(angle)
        # The opposing ledges on either side of a dark seam aren't parallel.
        # The undercut emerges on one side and dies into the opposite cliff.
        if fine and rx < .1:
            bands = [(0., .89), (.57, 1.), (1., .73)]
        elif fine:
            bands = [(0., .91), (.57, 1.), (.91, .901), (1., .754)]
        elif self.compact:
            # Several of these small outcrops flank a single playable
            # deposit. Keep the main bedding joint but omit edge fillets.
            bands = [(0., .842 if inclined else 1.042)]
            if split:
                bands.extend([(split-.064, .953), (split, .801), (split+.056, .98)])
            bands.extend([(.859, .951), (1., .812)])
        elif inclined:
            bands = [(0., .77), (.17, .965), (.52, 1.), (.889, .979), (.948, .938), (1., .872)]
        else:
            bands = [(0., 1.02), (.22, 1.)]
            if split:
                bands.extend([(split-.056, .984), (split, .789), (split+.058, .98)])
            bands.extend([(.776, .953), (.916, .943), (.969, .885), (1., .831)])
        shoulder = [(a+rng(-.062,.062)*chips, b+rng(-.062,.062)*chips,
                     rng(.81,1.13), rng(-.033,.033)*chips, rng(-.127,.039)) for a, b in shape]
        # Chamfer only the long corners. Paired points follow the same
        # bedding slip so the new edge reflects a continuous thin highlight.
        if not fine and not self.compact and max(rx, ry) > .171:
            cut = []
            for i, p in enumerate(shoulder):
                left, right = shoulder[i-1], shoulder[(i+1) % len(shoulder)]
                nearest = min(((q[0]-p[0])*rx)**2+((q[1]-p[1])*ry)**2 for q in (left, right))
                if nearest < .0064 or self.edges.random() < .211:
                    cut.append(p)
                    continue
                shift = self.edges.uniform(.012, .036) / nearest**.5
                for q in (left, right):
                    t = shift*self.edges.uniform(.58, .78)
                    cut.append(tuple(a+(b-a)*t for a,b in zip(p, q, strict=True)))
            shoulder = cut
        previous = None
        for index, (t, radius) in enumerate(bands):
            row = []
            for a, b, weather, displace, recess in shoulder:
                r = radius + displace
                lip = index == len(bands)-1
                if lip:
                    r += recess*chips
                elif index:
                    r += rng(-.020,.026)*chips
                if split and t == split:
                    r += .057*sin(4*a+b)
                u, v = (a*r+lean[0]*t)*rx, (b*r+lean[1]*t)*ry
                cut = tilt[0]*u + tilt[1]*v
                # Give the upper face a wide, unbroken plane, leaving chipping
                # at the rim. Wear is deeper immediately below the top.
                f = t if not index else t + displace*(.21 if lip else .61)*weather
                if not lip and index:
                    f += rng(-.012,.011)*chips
                level = height*f+cut if inclined else max(.02, height+cut)*f
                row.append((x+c*u-s*v, y+s*u+c*v, max(0., z+level)))
            previous = self.ring(row,previous)
        self.faces.append(tuple(previous))

    def debris(self, groups):
        # A few overlapping chips around the low sides, not a radial wreath.
        for x, y, direction, count in groups:
            for _ in range(count):
                t = self.rng.uniform(-.117,.117)
                width = self.rng.uniform(.034,.097)
                dx = self.rng.uniform(-.057,.062)
                x0 = x+t*cos(direction)-dx*sin(direction)
                y0 = y+t*sin(direction)+dx*cos(direction)
                self.slab(FLAKE, (x0,y0,0.),
                          (width,width*self.rng.uniform(.44,.89),width*self.rng.uniform(.39,.78)),
                          direction+self.rng.uniform(-1.,1.), (.29,-.086), fine=True)

    def ledges(self):
        # A dark foot supports the weathering fronts of two displaced beds.
        self.slab(PLATE, (-.02,.019,0), (.605,.478,.168), -.19, (-.044,.094), lean=(-.02,.11))
        self.slab(TOOTH, (-.171,.116,.019), (.377,.317,.437), -.24, (-.174,.256),
                  lean=(-.088,.081), split=.583)
        self.slab(PLATE, (.26,.169,.017), (.298,.256,.34), -.36, (-.29,.187),
                  lean=(-.163,.104), split=.49)
        # Bedding planes breaking free: the upper strata jut out past their supports.
        self.slab(WEDGE, (-.211,.034,.269), (.438,.369,.102), -.241, (-.245,.266),
                  lean=(-.037,.092), inclined=True)
        self.slab(PLATE, (-.142,.121,.413), (.472,.355,.117), -.38, (-.221,.329),
                  lean=(-.125,-.051), inclined=True)
        self.slab(TOOTH, (-.266,.213,.513), (.322,.195,.113), -.346, (-.169,.224),
                  lean=(.0,.135), inclined=True)
        self.slab(WEDGE, (.383,.168,.222), (.224,.268,.209), -.517, (-.287,.272),
                  lean=(.064,.057), inclined=True)
        self.slab(PLATE, (-.195,-.285,.0), (.292,.172,.208), -.322, (-.102,.166),
                  lean=(-.084,.073), split=.55)
        # Fallen flakes lean against the scarp, exposing their broad top faces.
        self.slab(TOOTH, (-.243,-.303,.149), (.359,.223,.069), -.226, (-.07,.194), inclined=True)
        self.slab(WEDGE, (.183,-.355,0), (.231,.188,.118), .464, (.019,.395), lean=(.054,.153))
        self.slab(SPALL, (-.365,.309,0), (.218,.176,.226), -.52, (-.218,-.341))
        self.slab(SPALL, (.136,.358,0), (.21,.152,.233), -.294, (.008,-.64))
        self.slab(PLATE, (.454,-.208,0), (.185,.146,.15), .79, (.026,.42), fine=True)
        self.slab(TOOTH, (-.517,-.144,0), (.114,.15,.182), -.42, (.342,-.012), fine=True)
        self.slab(TOOTH, (-.037,.358,.116), (.283,.136,.087), -.123, (-.296,-.218),
                  lean=(-.07,.27), inclined=True)
        self.slab(SPALL, (-.408,.266,.088), (.177,.202,.112), .43, (.296,-.022),
                  lean=(-.12,-.19), inclined=True)
        self.debris([(-.428,-.431,.17,3), (.362,-.419,.76,5), (.524,.313,1.91,4),
                     (.013,.472,.58,4),(-.584,.189,-1.18,4)])

    def marble(self):
        # A single massive pale exposure with a through cleft. The front lip
        # has broken off along the same line and tipped onto its weathered side.
        bank = ((-1.,-.27),(-.61,-.86),(-.32,-.91),(.057,-.751),(.29,-.88),
                (.94,-.673),(1.,-.24),(.726,.72),(.261,.94),(-.17,.826),(-.77,.81),(-1.,.07))
        self.slab(PLATE, (-.018,.026,0.), (.637,.522,.232), -.21, (-.062,.135), lean=(.018,.02))
        self.slab(bank, (-.097,.135,.011), (.533,.291,.492), .41, (.048,.39),
                  lean=(-.107,-.025), chips=.77)
        self.slab(WEDGE, (.074,-.192,.014), (.416,.211,.398), .377, (-.253,.11),
                  lean=(.101,-.144), chips=.74)
        self.slab(SPALL, (-.319,-.292,.0), (.231,.118,.228), .47, (-.048,.886),
                  lean=(.17,-.022), chips=1.)
        self.slab(WEDGE, (.114,-.379,.0), (.258,.16,.14), -.126, (-.18,.378))
        self.slab(TOOTH, (.427,.134,0.), (.185,.342,.269), .102, (-.501,-.058),
                  lean=(-.106,-.167), split=.46)
        self.slab(TOOTH, (-.407,.254,0.), (.228,.218,.312), -.256, (.094,-.39),
                  lean=(-.064,-.21), split=.58)
        self.slab(SPALL, (-.296,.042,.161), (.294,.181,.39), -.274, (-.38,.312),
                  lean=(-.339,.47), chips=.79)
        self.slab(SPALL, (.397,-.246,.0), (.158,.143,.11), .243, (-.132,.17), fine=True)
        self.slab(WEDGE, (.144,.452,.0), (.207,.148,.134), .17, (.003,-.394))
        self.debris([(-.391,-.418,.33,4), (.406,-.374,.42,3), (.558,.249,-.89,4),
                     (-.267,.441,.98,4),(-.547,.053,1.61,3)])


def stone_deposit(rich=False):
    bed = Quarry(864 if rich else 1039)
    if rich:
        bed.marble()
    else:
        bed.ledges()
    return outcrop("Royal marble cleft" if rich else "Outcropping limestone beds",
                   bed, lambda x,y,z: carbonate(x,y,z,rich), 640)
