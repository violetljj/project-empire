"""Barracks, animal yards and industrial shops of the Crescent."""
from math import cos, sin, tau

from mesh import beam, mesh, plain
from task263_eco import prism
from task271_desert_kit import (
    CEDAR, CLAY, COPPER, LINEN, ROPE, STONE, WOOD, cap, door, drum, hall, lattice,
    load, pennant, plank, rod, shade, sign, steps, tower, wall, wheel_x, yard,
)


def tent(x,y,w,d,h):
    vertices=[]
    for ty in (-1,1):
        vertices.extend([(x-w*.5,y+ty*d*.5,.08),(x-w*.37,y+ty*d*.5,h*.61),
                         (x,y+ty*d*.5,h),(x+w*.37,y+ty*d*.5,h*.61),(x+w*.5,y+ty*d*.5,.08)])
    faces=[(i,i+1,i+6,i+5) for i in range(4)]
    faces.append((5,6,7,8,9))
    mesh("Ridge tent with open front and bent canvas sides",vertices,faces,"cloth_felt")
    for side in (-1,1):
        rod("Ridge pole",(x,y+side*d*.5,.068),(x,y+side*d*.5,h+.048),.028,WOOD)
    rod("Tent ridge",(x,y-d*.55,h),(x,y+d*.55,h),.032,WOOD)
    for side in (-1,1):
        rod("Hem tension line",(x+side*w*.37,y-d*.5,h*.61),(x+side*w*.61,y-d*.60,.078),.009,ROPE,5)


def shield(x,y,z,r):
    rim=plain("Russet hide shield",(.221,.112,.048),.87)
    for dr,off,mat in ((1,0,COPPER),(.84,-.016,rim),(.24,-.036,"metal_iron")):
        rod("Stacked round hide shields",(x,y+off,z),(x,y+off-.04,z),r*dr,mat,14)


def barracks(fp,work):
    yard(fp)
    hall(-.13,.61,2.23,1.22,1.27)
    shade(-.76,-.31,1.04,.68,.89,1.10)
    for x in (-.82,-.38,.49):
        lattice(x,.001,.85,.24,.27)
    for i in range(3):
        shield(.16+i*.35,-.42,.39,.175)
        rod("Training pole behind shield",(.16+i*.35,-.36,.067),(.16+i*.35,-.36,1.14),.025,WOOD,7)
    steps(.74,-.87,.52,.43,.23,3)
    pennant(work,.91,.17,1.74,.43,.069)


def archery_range(fp,work):
    yard(fp,"terrain_desert_gravel")
    for x in (-.87,.00,.87):
        for s in (-1,1):
            beam("Target stand",(x+s*.19,.33,.071),(x+s*.10,.57,1.08),.059,.071,WOOD,bevel=0)
        rod("Bound straw target",(x,.56,.89),(x,.37,.89),.335,"thatch_straw",18)
        for j,(r,mat) in enumerate(((.238,LINEN),(.163,CLAY),(.088,LINEN),(.038,CLAY))):
            rod("Concentric practice marking",(x,.365-j*.009,.89),(x,.360-j*.009,.89),r,mat,18)
    wall("Low earthen retaining butt",0,.91,2.68,.38,.068,.67)
    for x in (-.96,0,.96):
        plank("Practice line board",(x,-.84,.08),(.71,.084,.025),CEDAR)
    shade(-.82,-.83,.84,.67,.99,1.14,3)
    load(1.01,.07,.068,"jar",.127)


def stable(fp,work):
    yard(fp,"terrain_dry_litter")
    wall("Stable's high back wall",-.13,.90,2.31,.22,.065,1.38)
    for x in (-1.18,-.42,.34,1.02):
        wall("Adobe stall divider",x,.47,.12,.87,.068,.88)
        rod("Stable colonnade",(x,-.024,.07),(x,-.024,1.21),.048,CEDAR)
    prism("Sloped reed stable roof",[(-.63,1.16),(.63,1.45),(.63,1.53),(-.63,1.24)],
          (-.08,.46),(0,1),2.37,"thatch_reed")
    for x in (-.80,-.04,.69):
        plank("Long feed trough",(x,-.061,.304),(.61,.19,.205),WOOD)
        plank("Chopped hay in stall manger",(x,-.07,.418),(.52,.14,.050),"thatch_straw")
    for x in (-1.16,.07,1.13):
        rod("Paddock hitching post",(x,-.87,.067),(x,-.87,.76),.049,WOOD)
    rod("Paddock rail",(-1.16,-.87,.65),(1.13,-.87,.65),.040,CEDAR)
    pennant(work,.88,-.65,1.45,.40,.068)


