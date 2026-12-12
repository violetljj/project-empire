"""The stock of a stall and the tools of a grain merchant. Units are tiles."""
from math import cos, sin, tau

from artisan_production_yards import Yard, block
from mesh import material, mesh, plain, profile_z, tube


class Exchange(Yard):
    def __init__(self, style, work):
        super().__init__(style, False)
        self.work = work
        self.lime = material("plaster_lime")
        self.sand = material("earth_rammed")
        self.thatch = material("thatch_reed")
        self.linen = material("cloth_linen")
        self.stone = material("stone_limestone")
        self.shade = plain("Unlit shutters", (.031,.019,.013), .94)
        self.red = plain("Iron oxide paint", (.38,.071,.033))
        self.honey = plain("Honey wheat", (.649,.378,.102), .91)
        self.ceramic = plain("Sea glaze", (.054,.23,.208), .41)
        self.clay = plain("Unglazed terracotta", (.415,.155,.073), .78)
        self.indigo = plain("Dyers indigo", (.059,.115,.178))
        self.olive = plain("Olive skins", (.227,.309,.056))
        self.purple = plain("Black figs", (.133,.045,.074))
        self.silver = plain("Tin measure", (.294,.318,.284), .41,.44)
        self.pier = self.oak
        self.wall = self.lime
        self.earth = material("terrain_dry_track")
        self.stripes = (self.red,self.indigo)
        if style == "east_asia":
            self.pier = self.red
            self.stripes = (self.indigo,self.red)
        elif style == "steppe_nomad":
            self.wall = material("cloth_felt")
            self.stripes = (self.clay,self.ceramic)
        elif style == "desert_oasis":
            self.pier,self.wall = self.stone,self.sand
            self.stripes = (self.team,self.clay)
            self.earth = material("terrain_desert_track")
        elif style == "nordic_viking":
            self.pier,self.wall = self.dark,self.oak
            self.stripes = (self.indigo,self.clay)
        elif style == "byzantine_med":
            self.pier,self.wall = self.stone,self.lime
            self.stripes = (self.purple,self.honey)
        elif style == "meso_sun":
            self.pier,self.wall = self.stone,self.stone
            self.stripes = (self.ceramic,self.red)
        elif style == "ironforge_guild":
            from task280_iron_materials import guild_surface
            self.pier,self.wall = self.dark,guild_surface("brick",work)
            self.stripes = (self.clay,self.olive)


def apron(a, width):
    # Don't put the model on a square slab. The foundation breaks into the
    # ground before the corners; leave an open entrance to the central aisle.
    rim = [(-1,-.46),(-.952,-.754),(-.783,-.91),(-.41,-.938),(-.136,-1),
           (.233,-.962),(.496,-.909),(.805,-.921),(.971,-.713),(1,-.406),
           (.965,.159),(.971,.71),(.81,.92),(.311,.957),(-.292,1),(-.782,.942),
           (-.961,.791),(-.963,.442),(-.94,-.015)]
    n=len(rim)
    v=[(x*w*width/2,y*w*width/2,z) for w,z in ((1,0),(.922,.059)) for x,y in rim]
    faces=[tuple(range(n)),tuple(range(n,2*n))]
    faces.extend((i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n))
    mesh("Trodden approach",v,faces,a.earth)
    if width==3 and a.style!="steppe_nomad":
        for i in range(9):
            block("Worn paving",(.024*sin(2*i),-1.156+i*.273,.067),
                  (.506+.056*cos(i*5),.255,.039),a.foot)


def turned(name,x,y,z,profile,surface,n=9):
    rings=[(r,z+h) for r,h in profile]
    profile_z(name,rings,surface,center=(x,y),sides=n,cap=True)


