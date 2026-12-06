"""Residential courts and the three ranks of the axial government precinct."""
from mesh import mesh
from task271_east_forms import (EARTH,STONE,WOOD,awning,bins,block,column,cover,crock,
                               emblem,hall,steps,stick,wall,yard)


def house_tier1(fp,work):
    yard(fp)
    hall(work,-.06,.30,1.30,1.14,.06,.55,.31,hip=.77,up=.065)
    awning(.24,-.315,.62,.60,.41)
    crock(-.63,-.54,.062,.116,.26)
    bins(-.48,-.76,.062,.49,.20,.15)
    wall(.866,.15,1.24,.25,"y")
    block("Single cottage stoop",(.06,-.49,.085),(.35,.34,.06),STONE)


def house_tier3(fp,work):
    yard(fp,STONE)
    hall(work,-.10,.14,1.65,1.36,.06,.83,.29,hip=.61,colonnade=True)
    hall(work,-.12,.24,1.34,1.11,1.107,.56,.39,hip=.56,up=.115)
    for x in (-.72,.47):
        column("First-floor loggia post",x,-.495,.26,.54,.046)
    block("Raised balcony parapet",(-.125,-.49,.50),(1.24,.069,.18),WOOD)
    steps(-.10,-.44,.06,.50,.17)
    emblem(work,.55,-.63,1.00,.26,.35)
    crock(.77,.31,.06,.116,.272)


def house_v2(fp,work):
    yard(fp)
    hall(work,-.20,.24,1.36,1.23,.06,.79,.40,hip=.79)
    # An annex for an extended household forms the enclosed east side of the yard.
    hall(work,.61,-.22,.61,1.02,.06,.47,.23,hip=.57,open_shed=True)
    wall(-.70,-.54,.59,.31)
    emblem(work,-.52,-.53,.86,.24,.34)
    steps(-.18,-.22,.06,.45,.14)
    crock(.56,-.45,.065,.109,.232)


def house_v3(fp,work):
    yard(fp)
    hall(work,.16,.36,1.53,1.10,.06,.70,.38,hip=.62)
    wall(-.84,-.12,1.23,.36,"y")
    wall(.77,-.37,.77,.32,"y")
    # The weaver's lane house opens to a fabric-drying rack, not another tile pavilion.
    for x in (-.59,.48):
        stick("Clothesline support",(x,-.60,.064),(x,-.60,.84),.049)
    stick("Bamboo drying rail",(-.68,-.60,.822),(.59,-.60,.822),.040)
    from building_fittings import team_cloth
    mesh("Dyed bolt folded over the courtyard rail",
         [(-.48,-.611,.82),(-.02,-.611,.82),(-.02,-.64,.37),(-.48,-.63,.40),
          (-.02,-.55,.60),(-.48,-.55,.62)],[(0,1,2,3),(1,0,5,4)],team_cloth())
    crock(.67,-.62,.063,.14,.26)


def center(fp,work,tier):
    yard(fp,STONE)
    # Keep the original TASK-241 axial composition and the raised hall at the rear. Rebuild
    # the masonry and windows using fewer bevels; the 241 raw versions exceed 9k–13k tris.
    platform=.30+.075*tier
    block("City hall raised terrace",(0,.40,platform*.5+.031),(3.13,2.39,platform-.061),STONE)
    steps(0,-.795,.061,1.16,platform-.061,.61,4)
    for side in (-1,1):
        wall(side*1.73,.11,3.36,.38+.035*tier,"y")
        block("Paved lateral forecourt",(side*1.05,-1.32,.085),(.70,.70,.05),STONE)
        for py in (-1.48,1.64):
            block("Court corner buttress",(side*1.73,py,.39),(.23,.26,.65),EARTH)
    top=hall(work,0,.43,3.07,2.31,platform,.83+.09*tier,.60,hip=.68,colonnade=True,up=.219)
    if tier:
        hall(work,0,.44,1.87+(.14*tier),1.62,top-.33,.53+.08*tier,.42,hip=.49)
        for x in (-1.43,1.43):
            block("Court entry guard booth",(x,-1.34,.46),(.51,.45,.80),EARTH)
            cover("Little guard booth roof",work,x,-1.33,.70,.65,.86,.26,hip=.55,up=.07,detail=-1 if tier==2 else 0)
    if tier==2:
        hall(work,0,.49,1.20,1.03,top+.52,.40,.39,hip=.46,up=.120)
    for side in (-1,1):
        if tier:
            emblem(work,side*1.08,-1.18,1.54+.10*tier,.50,.74)
        else:
            emblem(work,side*.87,-.69,platform+.81,.38,.56)
    for i in range(3):
        block("Flagstone down the centre of the ward",(0,-1.46-i*.17,.079),(1.12,.145,.038),STONE)


def town_center_dark(fp,work): center(fp,work,0)
def town_center_feudal(fp,work): center(fp,work,1)
def town_center_castle(fp,work): center(fp,work,2)
