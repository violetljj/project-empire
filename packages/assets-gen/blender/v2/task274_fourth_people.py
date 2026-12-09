"""Tailored purple-district and iron-guild foot uniforms on the common anatomical source."""
from math import cos, sin, tau

from task271_foot_role import national_badge
from task271_official_clothes import panel
from task274_full_people import Issue, SHIELDED
from task274_guild_guard import shoulder_baldric
from task274_pilot_warriors import shield_marks


ROMAN = "byzantine_med"
IRON = "ironforge_guild"
WORKERS = {"villager","field_pioneer","petard"}
MISSILES = {"archer","skirmisher","hand_cannoneer","heavy_crossbowman"}
LINE = {"spearman","halberdier","shield_swordsman","pavise_warden","heavy_crossbowman"}


def mosaic(brush,centre,normal,right,up):
    tesserae = [((0,.144),(.045,.059),(0,.020),(-.045,.059)),
                ((.135,.009),(.067,.054),(.024,.010),(.067,-.028)),
                ((0,-.123),(.046,-.061),(0,-.010),(-.046,-.061)),
                ((-.135,.009),(-.067,.053),(-.024,.010),(-.067,-.028))]
    shield_marks(brush,centre,normal,right,up,tesserae,"brass")


def makers_mark(brush,centre,normal,right,up):
    # Fitted iron guild punch: a squared anvil over a forked foot.
    mark = ((-.130,.059),(.115,.059),(.095,.012),(.056,.001),(.046,-.044),
            (.091,-.069),(.091,-.086),(-.092,-.086),(-.096,-.068),(-.039,-.043),(-.048,.004))
    shield_marks(brush,centre,normal,right,up,[mark],"cream")


def head_dress(kit,role,roman):
    head = kit.brush("Head")
    if role=="king":
        cap = "wine" if roman else "oxblood"
        head.loft(((0,.03,1.675,.121,.137),(0,.033,1.711,.145,.15),(0,.04,1.784,.123,.136),
                   (0,.047,1.833,.064,.071),(0,.052,1.84,.023,.035)),cap,16)
        head.loft(((0,.026,1.685,.149,.155),(0,.029,1.728,.152,.156)),"brass",16,(False,False))
        for k in range(6):
            a=tau*k/6
            x,y=.147*sin(a),.028-.149*cos(a)
            head.jewel((x,y,1.739),(.018,.017,.032),"brass")
        for side in (-1,1):
            if roman:
                for i in range(4):
                    head.jewel((side*.132,.012,1.683-i*.024),(.010,.010,.017),"cream")
        if not roman:
            head.jewel((0,.049,1.85),(.017,.018,.034),"brass")
    elif role=="monk":
        head.loft(((0,.038,1.676,.132,.149),(0,.045,1.710,.135,.148),
                   (0,.045,1.845,.119 if roman else .066,.118),
                   (0,.046,1.875,.113 if roman else .024,.114 if roman else .044)),
                  "charcoal" if roman else "flax",16)
        head.loft(((0,.032,1.681,.141,.152),(0,.040,1.711,.140,.151)),
                  "wine" if roman else "brown",16,(False,False))
    elif role=="archer" and roman:
        # A district bowman's forward-folded cap, not the guild's flat feathered bonnet.
        head.loft(((0,.035,1.677,.116,.141),(0,.041,1.717,.132,.151),
                   (0,.053,1.787,.106,.122),(0,.034,1.854,.076,.092),
                   (-.010,-.013,1.885,.044,.065),(-.014,-.068,1.869,.019,.033)),
                  "flax",16)
        head.loft(((0,.032,1.69,.133,.153),(0,.038,1.720,.133,.152)),
                  "team",16,(False,False))
        chest=kit.brush("Chest")
        chest.plate([(-.168,-.050,1.445),(-.076,-.095,1.493),(.101,-.082,1.479),
                     (.186,-.04,1.423),(.119,-.135,1.397),(-.082,-.153,1.357)],
                    (0,.014,0),"flax")
    elif role in WORKERS or role in {"archer","skirmisher","militia"}:
        broad = .169 if role=="villager" and not roman else .138
        crown = .115 if role in {"archer","field_pioneer","skirmisher"} else .085
        head.loft(((0,.033,1.685,broad,.143),(0,.036,1.704,broad+.019,.165),
                   (.015,.041,1.747,.117,.133),(.032,.061,1.702+crown,.071,.087)),
                  "flax" if roman else ("brown" if role in WORKERS else "oxblood"),16)
        head.loft(((0,.034,1.694,broad+.016,.162),(0,.038,1.712,broad+.007,.157)),
                  "team",16,(False,False))
        if role=="archer":
            head.plate([(.067,.095,1.704),(.097,.108,1.712),(.172,.176,1.821),
                        (.151,.175,1.807),(.10,.152,1.742)],(.004,.003,0),"cream")
    elif roman:
        head.loft(((0,.033,1.673,.141,.150),(0,.034,1.720,.142,.153),(0,.042,1.772,.106,.119),
                   (0,.048,1.84,.041,.056),(0,.053,1.858,.014,.020)),"pewter",16)
        head.loft(((0,.031,1.684,.147,.153),(0,.035,1.711,.146,.155)),"brass",16,(False,False))
        for side in (-1,1):
            head.plate([(side*x,y,z) for x,y,z in ((.097,-.076,1.726),(.135,.039,1.705),
                    (.097,.053,1.544),(.076,-.033,1.566))],(.006*side,.002,0),"mail")
    else:
        # Swept-back sallet rather than the signature gunner's level kettle brim.
        head.loft(((0,.074,1.662,.139,.192),(0,.065,1.694,.150,.186),
                   (0,.052,1.721,.139,.161),(0,.053,1.792,.092,.121),
                   (0,.059,1.815,.028,.041)),"gunmetal",16)
        head.loft(((0,.069,1.674,.149,.194),(0,.068,1.692,.153,.192)),
                  "pewter",16,(False,False))


