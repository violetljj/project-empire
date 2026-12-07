"""Civilian, levy and professional issue dress for Frostwolf and Solaris."""
from math import sin, tau

from mathutils import Vector

from task271_foot_role import national_badge
from task271_official_clothes import panel
from task274_foot_livery import dye_fittings
from task274_pilot_warriors import fur_yoke, hand_gear, nordic_cap, patterned_chest, plume, sun_mark, wolf_mark

NORD="nordic_viking"
SUN="meso_sun"
SPECIAL={"frost_berserker":"shield_swordsman","saga_champion":"shield_swordsman",
         "eagle_scout":"skirmisher","solar_captive_laborer":"villager"}
LIGHT={"archer","skirmisher","eagle_scout","militia"}
ARMORED={"spearman","halberdier","heavy_crossbowman","shield_swordsman","frost_berserker","saga_champion"}
CIVIC={"villager","field_pioneer","petard","solar_captive_laborer"}
BANNERS={"hospitaller_standard"}
COURT={"king","monk"}
SHIELDED={"shield_swordsman","skirmisher","militia"}


class Issue:
    from task274_pilot_warriors import Wardrobe as Pilot
    PIGMENTS={
        **Pilot.PIGMENTS,
        "rust_wool":("935f47","wool"),"anchor_wool":("596872","wool"),
        "light_hide":("aa9474","leather"),"sedge":("b09c6f","linen"),
        "caiman":("69723d","leather"),"ochre_wool":("bb893f","wool"),
        "red_quilt":("a05843","linen"),"blue_dye":("6e8d79","linen"),
    }
    custom_shield=True
    dye_fittings=staticmethod(dye_fittings)

    def __init__(self,style,role,rig,ref,fitting):
        self.nord=style==NORD
        self.role=role
        self.rig=rig
        self.reference=ref
        self.fitting=fitting

    def cloth(self):
        r=self.role
        if self.nord:
            return ("sedge" if r in CIVIC else "rust_wool" if r in COURT|{"frost_berserker","militia"}
                    else "anchor_wool" if r in LIGHT|BANNERS else "tar_wool")
        return ("sedge" if r in CIVIC else "red_quilt" if r in ARMORED else "blue_dye"
                if r in COURT|BANNERS else "cotton_armor")

    def tunic(self,rig,role,east,cloth,dye,rows,weights):
        base=self.cloth()
        trim="fur_dark" if self.nord else "ochre_wool"
        tags=[trim,base,trim,base,base,"hide",base,base,base,"felt_bone"]
        return panel("Split work smock" if self.role in CIVIC else "Insignia coat",
                     rows,tags,rig,cloth,weights)

    def sleeves(self,role,east):
        cloth=self.cloth()
        cuff="fur_base" if self.nord and self.role in ARMORED else "hide" if self.nord else "red_quilt"
        return [cloth]*5+[cuff,"felt_bone",cuff]

    def replace_fittings(self,kit,donor,east,bodice):
        r=self.role
        kit.faces.clear()
        kit.face_materials.clear()
        if self.nord:
            if r in ARMORED-{"frost_berserker"}:
                nordic_cap(kit)
            else:
                wool_cap(kit,r)
            if r in ARMORED|{"king","hospitaller_standard"}:
                fur_yoke(kit)
        elif r=="eagle_scout":
            eagle_head(kit)
        elif r in ARMORED|{"king"}:
            plume(kit)
            patterned_chest(kit,bodice)
        else:
            cloth_wrap(kit,r)
        if donor in SHIELDED and r not in {"frost_berserker"}:
            national_badge(kit,self.rig,self.reference,self.fitting,donor,False,replace_shield=True,
                badge=wolf_mark if self.nord else sun_mark,shield_extent=.275 if self.nord else .244)
        if r in {"frost_berserker","saga_champion"}:
            hand_gear(kit,True)
        if self.nord:
            brooch(kit,r)
        elif r not in ARMORED|{"king","eagle_scout"}:
            feathers(kit,"Head",r)
        if donor not in SHIELDED or r=="frost_berserker":
            sling_shield(kit,self.nord,r)


