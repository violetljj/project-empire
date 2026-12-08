"""Ateliers of Constantinople: brick-bonded ashlar, baked tiles and small colonnaded courts."""
from math import cos, pi, sin

from building_fittings import foundation, team_cloth
from mesh import beam, box, material, mesh, plain, profile_z
from task263_eco import arched_panel
from task271_desert_kit import wall


def course(name, at, size, surface):
    return box(name, at, size, surface, bevel=0)


class Courtyard:
    def __init__(self, footprint, rural=False):
        self.w, self.d = footprint
        self.lime = material("plaster_lime")
        self.stone = material("stone_ashlar")
        self.wood = material("wood_old_planks")
        self.paved = material("terrain_mediterranean_rock")
        self.tile = material("tile_terracotta")
        self.brick = plain("Oxidised cloisonne brick", (.41,.145,.078), .84)
        self.chalk = plain("Hewn chalk voussoirs", (.61,.53,.42), .82)
        self.gold = plain("Brushed coin-gold tesserae", (.53,.326,.114), .51, .24)
        self.dark = plain("Shadow behind arcade and shutter", (.061,.046,.037), .93)
        self.dye = team_cloth()
        ground = material("terrain_mediterranean_turf") if rural else self.paved
        foundation("Weathered land parcel", footprint, .060, ground)

    def roof(self, x, y, span, depth, base, rise):
        # Four inclined planes and an inset ridge. Gutters, rain courses and
        # exposed tile lips share this profile rather than drape across thin air.
        hx, hy = span/2, depth/2
        ridge = max(span*.14, hx-depth*.285)
        vertices = [(x-hx,y-hy,base), (x+hx,y-hy,base), (x+hx,y+hy,base), (x-hx,y+hy,base),
                    (x-ridge,y,base+rise), (x+ridge,y,base+rise)]
        mesh("Hipped cap-and-pan tile roof", vertices,
             [(0,1,5,4),(1,2,5),(2,3,4,5),(3,0,4),(3,2,1,0)], self.tile)
        for sign in (-1,1):
            for i in range(5):
                t=(i-2)/2
                beam("Raised lipped pan seam",(x+ridge*t,y,base+rise+.008),
                     (x+hx*t,y+sign*hy,base+.012),.021,.024,self.brick,bevel=0)
        beam("Weather cap along the ridge",(x-ridge,y,base+rise+.012),
             (x+ridge,y,base+rise+.012),.047,.047,self.brick,bevel=0)

    def hall(self,x,y,span,depth,h,*,sill=.062,roof=True):
        wall("Salt-white plaster over striped masonry",x,y,span,depth,sill,h,self.lime,taper=.012)
        for z,thick,mat in ((sill+.042,.072,self.stone),(h-.106,.042,self.brick),(h-.056,.022,self.brick)):
            course("Masonry bond", (x,y,z),(span+.008,depth+.008,thick),mat)
        front=y-depth/2-.019
        radius=min(span*.112,(h-sill)*.235)
        arched_panel("Recessed oak door", (x,front),(1,0),sill+.002,
                     sill+min(.38,(h-sill)*.56),radius,self.dark)
        for sign in (-1,1):
            xx=x+sign*span*.334
            arched_panel("Small glazed masonry opening",(xx,front),(1,0),h-.246,h-.171,
                         min(.065,span*.062),self.dark)
        if roof:
            self.roof(x,y,span+.088,depth+.092,h+.015,min(depth*.32,.5))
        return h

    def arch(self,x,y,span,bottom,spring,depth,*,accent=True):
        radius=span/2
        pier=min(.117,span*.20)
        for sign in (-1,1):
            course("Ashlar spring pier",(x+sign*(radius+pier*.5),y,(spring+bottom)/2),
                   (pier,depth,spring-bottom),self.chalk)
            course("Brick impost",(x+sign*(radius+pier*.5),y,spring),
                   (pier+.028,depth+.020,.046),self.brick)
        segments=9
        rings=[]
        for zside in (-depth/2,depth/2):
            for r in (radius,radius+pier):
                rings.extend((x+r*cos(i*pi/segments),y+zside,spring+r*sin(i*pi/segments))
                             for i in range(segments+1))
        n=segments+1
        faces=[]
        for i in range(segments):
            faces.extend(((i,i+1,n+i+1,n+i),(2*n+i,3*n+i,3*n+i+1,2*n+i+1),
                          (i,2*n+i,2*n+i+1,i+1),(n+i,n+i+1,3*n+i+1,3*n+i)))
        faces += [(0,n,3*n,2*n),(n-1,3*n-1,4*n-1,2*n-1)]
        arch=mesh("Cut round arch with open intrados",rings,faces,self.chalk)
        if accent:
            arch.data.materials.append(self.brick)
            for poly in arch.data.polygons:
                if poly.index//4 in (2,4,6):
                    poly.material_index=1

    def standard(self,x,y,z,width=.235):
        height=width*1.22
        beam("Bronze-tipped crossbar",(x-width*.65,y,z+.022),(x+width*.65,y,z+.022),.029,.032,self.gold,bevel=0)
        course("Court pennon", (x,y-.006,z-height/2),(width,.020,height),self.dye)
        for w,h in ((width*.12,height*.60),(width*.42,height*.087)):
            course("Simple woven equal-arm cross",(x,y-.024,z-height*.44),(w,.010,h),self.chalk)

    def dome(self,x,y,z,r):
        profile_z("Polygonal lantern",[(r*.90,z),(r*.90,z+r*.44)],self.lime,center=(x,y),sides=16,cap=True)
        profile_z("Clay brick spring course",[(r*.96,z+r*.36),(r,z+r*.45)],self.brick,center=(x,y),sides=16)
        base=z+r*.44
        cap=[(r*cos(pi*i/14),base+r*.76*sin(pi*i/14)) for i in range(7)]+[(.012,base+r*.76)]
        profile_z("Raised-red tile cupola",cap,self.tile,center=(x,y),sides=20,cap=True)
        for i in range(8):
            a=2*pi*i/8
            for k in range(0,6):
                r0,z0=cap[k]; r1,z1=cap[k+1]
                beam("Rib along conch",(x+r0*cos(a),y+r0*sin(a),z0+.009),
                     (x+r1*cos(a),y+r1*sin(a),z1+.009),.023,.023,self.brick,bevel=0)
        course("Ball finial",(x,y,base+r*.76+.031),(.058,.058,.072),self.gold)