def mantle(kit,royal,roman):
    brush = kit.brush("Chest")
    color = ("wine" if royal else "charcoal") if roman else ("oxblood" if royal else "flax")
    for side in (-1,1):
        for i in range(4):
            a,b= i/4,(i+1)/4
            def point(t,lower):
                return (side*(.061+.153*t+.01*lower),.14-.117*t+.061*lower,
                        1.481-.056*t-lower*(.436-.058*t))
            brush.plate([point(a,0),point(b,0),point(b,1),point(a,1)],(0,.007,0),color)
        brush.plate([(side*.074,-.108,1.457),(side*.112,-.131,1.440),
                     (side*.119,-.158,1.170),(side*.080,-.164,1.157)],(0,.012,0),
                    "brass" if royal else "flax" if roman else "brown")


def armor(kit,roman,heavy):
    chest=kit.brush("Chest")
    rows=3 if heavy else 2
    for row in range(rows):
        z=1.403-row*.066
        if roman:
            for i in range(-2,3):
                x=.064*i + (.014 if row%2 else 0)
                y=-.152+.044*(abs(i)/2)**2
                chest.plate([(x+dx,y,z+dz) for dx,dz in
                    ((-.035,.008),(.035,.008),(.034,-.044),(.004,-.068),(-.034,-.050))],
                    (0,.008,0),"pewter" if (i+row)%4 else "brass")
        else:
            chest.plate([(-.150,-.102,z),(-.075,-.159,z+.028),(.013,-.170,z+.034),
                         (.141,-.118,z+.004),(.143,-.111,z-.031),(.006,-.168,z-.049),
                         (-.133,-.117,z-.039)],(0,.009,0),"gunmetal")
    for side in (-1,1):
        shoulder=kit.brush("Arm."+("L" if side==1 else "R"))
        shoulder.plate([(side*.156,-.057,1.444),(side*.221,-.047,1.449),
                        (side*.270,-.041,1.390),(side*.241,-.061,1.354),
                        (side*.184,-.074,1.383)],(0,.062,0),"pewter" if roman else "gunmetal")


