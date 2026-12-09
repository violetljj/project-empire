"""Late-medieval mining guild: slate roofs, brick-infilled bents and civic halls."""

import bpy
from building_fittings import foundation
from task280_guild_groundwork import dress_ground, yard_surface
from task280_guild_masonry import dress_masonry
from task280_guild_banners import guild_banner
from mesh import beam, box, material, mesh, plain, profile_z
from task241.identity_centers_forms import gable
from task274_iron_buildings_defense import DEFENSE, fortification
from task274_iron_buildings_yards import YARDS, yard
from task280_iron_materials import guild_surface
import task280_guild_roofwork as roofer


class GuildSite:
    def __init__(self, role, footprint, work):
        self.role = role
        self.w, self.d = footprint
        self.work = work
        self.stone = material("stone_rough")
        self.cut = material("stone_ashlar")
        self.wood = material("wood_old_planks")
        self.oak = material("wood_bark")
        self.brick = guild_surface("brick",work)
        self.kiln = guild_surface("kiln",work)
        self.slate = guild_surface("slate",work)
        self.sheet = guild_surface("sheet",work)
        self.shingle = self.sheet
        self.iron = guild_surface("iron",work)
        self.soot = guild_surface("soot",work)
        self.brass = material("metal_copper")
        self.dark = plain("Shadow inside a guild doorway", (.040, .028, .021), .94)
        foundation("Earth yard or dressed paving at the registered plot",footprint,.059,yard_surface(role))

    def flag(self, x, y, top, width, height):
        guild_banner(self.role, self.work, (self.w, self.d), (x, y, top), width, height)

    def opening(self, x,y,bottom, width,height, *, stone=False):
        # The pentagonal passage has depth behind the projecting timber lintel.
        top = bottom+height
        p = [(x-width/2,bottom), (x+width/2,bottom), (x+width/2,top-.10*height),
             (x,top), (x-width/2,top-.10*height)]
        face = [(0,1,2,3,4),(9,8,7,6,5)]
        face.extend((i,(i+1)%5,(i+1)%5+5,i+5) for i in range(5))
        mesh("Door deep in the wall rebate",[(xx,yy,zz) for yy in (y-.021,y+.008) for xx,zz in p],face,self.dark)
        section = min(width*.13,.070)
        trim = self.cut if stone else self.wood
        for sign in (-1,1):
            box("Entry jamb",(x+sign*(width/2+section/2),y-.024,bottom+height*.47),
                (section,.068,height*.95),trim,bevel=.005)
            beam("Rebate over the entrance",(x+sign*(width/2+section/2),y-.024,top-height*.10),
                 (x,y-.024,top+.012),section,.066,trim,bevel=0)
        box("Worn entry stone",(x,y-.035,bottom+.015),(width*1.25,.13,.045),self.cut,bevel=.009)

    def hall(self,x,y,w,d,z,h, *, stone=False, roof=None, axis="x", braces=2):
        """Framed upper storey on a worn stone sill; ridge direction changes the street face."""
        lower = z+min(h*.32,.23)
        box("Masonry sill of the framed hall",(x,y,(z+lower)/2),(w*1.023,d*1.025,lower-z),self.stone,bevel=.013)
        top = z+h
        box("Fired-brick wall" if stone else "Firebrick panels between timber bents",
            (x,y,(lower+top)/2),(w,d,top-lower),self.brick,bevel=.009)
        front=y-d*.5-.013
        if stone:
            box("Clinker-brick cornice",(x,y,top-.045),(w+.036,d+.036,.071),self.kiln,bevel=.010)
        else:
            thick=min(w*.069,.075)
            for zz in (lower+.009,top-.018):
                box("Visible oak floor and wall plates",(x,y,zz),(w+.054,d+.055,thick),self.wood,bevel=.003)
            for j in range(braces+1):
                xx=x+w*(j/braces-.5)*.95
                box("Framing post at the joint between bays",(xx,front,(top+lower)/2),
                    (thick,.047,top-lower),self.wood,bevel=0)
            for sign in (-1,1):
                xx=x+sign*w*.48
                yy=y+sign*d*.46
                box("Corner post on the return",(xx,y+d*.48,(top+lower)/2),
                    (thick,.049,top-lower),self.wood,bevel=0)
                beam("Inclined brace in the end bay",(xx,front,lower+.01),
                     (xx-sign*w*min(.23,.8/braces),front,top-.035),thick*.62,.044,self.wood,bevel=0)
                beam("Brace across the return wall",(x+sign*w*.5,yy,lower+.012),
                     (x+sign*w*.5,y,top-.032),thick*.66,.046,self.wood,bevel=0)
        span = d if axis=="x" else w
        rise = span*.48
        length = w if axis=="x" else d
        gable("Dressed slate or plate-metal saddle roof",(x,y),length*1.09,span*1.13,top+.012,rise,
              roofer.covering(self,roof or self.slate),axis=axis)
        roofer.ridge(self,x,y,top+rise,length,span,axis)
        # Blackened flatstock wraps the two exposed eaves, just beneath the
        # existing roof edge. Keep the ridge silhouette and old outer bounds.
        for sign in (-1,1):
            eave=sign*span*.558
            center=(x,y+eave,top+.004) if axis=="x" else (x+eave,y,top+.004)
            size=(length*1.085,.034,.049) if axis=="x" else (.034,length*1.085,.049)
            box("Hand-forged eaves strap",center,size,self.iron,bevel=.003)
        return top+rise

    def windows(self, x,y,z, width, count, size):
        for i in range(count):
            xx=x+width*((i+.5)/count-.5)
            box("Leaded upper light",(xx,y,z),(size*.67,.034,size),self.dark,bevel=.007)
            box("Stone glazing mullion",(xx,y-.022,z),(.019,.018,size*.94),self.cut,bevel=0)

    def tower(self,x,y,z,width,height, *, spire=True):
        top=z+height
        box("Tapered bell-house footing",(x,y,z+.06),(width*1.09,width*1.07,.12),self.stone,bevel=.012)
        box("Square fired-brick tower",(x,y,(top+z)/2),(width,width,height),self.brick,bevel=.017)
        box("Iron girdle below the slate cap",(x,y,top-.055),(width*1.12,width*1.12,.096),self.iron,bevel=.008)
        self.windows(x,y-width*.50-.012,top-.23,width*.76,2,min(.288,height*.30))
        if spire:
            # The four faces line up with the rectangular eaves below.
            r=width*.68
            verts=[(x+sx*r*.85,y+sy*r*.85,top-.012) for sx,sy in ((-1,-1),(1,-1),(1,1),(-1,1))]
            mesh("Steep four-sided slate spire",verts+[(x,y,top+width*.98)],
                 [(0,3,2,1),(0,1,4),(1,2,4),(2,3,4),(3,0,4)],roofer.covering(self,self.slate))
            profile_z("Small copper ferrule",[(width*.047,top+width*.94),(.009,top+width*1.14)],
                      self.brass,center=(x,y),sides=6,cap=True)
            if self.role in {"watch_tower","keep_tower"}:
                roofer.vane(self,x,y,top+width,r=min(.17,width*.22))
        return top

    def chimney(self,x,y,z,size,h):
        box("Brick hearth stack",(x,y,z+h/2),(size,size*.85,h),self.brick,bevel=.008)
        box("Overfired brick chimney crown",(x,y,z+h),(size*1.23,size*1.06,size*.22),self.kiln,bevel=.007)
        # A real dark mouth with four clinker lips at the old cap height.
        for sign in (-1,1):
            box("Black rim on chimney sides",(x+sign*size*.484,y,z+h+size*.107),
                (size*.17,size*.87,size*.094),self.soot,bevel=.002)
            box("Black rim across chimney face",(x,y+sign*size*.375,z+h+size*.107),
                (size*.85,size*.12,size*.094),self.soot,bevel=.002)
        box("Open unlit flue",(x,y,z+h+size*.113),(size*.81,size*.63,.004),self.dark,bevel=0)