def war_camp(fp,work):
    yard(fp,"terrain_desert_gravel")
    tent(-.18,.27,1.21,.92,1.09)
    pennant(work,.50,.18,1.67,.46,.067)
    for i in range(8):
        a=i*tau/8
        drum("Stone of the cooking hearth",-.30+.21*cos(a),-.51+.14*sin(a),.063,.07,.088,STONE)
    for s in (-1,1):
        rod("Campfire cooking tripod",(-.30+s*.19,-.52,.07),(-.30,-.51,.63),.024,WOOD)
    drum("Hung bronze camp pot",-.30,-.51,.117,.31,.145,COPPER)
    for x in (.47,.70):
        shield(x,-.50,.31,.13)
    load(.62,.55,.07)


def blacksmith(fp,work):
    yard(fp)
    hall(-.52,.47,1.32,1.19,1.17)
    # The tall square chimney opens above a brick hood and a real arched lip.
    wall("Battered forge hood",.66,.46,.89,.80,.07,1.23,CLAY,.12)
    wall("Tapered brick flue",.65,.48,.39,.36,1.17,2.13,CLAY,.034)
    cap(.65,.48,.41,.38,2.15,STONE)
    plank("Soot-dark chimney throat",(.65,.48,2.190),(.25,.22,.012),WOOD)
    door(.65,.068,.22,.42,.58,mat="metal_iron")
    fire=plain("Coals banked below forge hood",(.55,.096,.016),.77)
    plank("Banked coals",(.65,-.032,.26),(.30,.22,.046),fire)
    drum("Anvil stump",-.08,-.67,.19,.07,.39,"wood_bark")
    prism("Smith's horned anvil",[(-.27,.57),(-.11,.47),(.06,.46),(.12,.39),(.24,.39),(.18,.53),(.25,.61),(-.27,.61)],
          (-.08,-.67),(1,0),.18,"metal_iron")
    shade(-.69,-.50,.83,.60,.93,1.14,3)
    drum("Quench barrel",.83,-.50,.205,.07,.36,WOOD)


def siege_workshop(fp,work):
    yard(fp,"terrain_gravel")
    hall(-.67,.63,1.03,.87,1.15)
    for x in (-.83,.79):
        for y in (-.45,.36):
            rod("Carpenters' lifting frame",(x,y,.068),(x*.90,y,1.86),.073,WOOD,8)
        rod("Gantry side rail",(x*.90,-.51,1.84),(x*.9,.43,1.84),.072,CEDAR)
    rod("Gantry cross rail",(-.91,-.19,1.83),(.93,-.19,1.83),.087,WOOD)
    for x in (-.47,.44):
        for y in (-.70,-.035):
            wheel_x(x,y,.34,.268)
        beam("Mobile chassis rail",(x,-.88,.40),(x,.18,.40),.058,.107,CEDAR,bevel=0)
    rod("Hoist line to unfinished cart",(0,-.19,.55),(0,-.19,1.83),.015,ROPE)
    shade(.77,.79,.66,.51,.84,1.02,3)
    for i in range(4):
        plank("Long stored chassis timber",(.05,-1.09,.12+i*.064),(1.56,.125,.053),CEDAR)


def arsenal(fp,work):
    yard(fp,"terrain_desert_gravel")
    hall(-.23,.43,1.94,1.19,1.73)
    tower(.87,.49,.64,.82,2.09)
    for x in (-.83,.40):
        lattice(x,-.173,1.24,.24,.32)
    wall("Raised ordnance demonstration plinth",-.07,-.68,1.67,.65,.067,.21,STONE)
    for x in (-.47,.35):
        wheel_x(x,-.61,.456,.232)
    rod("Ceremonial bronze ordnance casting",(-.06,-.99,.57),(-.06,-.24,.72),.151,COPPER,12)
    for x in (.69,.86,1.03):
        shield(x,-.54,.35,.104)
    pennant(work,-.82,-.27,2.06,.45,.07)
    sign(work,-.24,-.20,1.50,.29)
