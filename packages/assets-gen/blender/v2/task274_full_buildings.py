"""The two national construction kits: keel-built timber and painted limestone."""
from math import cos, sin, tau
from mathutils import Euler

from building_fittings import banner, foundation
from mesh import beam, box, material, mesh, plain, profile_z, tube
from task241.identity_centers_forms import gable
from task271_desert_kit import wall
from task274_pilot_buildings import bulged_stave_wall, shield


DEFENSE = {"field_stakes","harbor_fort","keep_tower","outpost","palisade_gate",
           "palisade_wall","stone_bastion","stone_gate","stone_wall","watch_tower"}
CRAFT = {"arsenal","blacksmith","forge","iron_rail_depot","mill","obsidian_forge","siege_workshop","steam_foundry"}
YARDS = {"archery_range","barracks","farm","lumber_camp","market","mining_camp","war_camp"}
CIVIC = {"granary","guild_hall","monastery","runestone_circle","treasury_vault","university","wonder"}
TOWN = {"town_center_dark":1,"town_center_feudal":2,"town_center_castle":3}
HOUSES = {"house":2,"house_tier1":1,"house_tier3":3,"house_v2":2,"house_v3":2}


class Site:
    def __init__(self,style,fp,work):
        self.north=style=="nordic_viking"
        self.style,self.w,self.d,self.work=style,*fp,work
        self.stone=material("stone_rough" if self.north else "stone_limestone")
        self.cut=material("stone_ashlar" if self.north else "plaster_lime")
        self.wood=material("wood_bark" if self.north else "wood_old_planks")
        self.plank=material("wood_old_planks")
        self.thatch=material("terrain_grass" if self.north else "thatch_reed")
        self.iron=material("metal_iron")
        self.earth=material("terrain_talus" if self.north else "terrain_dirt_road")
        self.red=plain("Iron ochre wash",(.42,.074,.030),.84)
        self.teal=plain("Malachite mineral wash",(.083,.31,.237),.85)
        self.dark=plain("Dark entrance baffle",(.029,.022,.013),.93)
        foundation("Irregular court and exact occupation boundary",fp,.064,self.earth)

    def flag(self,x,y,z,scale):
        if self.north:
            shield(x,y,z,scale,0,self.wood,self.iron)
        else:
            banner(self.style,self.work,(x,y,z+scale*.9),scale*1.35,scale*1.45,
                   support="wood_old_planks",floor=max(.064,z-scale*.73))

    def doorway(self,x,y,z,w,h):
        box("Shadowed door return",(x,y+.012,z+h*.45),(w,.070,h),self.dark,bevel=.008)
        sill=self.wood if self.north else self.cut
        for direction in (-1,1):
            box("Door jamb with dressed edge",(x+direction*w*.52,y,z+h*.53),(.068,.087,h*1.10),sill,bevel=.012)
        box("Broad lintel",(x,y-.007,z+h*1.08),(w+.16,.107,.073),sill,bevel=.011)
        box("Shared stone doorstep",(x,y-.082,z+.018),(w+.09,.195,.076),self.stone,bevel=.011)

    def hall(self,x,y,w,d,z,h,roof="roof"):
        lower=z+.081
        ground=self.stone
        wall("Irregular fitted masonry plinth",x,y,w+.046,d+.038,z,lower,ground,taper=.017)
        front=y-d/2
        if self.north:
            for s in (-1,1):
                bulged_stave_wall("Convex stave run",x+s*w*.331,front+.021,w*.34,.075,lower,self.plank,height=h)
            box("Sealed stave hall rear",(x,y+d*.47,lower+h*.51),(w,.078,h),self.plank,bevel=.005)
            for side in (-1,1):
                box("Dark hall end timbers",(x+side*w*.462,y,lower+h*.49),(.077,d,h),self.plank,bevel=.012)
            for yy in (front+.010,y+d*.46):
                for i in range(5):
                    xx=x+w*(i/4-.5)*.942
                    beam("Salt-bitten load-bearing staves",(xx,yy,lower),(xx,yy+.019,lower+h+.03),
                         .059,.065,self.wood,bevel=.007)
                beam("Sill scarf and tie beam",(x-w*.501,yy,lower+h),(x+w*.501,yy,lower+h),
                     .069,.077,self.wood,bevel=.008)
            self.doorway(x,front-.035,lower,w*.275,min(h*.85,.79))
            if roof!="flat":
                rise=min(.82,d*.52)
                gable("Cleft deck under swept roof",(x,y),w*1.12,d*1.17,lower+h-.017,rise,
                      self.plank,upsweep=rise*.20)
                gable("Curved turf blanket",(x,y),w*1.025,d*1.10,lower+h+.055,rise*.97,self.thatch,
                      upsweep=rise*.18)
                ridge=[(x+w*t,y,lower+h+rise+.062+abs(t)**1.5*rise*.28)
                       for t in (-.57,-.36,-.15,0,.19,.39,.56)]
                tube("Upswept ridge tree",ridge,.038,self.wood,sides=6)
        else:
            wall("Pale plastered battered room",x,y,w,d,lower,lower+h,self.cut,taper=min(.065,w*.085))
            for zl,m in ((lower+.058,self.stone),(lower+h-.068,self.red),(lower+h-.116,self.teal)):
                box("Painted masonry skins continuing through return",(x,y,zl),(w-.018,d-.016,.060),m,bevel=.008)
            self.doorway(x,front-.020,lower,w*.253,min(.76,h*.84))
            box("Overhanging corbel course",(x,y,lower+h+.018),(w*1.085,d*1.085,.075),self.stone,bevel=.014)
            if roof!="flat":
                gable("Dry reed-overstone roof",(x,y),w*1.04,d*1.16,lower+h+.047,d*.335,self.thatch)
            for s in (-1,1):
                box("Tall mineral-set stone quoin",(x+s*w*.394,front+.015,lower+h*.465),
                    (.087,.075,h*.88),self.stone,bevel=.009)
            return lower+h+.063
        return lower+h

    def court_stones(self,x,y,w):
        for i in range(4):
            box("Split walk flags",(x+w*(i/3-.5),y,.087),(.23*w,.18,.044),self.stone,bevel=.010)

    def architecture(self,role):
        if role in DEFENSE:
            fortify(self,role)
        elif role=="dock":
            dock(self)
        elif role in YARDS:
            yard(self,role)
        elif role in CRAFT:
            craft(self,role)
        elif role in HOUSES or role in TOWN or role in CIVIC:
            quarters(self,role)
        else:
            raise KeyError(f"Unknown national workshop: {role}")