def wool_cap(kit,role):
    b=kit.brush("Head")
    tall=.105 if role=="king" else .063 if role in {"monk","frost_berserker"} else .032
    color="fur_base" if role in COURT|{"frost_berserker"} else "sedge"
    b.loft(((0,.033,1.678,.133,.145),(0,.038,1.709,.153,.164),
            (0,.048,1.752+tall,.123,.127),(0,.057,1.764+tall,.063,.071)),color,16)
    b.loft(((0,.032,1.684,.142,.151),(0,.041,1.712,.148,.168)),
           "brass" if role=="king" else "fur_dark",16,(False,False))


def cloth_wrap(kit,role):
    b=kit.brush("Head")
    top=1.814 if role in BANNERS|{"archer"} else 1.776
    b.loft(((0,.037,1.675,.128,.143),(0,.041,1.709,.135,.147),
            (0,.052,1.743,.133,.143),(0,.067,top,.046,.067)),
           "cotton_armor" if role in CIVIC|COURT else "caiman",16)
    b.loft(((0,.031,1.691,.139,.151),(0,.037,1.716,.142,.155)),
           "red_quilt" if role in BANNERS|LIGHT else "sedge",16,(False,False))


def feathers(kit,bone,role):
    head=kit.brush(bone)
    for i in range(5):
        root=Vector((-.065+.033*i,.09,1.716))
        height=.27 if role in LIGHT|BANNERS else .186
        tip=root+Vector((.038*(i-2),.080,height-.028*abs(i-2)))
        mid=root.lerp(tip,.57)
        head.plate([root,mid-Vector((.018,0,0)),tip,mid+Vector((.018,0,0))],
                   (0,.011,0),"team" if i%2==0 else "sedge")


def eagle_head(kit):
    b=kit.brush("Head")
    b.loft(((0,.041,1.706,.124,.148),(0,.057,1.765,.145,.162),
            (0,.078,1.839,.104,.132),(0,.083,1.881,.072,.091)),"caiman",18)
    b.plate([(-.081,-.055,1.834),(0,-.212,1.792),(.081,-.055,1.834),
             (.031,-.128,1.748),(0,-.171,1.702),(-.036,-.141,1.747)],(0,.020,.015),"ochre_wool")
    feathers(kit,"Head","eagle_scout")
    for s in (-1,1):
        b.plate([(s*x,y,z) for x,y,z in ((.069,.093,1.797),(.159,.129,2.062),
                (.182,.196,2.113),(.188,.207,1.942),(.160,.165,1.790))],(0,.008,0),"team")


def brooch(kit,role):
    chest=kit.brush("Chest")
    chest.jewel((.110,-.141,1.385),(.031,.012,.031),"brass")
    if role=="king":
        chest.plate([(-.151,.121,1.398),(.188,.111,1.409),(.147,.259,.908),
                    (-.150,.254,.897)],(0,.018,0),"rust_wool")


def sling_shield(kit,nord,role):
    if role=="frost_berserker":
        r=.203
    elif role in CIVIC|COURT:
        r=.171
    else:
        r=.226
    # Nordic ownership appears on a proper round shield with a bound edge;
    # Solaris equips foot specialists with round boards and coloured feathers.
    from task274_foot_livery import round_shield
    from task274_pilot_warriors import shield_marks
    chest=kit.brush("Chest")
    pos=Vector((.211,.114,1.215))
    n=Vector((.8,-.6,0))
    u=Vector((.6,.8,0))
    up=Vector((0,0,1))
    round_shield(chest,pos,n,u,up,r)
    if nord:
        shield_marks(chest,pos,n,u,up,[((-.096,-.041),(.102,.058),(.094,.014),(-.082,-.071))],"felt_bone")
