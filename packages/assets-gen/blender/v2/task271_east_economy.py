"""Work visible from above: paddies, timber yard, pithead, mill, bins and stalls."""
from math import cos,pi,sin
from mesh import mesh,plain,profile_z
from task271_east_forms import (EARTH,LIME,STONE,WOOD,awning,bins,block,clay,column,cover,crock,
                               emblem,hall,lacquer,steps,stick,wall,wheel,yard)


def farm(fp,work):
    yard(fp)
    water=plain("Shallow paddy water",(.10,.18,.154),.28)
    young=plain("Rooted jade seedlings",(.112,.245,.067),.89)
    mature=plain("Ripening rice panicles",(.36,.325,.10),.86)
    for row in range(2):
        for col in range(2):
            x=-.72+1.40*col
            y=-.76+1.04*row
            block("Flooded paddy bounded by high earth bund",(x,y,.073),(1.20,.86,.027),water)
            leaves=[]; faces=[]
            for i in range(8):
                for j in range(5):
                    cx=x-.51+.145*i
                    cy=y-.33+.156*j
                    for k in range(3):
                        a=(k*2*pi/3)+i*.27+j*.17
                        level=.185+.063*row+.018*sin(i+2*j)
                        n=len(leaves)
                        leaves.extend([(cx-.018*sin(a),cy+.018*cos(a),.084),
                                       (cx+.018*sin(a),cy-.018*cos(a),.084),
                                       (cx+.100*cos(a),cy+.100*sin(a),level)])
                        faces.append((n,n+1,n+2))
            mesh("Rows of maturing rice" if row else "Rows of young rice",leaves,faces,mature if row else young)
    hall(work,-.81,1.06,.97,.64,.06,.38,.23,open_shed=True)
    awning(.42,.983,.50,.61,.57)
    crock(.63,1.20,.06,.12,.23)


def lumber_camp(fp,work):
    yard(fp)
    hall(work,-.29,.41,1.28,.88,.06,.76,.31,hip=.69,open_shed=True)
    for layer,count in ((0,5),(1,4),(2,2)):
        for j in range(count):
            y=-.83+layer*.062+j*.121
            x=.088+.047*sin(j+layer)
            stick("Squared and bark-on log ends",(x-.67,y,.145+layer*.115),
                  (x+.57,y+.013,.151+layer*.115),.122,.122,"wood_bark" if j%2==0 else WOOD)
    for px in (.42,.83):
        for side in (-1,1):
            stick("Cross buck for sorting sawn timber",(px,-.03+side*.14,.07),(px,-.03-side*.09,.51),.067)
    stick("Rough timber waiting on trestles",(.27,-.019,.41),(.92,-.019,.41),.126,.15,"wood_bark")
    emblem(work,-.71,-.14,.85,.26,.36)