def housing(c,role):
    w,d=c.w,c.d
    tier={"house_tier1":1,"house_tier3":3}.get(role,2)
    shift={"house_v2":-.16,"house_v3":.14}.get(role,0)
    x,y=w*shift,d*.16
    c.hall(x,y,w*(.64 if tier==1 else .72),d*.46,.41+.11*tier)
    if tier>=2:
        c.hall(-w*(.19+shift),-d*.155,w*.37,d*.32,.48)
    if tier>=3:
        c.hall(w*.20,d*.20,w*.31,d*.30,1.19,sill=.78)
    if role=="house_v2":
        c.arch(w*.22,-d*.19,w*.21,.068,.24,.102)
    elif role=="house_v3":
        for side in (-1,1):
            course("Attached porch post",(w*(-.25+side*.11),-d*.35,.223),(.055,.060,.32),c.wood)
        c.roof(-w*.25,-d*.31,w*.35,d*.20,.407,.106)
    c.standard(x+w*.21,y-d*.24-.022,.52+.06*tier,.135 if tier==1 else .18)


def civic(c,role):
    w,d=c.w,c.d
    if role.startswith("town_center"):
        tier={"town_center_dark":1,"town_center_feudal":2,"town_center_castle":3,
              "town_center_imperial":4}.get(role,1)
        c.hall(0,d*.19,w*.67,d*.43,.77+.12*tier)
        for i in range(tier+1):
            c.arch((i-tier/2)*w*.15,-d*.081,w*.111,.060,.425+.08*tier,.139)
        if tier>=2:
            c.hall(-w*.266,-d*.245,w*.274,d*.27,.64+.035*tier)
        if tier>=3:
            c.dome(0,d*.16,1.27,w*.185)
            c.hall(w*.262,-d*.23,w*.24,d*.26,.7)
        c.standard(.14*w,-d*.034,.84,.275)
        return
    if role=="wonder":
        # A monumental central church with lower exedrae and a forecourt arcade.
        c.hall(0,d*.15,w*.53,d*.54,1.69,roof=False)
        for s in (-1,1):
            c.hall(s*w*.266,d*.15,w*.248,d*.37,1.12)
            c.dome(s*w*.235,d*.15,1.18,w*.118)
        c.dome(0,d*.15,1.69,w*.242)
        for i in range(5):
            c.arch((i-2)*w*.138,-d*.235,w*.114,.065,.67,.21)
        for s in (-1,1):
            c.hall(s*w*.286,-d*.31,w*.13,d*.144,.78)
        c.standard(w*.21,-d*.242,1.06,.347)
        return
    span=w*(.64 if role=="treasury_vault" else .72)
    c.hall(0,d*.17,span,d*.49,1.03 if role=="university" else .77)
    if role=="guild_hall":
        for i in range(3):
            c.arch((i-1)*w*.19,-d*.18,w*.13,.066,.42,.11)
        c.roof(0,-d*.15,w*.66,d*.22,.742,.179)
    elif role=="university":
        for s in (-1,1):
            c.hall(s*w*.29,-d*.167,w*.225,d*.319,.599)
        c.dome(0,d*.15,1.13,w*.173)
    elif role=="treasury_vault":
        for side in (-1,1):
            x=side*w*.294
            course("Guarded marble pier",(x,-d*.084,.46),(.19,.21,.78),c.stone)
            course("Brass impost",(x,-d*.084,.827),(.225,.246,.074),c.gold)
        c.arch(0,-d*.195,w*.20,.061,.423,.18)
    elif role=="granary":
        for s in (-1,1):
            x=w*.25*s
            profile_z("Large sealed clay storage pithos",[(.10,.06),(.22,.21),(.23,.39),(.14,.53),(.10,.57)],
                      c.brick,center=(x,-d*.22),sides=14,cap=True)
    c.standard(span*.35,-d*.084,.743,.19)