def quarters(a,role):
    w,d=a.w,a.d
    if role=="runestone_circle":
        ring_stones(a)
        return
    stage=HOUSES.get(role,TOWN.get(role,3))
    civic=role in CIVIC or role in TOWN
    giant=role=="wonder"
    yard_depth=d*(.14 if civic else .24)
    center=(.135 if role.endswith("_v2") else -.135 if role.endswith("_v3") else 0)
    if a.north:
        area=.87 if civic else .75
        crest=a.hall(center,.12*d,w*area,d*.55,.068,.32+.161*stage)
        if stage>=3:
            if giant:
                # Open the seaward forecourt of the wonder with a lightweight
                # carved colonnade rather than a duplicate hall.
                for i in range(7):
                    x=w*(-.36+i*.12)
                    beam("Carved oath column",(x,-d*.307,.081),(x,-d*.28,.86+.08*(i%2)),
                         .106,.109,a.wood,bevel=.009)
                beam("Public oath lintel",(-w*.40,-d*.28,.89),(w*.41,-d*.28,.89),.115,.12,a.plank)
            else:
                x,y=-w*.24,-d*.27
                span,depth=w*.41,d*.34
                box("Shallow stone annex footing",(x,y,.118),(span,depth,.111),a.stone,bevel=.011)
                box("Rear stave lean-to",(x,y,.338),(span*.97,depth*.93,.354),a.plank,bevel=.006)
                gable("Lean-to turf crest",(x,y),span*1.08,depth*1.06,.503,depth*.29,a.thatch,upsweep=.047)
                a.doorway(x,y-depth*.48,.170,span*.28,.219)
        if role in {"guild_hall","treasury_vault","university"}:
            for s in (-1,1):
                beam("Lean-to wind brace",(s*w*.34,-d*.34,.088),(s*w*.29,-d*.14,crest),.07,.07,a.wood)
    else:
        rise=.15+.13*stage
        box("Building's own raised court",(0,.09*d,.065+rise*.38),(w*.89,d*.76,rise*.78),a.stone,bevel=.023)
        crest=a.hall(center,.15*d,w*.68,d*.49,.066+rise,.31+.168*stage,roof="roof" if role in HOUSES else "flat")
        for i in range(stage+1):
            y=-d*.30-i*.076
            z=.064+rise*(stage+1-i)/(stage+1)
            box("Processional stair treads",(center,y,(z+.064)/2),(w*.31,.106,z-.064),a.cut,bevel=0)
        if stage>=3 and civic:
            a.hall(-w*.22,d*.15,w*.21,d*.27,crest,.29 if not giant else .62,roof="flat")
            a.hall(w*.22,d*.15,w*.21,d*.27,crest,.29 if not giant else .62,roof="flat")
    a.court_stones(center,-d*.37,max(.51,w*.34))
    a.flag(w*(.27 if a.north else .37),-.20*d,crest*.77,min(w*.088,.32))
    if role in ("granary","treasury_vault"):
        box("Grain enclosure or strongbox plinth",(w*.22,-yard_depth,.20),(w*.21,.36,.24),
            a.wood if a.north else a.stone,bevel=.022)