class FourthFoot(Issue):
    PIGMENTS={**Issue.PIGMENTS,"wine":("784253","wool"),"sea":("657476","linen"),
              "flax":("c9ba9c","linen"),"brown":("705845","leather"),
              "oxblood":("854e3c","wool"),"soot":("504842","wool"),
              "pewter":("99978d","iron"),"gunmetal":("515958","iron"),"mail":("83827c","mail")}

    def __init__(self,style,role,rig,ref,fitting):
        super().__init__(style,role,rig,ref,fitting)
        self.roman=style==ROMAN
        if not self.roman:
            from task280_iron_harness import PIGMENTS
            self.PIGMENTS={**self.PIGMENTS,**PIGMENTS}

    def cloth(self):
        if not self.roman:
            return "coal_wool"
        if self.role=="king":
            return "wine" if self.roman else "oxblood"
        if self.role=="monk":
            return "charcoal" if self.roman else "flax"
        if self.role in WORKERS:
            return "flax" if self.roman else "brown"
        if self.role in MISSILES:
            return "sea" if self.roman else "soot"
        return "wine" if self.roman else "oxblood"

    def tunic(self,rig,role,east,cloth,dye,rows,weights):
        color=self.cloth()
        hem="cream" if role=="monk" else ("brass" if self.roman else "hide")
        if role in {"king","monk"}:
            rows=[[(x*1.04,y*1.045,z-.103*(1-min(1,max(0,(z-.80)/.32)))) for x,y,z in row] for row in rows]
        tags=[hem,color,hem,color,color,"hide",color,color,color,hem]
        if not self.roman:
            from task280_iron_harness import BREAST
            if role in BREAST:
                tags[6:10]=["blued","planished","planished","turned_edge"]
        return panel("District chiton" if self.roman else "Workshop doublet",rows,tags,rig,cloth,weights)

    def sleeves(self,role,east):
        cloth=self.cloth()
        cuff="pewter" if role in LINE else "hide"
        return [cloth]*5+[cuff,"brass" if self.roman and role in LINE else "flax",cuff]

    def replace_fittings(self,kit,donor,east,bodice):
        kit.faces.clear()
        kit.face_materials.clear()
        role=self.role
        if self.roman:
            head_dress(kit,role,True)
        else:
            from task280_iron_harness import MORIONS, SALLET, foot_harness, morion, sallet
            if role in MORIONS:
                morion(kit,role=="halberdier")
            elif role in SALLET:
                sallet(kit,role=="heavy_crossbowman")
            else:
                head_dress(kit,role,False)
            foot_harness(kit,role,self.rig)
        if role in {"king","monk","hospitaller_standard"}:
            mantle(kit,role=="king",self.roman)
        elif self.roman and (role in LINE or role=="hand_cannoneer"):
            armor(kit,self.roman,role in LINE)
        if donor in SHIELDED:
            badge_start=len(kit.face_materials)
            national_badge(kit,self.rig,self.reference,self.fitting,donor,False,replace_shield=True,
                          badge=mosaic if self.roman else makers_mark,
                          shield_extent=.274 if donor=="shield_swordsman" else .230)
            if not self.roman:
                kit.face_materials[badge_start:]=["blued" if tag=="team" else tag
                                                 for tag in kit.face_materials[badge_start:]]
        elif role=="pavise_warden":
            national_badge(kit,self.rig,self.reference,self.fitting,donor,self.roman)
        shoulder_baldric(kit.brush("Chest"),bodice)
        if role in WORKERS:
            waist=kit.brush("Spine")
            waist.loft(((.136,-.083,.903,.042,.021),(.137,-.085,.938,.049,.030),
                        (.138,-.084,.985,.044,.024)),"hide",10)
            if not self.roman:
                waist.plate([(-.16,-.061,1.048),(.12,-.093,1.048),(.131,-.139,.798),
                             (-.135,-.153,.756)],(0,.011,0),"brown")