def mining_camp(fp,work):
    yard(fp)
    # Sunken shaft is a dark opening inside a stepped stone collar, with an overhead lifting frame.
    block("Mine mouth in shadow",(-.17,-.19,.069),(1.06,.80,.02),plain("Pit head darkness",(.037,.029,.021),.98))
    for sign in (-1,1):
        block("Shaft riser and crib",(-.17+sign*.51,-.19,.157),(.109,.88,.18),WOOD)
        block("Mortised horizontal crib",(-.17,-.19+sign*.40,.155),(.97,.094,.19),WOOD)
    for x in (-.68,.37):
        for sign in (-1,1):
            stick("Pit timber bent",(x,-.20+sign*.42,.10),(x,-.20+sign*.095,1.18),.090)
    stick("Winch lintel",(-.80,-.20,1.179),(.57,-.20,1.18),.116)
    wheel("Lifting drum",.365,-.21,.969,.214,axis="x",spokes=3)
    stick("Hanging hoist line",(-.15,-.22,1.15),(-.15,-.22,.29),.021,.021,plain("Tarred hemp",(.135,.098,.062),.94))
    crock(-.15,-.22,.237,.10,.15,WOOD)
    hall(work,.14,.69,1.14,.52,.06,.42,.21,open_shed=True)
    for i in range(6):
        profile_z("Sorted stone and ore",[(.135,.07),(.16,.136),(.092,.199+.029*sin(i))],
                  "stone_rough",center=(.60+(i%2)*.14,-.74+i//2*.15),sides=6,cap=True)
    emblem(work,-.70,.24,.81,.234,.35)


def mill(fp,work):
    yard(fp)
    hall(work,-.15,.31,1.39,1.11,.13,.77,.43,hip=.58)
    block("Stone-lined tailrace",(.715,-.10,.073),(.54,1.73,.024),STONE)
    block("Flowing millrace",(.715,-.10,.113),(.413,1.72,.054),plain("Millrace green",(.13,.25,.233),.32))
    for x in (.478,.952):
        for j in range(7):
            block("Coping stone",(x,-.838+.246*j,.128),(.067,.239,.109),STONE)
    for x in (.607,.823):
        wheel("Mill drive/willow rim",x,-.055,.57,.407,axis="x",spokes=5)
    from mathutils import Quaternion
    from mesh import box
    for i in range(12):
        t=i*pi/6
        centre=(.715,-.055+.415*cos(t),.57+.415*sin(t))
        box("Mill drive/oak bucket",centre,(.297,.086,.041),WOOD,bevel=.004,rotation=Quaternion((1,0,0),t))
    stick("Mill drive/axle",(.21,-.055,.57),(.993,-.055,.57),.079)
    for y in (-.27,.16):
        stick("Trestle",(.952,y,.16),(.952,-.055,.514),.064)
    block("Outboard bearing",(.952,-.055,.51),(.09,.19,.05),lacquer())
    for i in range(5):
        stick("Spillway slats",(.501,-.76+i*.058,.192),(.928,-.76+i*.058,.192),.038)
    for j in range(3): crock(-.69+j*.245,-.45,.06,.101,.25)
    emblem(work,-.62,-.28,.87,.237,.34)


def granary(fp,work):
    yard(fp,STONE)
    for x,y,r,h in ((-.41,.32,.44,.90),(.43,.47,.35,.78)):
        for a in range(4):
            column("Stone vermin stop",x+cos(a*pi*.5)*r*.65,y+sin(a*pi*.5)*r*.65,.06,.27,.055)
        profile_z("Ribbed grain bin on staddle stones",[(r*.95,.29),(r,.34),(r,h+.21),(r*.93,h+.28)],
                  EARTH,center=(x,y),sides=14,cap=True)
        for z in (.42,h+.105):
            profile_z("Raised hoop around grain store",[(r*1.014,z),(r*1.014,z+.042)],
                      WOOD,center=(x,y),sides=14,cap=False)
        cover("Tiled lid of the grain store",work,x,y,r*2.36,r*2.32,h+.25,.345,hip=.23,detail=0)
    bins(-.28,-.49,.069,.82,.42,.28)
    steps(-.28,-.70,.06,.49,.21,.23,2)
    emblem(work,.57,-.34,.98,.29,.43)


def market(fp,work):
    yard(fp,STONE)
    hall(work,0,.79,2.42,1.14,.06,.79,.37,hip=.60,open_shed=True)
    for x in (-.76,.74):
        awning(x,-.433,.94,.95,.69, mat=plain("Unbleached stall canvas",(.59,.49,.34),.91) if x<0 else None)
        bins(x,-.45,.07,.78,.34,.42)
        for i in range(3): crock(x-.25+i*.24,-.42,.48,.086,.16+.035*(i%2))
    for i in range(4): crock(-1.07+i*.28,.44,.06,.126,.29)
    block("Exchange counter",(0,.64,.343),(1.43,.30,.49),WOOD)
    emblem(work,-.01,-1.06,1.12,.34,.53)


def ward_workshop(fp,work):
    yard(fp)
    hall(work,-.24,.38,1.30,.97,.06,.72,.32,hip=.62,colonnade=True)
    # A loom projects into the craft court; a clay firing hearth occupies its other corner.
    for x in (-.75,.065):
        stick("Loom standard",(x,-.53,.07),(x,-.40,.86),.071)
    for z in (.19,.75):
        stick("Cloth roller",(-.80,-.45,z),(.13,-.45,z),.069)
    from building_fittings import team_cloth
    mesh("Freshly woven bolt on the loom",[(-.69,-.49,.74),(-.011,-.49,.74),(-.011,-.59,.23),(-.69,-.59,.23)],
         [(0,1,2,3)],team_cloth())
    for i in range(6):
        stick("Warp threads",(-.65+i*.113,-.48,.75),(-.65+i*.113,-.46,.84),.015)
    profile_z("Round potter's firing hearth",[(.25,.063),(.282,.22),(.254,.35),(.141,.49),(.096,.51)],
              EARTH,center=(.59,-.405),sides=12,cap=True)
    for y in (.12,.42): crock(.69,y,.064,.103,.22)


def guild_hall(fp,work):
    yard(fp,STONE)
    hall(work,.02,.47,2.37,1.52,.34,.98,.54,colonnade=True,hip=.61,up=.16)
    block("Masons' raised guild terrace",(.02,.44,.20),(2.14,1.39,.29),STONE)
    steps(.02,-.28,.06,1.04,.28,.46,4)
    for x in (-1.07,1.07):
        column("Guild signpost",x,-.85,.06,1.34,.078)
    stick("Crossbar of the craft association",(-1.19,-.85,1.35),(1.19,-.85,1.35),.10)
    for x in (-.75,.75): emblem(work,x,-.896,1.28,.31,.46,post_base=.17)
    for i in range(3): crock(-1.12+i*.20,.16,.06,.083,.19)