def ring_stones(a):
    for i in range(8):
        ang=i*tau/8
        x,y=.76*cos(ang),.70*sin(ang)
        h=.32+.115*(i%3)
        block=box("Grainy rune boundary monolith",(x,y,.06+h/2),(.19,.22,h),a.stone,bevel=.025)
        block.rotation_euler.z=ang+.17
        for j,z in enumerate((.16,.215,.27)):
            beam("Notched rune",(x-.046,y-.116,z),(x+.039,y-.116,z+.036*(1-2*(j%2))),
                 .020,.019,a.red,bevel=0)
    box("Central flat offering stone",(0,0,.141),(.541,.438,.173),a.cut,bevel=.029)
    a.flag(0,-.075,.495,.147)


def dock(a):
    w,d=a.w,a.d
    # An open loading water gate and the landward, roofed repair shed.
    a.hall(-w*.17,d*.236,w*.55,d*.322,.067,.506,roof="roof")
    boards=19
    for n in range(boards):
        yy=-d*.451+n*d*.81/(boards-1)
        box("Waterline wharf board",(w*.19,yy,.128),(.883,.108,.054),a.plank,bevel=.006)
    for side in (-1,1):
        for yy in (-.41*d,-.12*d,.19*d):
            x=w*.19+side*.392
            profile_z("Rounded wharf bollard",[(.048,.045),(.058,.281),(.041,.32)],
                      a.wood,center=(x,yy),sides=9,cap=True)
    a.flag(w*.313,-d*.18,.498,.139)


def fortify(a,role):
    w,d=a.w,a.d
    gate=role.endswith("_gate")
    wall_key=role.endswith("_wall") or gate
    timber=role.startswith("palisade") or a.north and role in {"outpost","watch_tower","field_stakes"}
    if role=="field_stakes":
        for i in range(7):
            x=w*(i/6-.5)*.82
            beam("Sharpened field stake",(x,.19,.075),(x,-.28,.436+.055*(i%2)),.056,.058,a.wood,bevel=.007)
        a.flag(.11,.126,.32,.087)
    elif wall_key and timber:
        for i in range(9):
            x=w*(i/8-.5)
            if gate and abs(x)<w*.22:
                continue
            x*=.88
            top=.38+.12*(i%3==0)+.09*gate
            profile_z("Tapered stake head",[(.050,.060),(.058,top-.116),(.010,top)],
                      a.wood,center=(x,.019*sin(i)),sides=7,cap=True)
        if gate:
            beam("Pierced gate lintel",(-w*.31,0,.47),(w*.31,0,.47),.069,.058,a.plank)
        else:
            beam("Horizontal lashed rail",(-w*.453,-.052,.24),(w*.453,-.052,.24),.057,.047,a.plank)
        a.flag(0 if not gate else w*.31,-.052,.39,.087)
    elif wall_key:
        stretches=((-w*.354,w*.267),(w*.354,w*.267)) if gate else ((0,w*.929),)
        for x,span in stretches:
            wall("Splayed masonry segment",x,0,span,d*.55,.066,.431,a.stone,taper=.025)
            box("Overstated stone cap",(x,0,.433),(span+.012,d*.58,.087),a.cut,bevel=.011)
        if gate:
            box("Clear gateway lintel",(0,0,.46),(w*.555,d*.29,.092),a.cut)
        a.flag(0,-d*.254,.465,.111)
    else:
        keep=role in {"stone_bastion","harbor_fort"}
        a.hall(0,.077*d,w*(.746 if keep else .65),d*(.60 if keep else .65),.067,
               (.79 if keep else .54)+min(.4,.058*w),roof="flat")
        h=.821+min(.631,.147*w)
        for sx in (-1,1):
            x=sx*w*(.35 if keep else .31)
            for sy in (-1,1):
                y=sy*d*.318
                base=.184+.014*int(a.north)
                width=w*(.17 if keep else .16)
                if a.north:
                    beam("Cross braced corner support",(x,y,.10),(x,y,h-.024),width,width,a.wood)
                    beam("Splayed corner tie",(x-sx*width*.8,y,base),(x,y,h-.03),.068,.082,a.plank)
                else:
                    wall("Battered corner block",x,y,width,width,.067,h,a.stone,taper=.024)
                box("Corner watch deck",(x,y,h),(width*1.51,width*1.41,.079),a.plank if a.north else a.cut)
                for dx in (-1,1):
                    box("Raised corner merlon",(x+dx*width*.47,y,h+.083),
                        (.068,width*1.10,.117),a.wood if a.north else a.stone,bevel=.006)
        a.flag(w*.215,-d*.38,h*.82,min(.19,w*.137))