def cask(a,x,y,z,r=.145):
    h=2.21*r
    turned("Oak cask",x,y,z,[(r*.86,0),(r,h*.41),(r,h*.63),(r*.86,h)],a.oak,10)
    for k in (.17,.78):
        turned("Hoop",x,y,z+k*h,[(r*.97,0),(r*.97,h*.066)],a.iron,10)
    turned("Cask end",x,y,z+h-.005,[(r*.771,0),(r*.765,.013)],a.plank,10)


def jug(a,x,y,z,r,paint):
    # Amphorae have a turned lip, a recessed mouth and fired loop handles.
    contour=((.49,0),(.99,1.32),(.83,1.72),(.42,1.97),(.42,2.37),
             (.533,2.39),(.533,2.51),(.29,2.51),(.29,2.22))
    turned("Storage jar",x,y,z,[(u*r,h*r) for u,h in contour],paint)
    for d in (-1,1):
        tube("Loop handle",[(x+d*r*u,y,z+h*r) for u,h in
                            ((.4,2.27),(.982,2.18),(1.07,1.91),(.82,1.627))],.113*r,paint,sides=4)


def sack(a,x,y,z,r,open_top=False,fill=None):
    path=[(.80,0),(.97,.32),(1.,1.08),(.842,1.55)]
    path += [(.919,1.64),(.723,1.64),(.73,1.43)] if open_top else [(.314,1.882),(.521,2.147)]
    turned("Woven grain sack",x,y,z,[(u*r,h*r) for u,h in path],a.linen)
    if open_top:
        turned("Measured grain",x,y,z,[(r*.739,r*1.50),(r*.696,r*1.62),(.012,r*1.91)],
               fill or a.honey)
    else:
        turned("Sack tie",x,y,z+r*1.814,[(r*.433,0),(r*.465,r*.154)],a.dark)


def fruit(a,x,y,z,paint):
    block("Turned tray",(x,y,z+.032),(.312,.311,.068),a.oak)
    for d in (-1,1):
        block("Crate rim",(x,y+d*.144,z+.072),(.311,.028,.067),a.plank)
    verts,faces=[],[]
    for i in range(7):
        u=x+(i%3-1)*.09 if i<6 else x+.013
        v=y+(-.059 if i<3 else .039) if i<6 else y
        w=z+.108+.012*sin(i*5)+(.069 if i==6 else 0)
        n=len(verts)
        verts.extend([(u,v,w-.053),(u,v,w+.056)])
        verts.extend((u+.054*cos(tau*j/5),v+.054*sin(tau*j/5),w) for j in range(5))
        for j in range(5):
            p,q=n+j+2,n+(j+1)%5+2
            faces.extend(((n,p,q),(n+1,q,p)))
    mesh("Heaped fruit",verts,faces,paint)


def bolt(a,x,y,z,paint):
    tube("Dyed wool bolt",[(x,y-.178,z),(x,y+.126,z)],.077,paint,sides=9)
    tube("Reed core",[(x,y-.199,z),(x,y-.171,z)],.034,a.plank,sides=7)
    tube("Coarse binding",[(x,y-.078,z),(x,y-.054,z)],.08,a.flax,sides=9)


def catch(a,x,y,z):
    # Laid head-to-tail in a shallow salt trough.
    block("Salted catch",(x,y,z+.033),(.9,.29,.065),a.plank)
    for d in (-1,1):
        block("Salt trough lip",(x,y+d*.141,z+.084),(.901,.028,.094),a.oak)
    for i in range(6):
        u=x-.37+.145*i
        d=(-1)**i
        profile=[(-.132,.052),(-.062,.018),(.039,.054),(.111,.038),(.137,.01)]
        vertices=[(u+r*cos(tau*j/5),y+v*d,z+.117+r*sin(tau*j/5))
                  for v,r in profile for j in range(5)]
        faces=[(j*5+k,j*5+(k+1)%5,j*5+5+(k+1)%5,j*5+5+k) for j in range(4) for k in range(5)]
        mesh("Silver fish",vertices,faces+[tuple(range(5)),tuple(range(20,25))],a.silver)
