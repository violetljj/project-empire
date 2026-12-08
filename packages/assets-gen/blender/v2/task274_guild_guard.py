"""The iron guild gunner's charcoal work coat, shoulder baldric, and helmet knot."""
from mathutils import Vector
from task271_official_clothes import panel
from task274_full_people import Issue
from villagers.workwear_parts import surface_tree


def shoulder_baldric(brush, bodice):
    """Fit each edge to the rounded breastplate; a flat quad disappears inside the chest."""
    tree = surface_tree(bodice)
    for side in (-1, 1):
        strips = []
        for step in range(9):
            t = step / 8
            x = -.151 + .272*t
            z = 1.448 - .309*t
            pair = []
            for edge in (-1,1):
                px, pz = x+.025*edge, z+.018*edge
                p, normal, _, _ = tree.ray_cast(Vector((px,side*.6,pz)),Vector((0,-side,0)),1.2)
                if p is None:
                    raise ValueError(f"Shoulder band missed coat at {(px,pz)}")
                pair.append(p+normal*.012)
            strips.append(pair)
        for a,b in zip(strips,strips[1:]):
            brush.plate([a[0],a[1],b[1],b[0]],(0,side*.006,0),"team")


class GuildGuard(Issue):
    PIGMENTS = {**Issue.PIGMENTS,"soot_wool":("53453c","wool"),"gunmetal":("525957","iron")}

    def cloth(self):
        return "soot_wool"

    def sleeves(self,role,east):
        return ["soot_wool"]*5+["hide","felt_bone","hide"]

    def tunic(self,rig,role,east,cloth,dye,rows,weights):
        return panel("Charcoal guild coat, leather skirt and iron breastplate",
                     rows,["hide",*(["soot_wool"]*4),"hide","gunmetal","gunmetal","gunmetal","brass"],
                     rig,cloth,weights)

    def replace_fittings(self,kit,donor,east,bodice):
        kit.faces.clear()
        kit.face_materials.clear()
        hat = kit.brush("Head")
        hat.loft(((0,.030,1.674,.166,.169),(0,.033,1.696,.172,.18),
                  (0,.038,1.710,.140,.149),(0,.046,1.781,.119,.129),
                  (0,.054,1.826,.069,.086)), "gunmetal",16)
        # A broad dyed strip folds over the brim and tails behind the ear.
        hat.loft(((0,.030,1.673,.174,.180),(0,.032,1.693,.177,.185),
                  (0,.039,1.711,.164,.167),(0,.041,1.721,.139,.151)),
                 "team",20,(False,False))
        hat.jewel((.143,.101,1.698),(.035,.026,.027),"team")
        for sx,drop in ((.01,.14),(-.024,.105)):
            hat.plate([(.132+sx,.097,1.706),(.166+sx,.108,1.698),
                       (.174+sx,.167,1.667-drop*.28),(.158+sx,.196,1.706-drop),
                       (.131+sx,.177,1.709-drop),(.143+sx,.141,1.668)],
                      (.006,.003,0),"team")
        chest = kit.brush("Chest")
        for j in range(3):
            z = 1.31-.056*j
            chest.plate([(-.176,-.087,z),(-.119,-.147,z+.015),(.111,-.156,z+.015),(.183,-.091,z),
                         (.163,-.101,z-.043),(.088,-.149,z-.037),(-.097,-.145,z-.037)],
                        (0,.018,0),"gunmetal")
            for x in (-.108,.098):
                chest.jewel((x,-.151,z-.011),(.012,.010,.012),"brass")
        shoulder_baldric(chest,bodice)