HOUSES = {"house_tier1", "house", "house_tier3", "house_v2", "house_v3"}
TOWN = {"town_center_dark", "town_center_feudal", "town_center_castle"}


def dwelling(a, role):
    early = role=="house_tier1"
    high = role=="house_tier3"
    cross = role in {"house_v2","house_v3"}
    x = -.25 if cross else -.10
    y = .18 if early else .13
    w,d = (1.12,.89) if early else (1.27,1.06)
    roof = a.shingle if early or role=="house_v3" else a.slate
    h = .44 if early else .97 if high else .68
    a.hall(x,y,w,d,.07,h,roof=roof,axis="y" if cross else "x")
    a.opening(x+.04,y-d/2-.022,.071,.29,min(.44,h*.75))
    if high:
        a.windows(x,y-d/2-.018,.81,w*.72,3,.17)
        a.hall(.46,-.20,.56,.65,.068,.47,axis="y")
    elif cross:
        yy = -.28 if role=="house_v2" else .31
        a.hall(.47,yy,.58,.67,.067,.42,roof=a.shingle)
    if not early:
        a.chimney(x-.24,y+.18,.07+h+.14,.17,.47 if cross else .38)
    else:
        box("Low woodsman's bench",(x-.23,-.60,.133),(.42,.16,.135),a.oak,bevel=.018)
    a.flag(.43,-.54,.65 if not high else .90,.25,.32)