def landmark(c,role):
    from task274_byzantine_buildings_defense import curtain, tower
    w,d=c.w,c.d
    if role=="landmark_feudal_eco":
        c.hall(0,d*.16,w*.59,d*.39,.7)
        for i in range(3):
            c.arch((i-1)*w*.192,-d*.115,w*.15,.065,.402,.104)
        c.roof(0,-d*.124,w*.69,d*.197,.772,.152)
        for s in (-1,1):
            course("Coin chest in the merchant arcade",(s*w*.27,-d*.346,.205),(.36,.24,.27),c.wood)
            course("Bronze lid clasp",(s*w*.27,-d*.346,.347),(.061,.25,.038),c.gold)
    elif role=="landmark_feudal_mil":
        curtain(c,0,-d*.292,w*.78,d*.114,.452)
        c.hall(0,d*.225,w*.58,d*.33,.65)
        for s in (-1,1):
            tower(c,s*w*.31,.014,w*.18,d*.19,.718)
    elif role=="landmark_castle_eco":
        c.hall(0,d*.15,w*.53,d*.53,.91,roof=False)
        c.dome(0,d*.17,.932,w*.20)
        for s in (-1,1):
            c.hall(s*w*.24,d*.07,w*.23,d*.38,.58)
        for i in range(3):
            c.arch((i-1)*w*.172,-d*.246,w*.141,.064,.486,.120)
    elif role=="landmark_castle_mil":
        c.hall(0,d*.212,w*.72,d*.351,.9)
        for i in range(4):
            x=(i-1.5)*w*.177
            c.arch(x,-d*.011,w*.14,.064,.501,.144)
            course("Drill boundary of the academy",(x,-d*.295,.196),(.137,.092,.252),c.stone)
        for s in (-1,1):
            c.standard(s*w*.311,-d*.081,.712,.166)
    elif role=="landmark_imperial_eco":
        c.hall(0,d*.204,w*.76,d*.38,1.067)
        c.dome(0,d*.216,1.271,w*.136)
        for s in (-1,1):
            c.hall(s*w*.281,-d*.176,w*.20,d*.34,.657)
        for i in range(4):
            c.arch((i-1.5)*w*.154,-d*.143,w*.124,.062,.543,.148)
        course("Inlaid gold market counter",(0,-d*.343,.239),(w*.326,.173,.105),c.gold)
    elif role=="landmark_imperial_mil":
        curtain(c,0,d*.12,w*.84,d*.159,1.075)
        for s in (-1,1):
            tower(c,s*w*.314,d*.143,w*.188,d*.225,1.36)
            c.hall(s*w*.226,-d*.21,w*.27,d*.29,.646)
        for i in range(4):
            course("Heavy iron-bound stores",((i-1.5)*.24,-d*.34,.141),(.18,.173,.151),c.dark)
    else:
        raise KeyError(role)
    c.standard(-w*.19,-d*.138,.767,.215)


def build(role,footprint,work):
    from task274_byzantine_buildings_defense import FORTS, fort
    from task274_byzantine_buildings_yards import YARDS, yard
    c=Courtyard(footprint,role in {"olive_estate","farm","terraced_vineyard","lumber_camp"})
    if role.startswith("house"):
        housing(c,role)
    elif role in FORTS:
        fort(c,role)
    elif role in YARDS:
        yard(c,role)
    elif role.startswith("landmark_"):
        landmark(c,role)
    elif role.startswith("town_center") or role in {"wonder","granary","university","treasury_vault","guild_hall"}:
        civic(c,role)
    else:
        raise KeyError(f"No Byzantine workshop for {role}")
