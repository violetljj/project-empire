"""The iron guild gunner's uniform over the common human source."""
from task271_official_clothes import panel
from task274_full_people import Issue


class GuildGuard(Issue):
    PIGMENTS={**Issue.PIGMENTS,"brick_wool":("934234","wool"),"gunmetal":("525957","iron")}

    def cloth(self):
        return "brick_wool"

    def tunic(self,rig,role,east,cloth,dye,rows,weights):
        return panel("Red guild coat, leather skirt and iron breastplate",
                     rows,["hide","brick_wool","brick_wool","brick_wool","brick_wool",
                           "hide","gunmetal","gunmetal","gunmetal","brass"],rig,cloth,weights)

    def replace_fittings(self,kit,donor,east,bodice):
        kit.faces.clear()
        kit.face_materials.clear()
        hat=kit.brush("Head")
        hat.loft(((0,.030,1.674,.166,.169),(0,.033,1.696,.172,.18),
                  (0,.038,1.710,.140,.149),(0,.046,1.781,.119,.129),
                  (0,.054,1.826,.069,.086)), "gunmetal",16)
        hat.loft(((0,.030,1.674,.175,.182),(0,.033,1.693,.176,.183)),
                 "brass",16,(False,False))
        chest=kit.brush("Chest")
        for j in range(3):
            z=1.31-.056*j
            chest.plate([(-.176,-.087,z),(-.119,-.147,z+.015),(.111,-.156,z+.015),(.183,-.091,z),
                         (.163,-.101,z-.043),(.088,-.149,z-.037),(-.097,-.145,z-.037)],
                        (0,.018,0),"gunmetal")
            for x in (-.108,.098):
                chest.jewel((x,-.151,z-.011),(.012,.010,.012),"brass")
        chest.plate([(-.211,-.067,1.411),(-.169,-.109,1.435),(.179,-.106,1.182),(.160,-.140,1.149)],
                    (0,.018,0),"team")
        chest.plate([(-.201,.041,1.418),(-.186,.082,1.441),(.142,.188,1.195),(.169,.161,1.163)],
                    (0,-.012,0),"team")