def craft(a,role):
    w,d=a.w,a.d
    a.hall(-w*.155,d*.15,w*.58,d*.44,.069,.62)
    a.flag(-w*.26,-d*.13,.64,min(w*.084,.189))
    if role in {"blacksmith","steam_foundry","obsidian_forge","forge"}:
        # The shared furnace IDs have local hearths, not steam technology.
        heat=plain("Banked red charcoal bed",(.42,.059,.015),.63)
        x=w*.28
        for zz,r in ((.17,.280),(.34,.224),(.56,.157),(.72,.121)):
            profile_z("Battered masonry furnace ring",[(r,zz-.108),(r*.91,zz+.050)],
                      a.stone,center=(x,d*.14),sides=10,cap=True)
        box("Pigmented fire-mouth",(x,d*.14-.213,.19),(.225,.054,.143),heat,bevel=.018)
        box("Rough service anvil",(x,-d*.29,.173),(.23,.15,.12),a.iron,bevel=.012)
    elif role in {"mill","iron_rail_depot"}:
        x=w*.254; y=d*.16; r=min(w*.19,.37)
        for j in range(10):
            ang=tau*j/10
            beam("Exposed wooden wheel arm",(x,y,.46),(x+r*cos(ang),y,.46+r*sin(ang)),
                 .049,.053,a.wood,bevel=.007)
            a0,a1=ang,ang+tau/10
            beam("Scarf joint along paddle wheel",(x+r*cos(a0),y,.46+r*sin(a0)),
                 (x+r*cos(a1),y,.46+r*sin(a1)),.052,.096,a.plank,bevel=.009)
        box("Bearing stone",(x,y+.089,.25),(.19,.165,.355),a.stone,bevel=.016)
    else:
        for i in range(3):
            yy=d*(.243-i*.214)
            for j in range(3):
                beam("Stored seasoned stock",(w*.098,yy,.112+j*.061),(w*.403,yy+.061,.125+j*.061),
                     .078,.060,a.wood,bevel=.007)


def yard(a,role):
    w,d=a.w,a.d
    squat=role in {"farm","lumber_camp","mining_camp"}
    a.hall(-w*.218,d*.262,w*(.49 if squat else .59),d*(.32 if squat else .403),.066,
           .40 if squat else .60)
    a.flag(w*.235,d*.145,.52,w*.082)
    if role=="farm":
        leaves=plain("Young salt meadow crop",(.12,.237,.041),.88)
        for i in range(5):
            y=-d*.34+i*d*.113
            box("Rounded row of planted soil",(0,y,.098),(w*.79,.155,.064),a.earth,bevel=.008)
            for j in range(8):
                x=w*(j/7-.5)*.68
                mesh("Three forked shoots above the ploughed furrow",
                     [(x-.042,y,.124),(x+.047,y,.124),(x+.056,y-.018,.235),(x,y+.045,.225),
                      (x-.061,y+.045,.202)],[(0,1,2),(0,1,3),(0,1,4)],leaves)
    elif role in {"archery_range","barracks","war_camp"}:
        for i in range(3):
            x=w*(i/2-.5)*.59
            shade="nordic wooden shield faced butt" if a.north else "ash target and stela"
            r=.101+.011*(i%2)
            z=.29+.035*(i%2)
            beam(shade,(x,-d*.29,.083),(x,-d*.29,z+.044),.045,.047,a.plank)
            shield(x,-d*.29,z,r,0,a.wood,a.iron)
    elif role=="market":
        for i in (-1,1):
            x=i*w*.263
            a.hall(x,-d*.191,w*.32,d*.249,.066,.248)
    elif role=="mining_camp":
        for i in range(8):
            x=w*(-.36+.10*i); y=-d*.20+.086*cos(i*4)
            box("Separate fractured stones at mine entrance",(x,y,.13),(.16,.17,.13),
                a.stone,bevel=.026,rotation=Euler((0,.11*i,.66*i)).to_matrix())
    else:
        for i in range(7):
            yy=-d*.361+i*d*.096
            beam("Tally-marked split trunks",(-w*.267,yy,.108),(w*.428,yy+.017,.13+.016*(i%2)),
                 .091,.083,a.wood,bevel=.010)


def build(style,role,footprint,work):
    if role == "castle":
        from regional_castles import build_castle
        build_castle(style, footprint, work)
        return
    Site(style,footprint,work).architecture(role)
