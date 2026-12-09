"""Black-oxide edge fittings for the guild's existing timber hulls and wagons."""
from mesh import plain
from task264_galleon import spar
from task264_west_fleet import strip


def iron():
    return plain("Guild iron · forge-black flats", (.011,.015,.019), .49, .64)


def worn():
    return plain("Guild iron · rubbed arris", (.038,.043,.046), .46, .69)


def rivet(start, end, radius):
    return spar("Peened square-headed guild nail", start, end, radius, radius*.72, worn(), 5)


def black_prop(obj):
    # The original rig and its sealed sculpted end remain intact.
    obj.data.materials[0] = iron()
    if len(obj.data.materials) > 1:
        obj.data.materials[1] = worn()
    return obj


def folded_corner(side, x, y, z, span, drop, reach):
    """Bent angle plate wrapping a timber side onto the top, not a floating badge."""
    def section(t):
        # Sheared corners break the silhouette at the ends of the thin sheathing.
        notch = .77 if abs(t)==1 else 1.
        path = ((.002,-drop*notch),(.013,-drop*notch),(.014,-.006),
                (.006,.007),(-reach*notch,.007),(-reach*notch,-.003),(-.002,-.003))
        return [(side*(x+dx),y+t*span*.5,z+dz) for dx,dz in path]
    strip("Bent iron strap with clipped corners", [section(t) for t in (-1,-.74,.74,1)], iron())
    for t in (-.24,.24):
        yy = y+t*span
        rivet((side*(x+.012),yy,z-.40*drop),(side*(x+.019),yy,z-.40*drop),min(.018,span*.108))
    rivet((side*(x-reach*.53),y,z+.006),(side*(x-reach*.53),y,z+.014),min(.016,reach*.20))


def carriage(key):
    # Longitudinal oak bed timbers have a width of .069 and a top at .261.
    # The upper returns sit on the adjacent deck planks.
    for side in (-1,1):
        for y in (-.274,.266):
            folded_corner(side,.212,y,.281,.162,.092,.088)
    if key == "battering_ram":
        for side in (-1,1):
            for y in (-.348,.328):
                folded_corner(side,.269,y,.479,.086,.034,.037)


def cart():
    # These straps fasten the wooden billet crates, in cargo-local coordinates.
    for side in (-1,1):
        for y in (-.065,.343):
            folded_corner(side,.306,y,.894,.139,.130,.102)


def station(stations,y):
    for (a,w,z),(b,v,h) in zip(stations,stations[1:]):
        if a <= y <= b:
            t=(y-a)/(b-a)
            return w+(v-w)*t,z+(h-z)*t
    raise ValueError(f"Hardware outside hull at {y}")


def vessel(stations, *, raft=False):
    # Leave the large midships planks exposed. At each end the straps follow
    # the original sheer and turn over onto the cambered deck.
    positions = ((-.57,.130),(.10,.105),(.53,.135)) if raft else ((-.78,.175),(-.30,.106),(.59,.197))
    for side in (-1,1):
        for y,span in positions:
            rows=[]
            for t in (-1.,-.77,.77,1.):
                yy=y+t*.5*span
                width,z=station(stations,yy)
                notch=.80 if abs(t)==1 else 1.
                depth=min(z*.79,.165)*notch
                # The flat outer face is below the projecting old oak rubrail;
                # the top edge wraps inside the hull, clear of the flag and cargo.
                out=.009 if raft else .020
                section=((-.002,-depth),(out,-depth),(out+.002,-.010),(.007,.011),
                         (-.086*notch,.015),(-.086*notch,.002),(-.006,-.003))
                rows.append([(side*(width+dx),yy,z+dz) for dx,dz in section])
            strip("Riveted coaming iron folded over clinker planks",rows,iron())
            width,z=station(stations,y)
            offset=.009 if raft else .020
            for dz in (-.045,-min(z*.66,.122)):
                rivet((side*(width+offset),y,z+dz),(side*(width+offset+.010),y,z+dz),.019)
            rivet((side*(width-.045),y,z+.011),(side*(width-.045),y,z+.022),.018)