def civic(a, role):
    w,d=a.w,a.d
    if role in TOWN:
        stage=1+("feudal" in role)+2*("castle" in role)
        h=.52+.18*stage
        a.hall(-.09*w,.12*d,w*.65,d*.40,.072,h,roof=a.shingle if stage==1 else a.slate,braces=4)
        a.opening(-.09*w,-.08*d-.021,.074,.52,.67 if stage>1 else .50)
        a.windows(-.09*w,-.08*d-.016,h-.12,w*.52,3,.17)
        # Low flue on the rear slope. Its crown barely clears the ridge in the
        # dark age; later guild towers remain the dominant vertical form.
        flue_height=.425 if stage==1 else .55+.035*stage
        a.chimney(-.245*w,.185*d,.072+h+.28,.24+.028*stage,flue_height)
        if stage>1:
            a.tower(.272*w,.12*d,.07,.74,1.38+.24*stage)
        if stage==3:
            a.hall(-w*.26,-d*.17,w*.24,d*.31,.069,.80,axis="y")
            a.hall(w*.06,.30*d,w*.26,d*.205,.069,1.13)
        a.flag(.14*w,-.19*d,1.22,.45,.58)
    elif role=="guild_hall":
        a.hall(-.06*w,.10*d,w*.66,d*.50,.078,1.03,axis="y")
        a.hall(.25*w,.17*d,w*.27,d*.42,.069,.66)
        a.opening(-.06*w,-.15*d-.023,.073,.46,.65)
        a.windows(-.06*w,-.15*d-.021,.94,w*.52,4,.18)
        a.flag(-.27*w,-.19*d,1.21,.38,.54)
    elif role=="monastery":
        a.hall(-.08*w,.12*d,w*.46,d*.64,.068,.87,stone=True,axis="y")
        a.hall(.07*w,.17*d,w*.58,d*.25,.07,.77,stone=True)
        a.tower(-.235*w,-.18*d,.07,.60,1.51)
        a.opening(-.015*w,-.205*d,.069,.47,.62,stone=True)
        a.flag(.21*w,-.25*d,.87,.34,.43)
    elif role=="university":
        # Collegiate quadrangle, with an astronomer's lantern above one wing.
        a.hall(0,.25*d,w*.72,d*.29,.074,.91,braces=4)
        for side in (-1,1):
            a.hall(side*.28*w,-.055*d,w*.20,d*.49,.074,.66,axis="y")
        a.tower(-.22*w,.24*d,.46,.57,1.08)
        a.windows(0,d*.105-.022,.72,w*.58,4,.23)
        a.flag(.012,-.27*d,.90,.38,.46)
    elif role=="treasury_vault":
        a.hall(-.08*w,.12*d,w*.58,d*.46,.072,.77,stone=True)
        a.tower(.234*w,.12*d,.069,.64,1.09,spire=False)
        a.opening(-.08*w,-.11*d-.024,.07,.48,.62,stone=True)
        for sign in (-1,1):
            box("Iron-faced stone buttress",(-.08*w+sign*.58,-.11*d-.027,.38),
                (.16,.24,.64),a.stone,bevel=.022)
        a.flag(.25*w,-.20*d,.94,.36,.47)
    elif role=="wonder":
        # A guild cathedral and great merchants' hall on a terraced market stair.
        box("Guild quarter's stone terrace",(0,.23,.27),(w*.84,d*.68,.42),a.cut,bevel=.035)
        a.hall(-.08*w,.11*d,w*.53,d*.33,.48,1.60,stone=True,axis="y")
        a.hall(-.11*w,.15*d,w*.67,d*.16,.49,1.09,stone=True)
        for sign in (-1,1):
            a.tower(-.08*w+sign*w*.185,-.095*d,.46,.85,2.08)
        a.tower(-.08*w,.23*d,.47,.88,2.69)
        a.hall(.30*w,.105*d,w*.17,d*.38,.48,.86,axis="y")
        for i in range(4):
            box("Processional stair",(-.08*w,-.315*d+i*.115,.101+.055*i),
                (w*.45,.161,.09+.11*i),a.cut,bevel=.012)
        a.opening(-.08*w,-.06*d-.028,.49,.80,1.13,stone=True)
        a.flag(.23*w,-.20*d,1.76,.64,.85)
    else:
        raise KeyError(role)


def build(role, footprint, work):
    a=GuildSite(role,footprint,work)
    if role in DEFENSE:
        fortification(a,role)
    elif role in YARDS:
        yard(a,role)
    elif role in HOUSES:
        dwelling(a,role)
    else:
        civic(a,role)
    pieces=list(bpy.context.scene.objects)
    dress_ground(role,pieces,work)
    dress_masonry(pieces,work)
