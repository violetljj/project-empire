"""Five Western Shield landmarks, modelled in metres about their ground footprint.

blender --background --python gen_royal.py -- <models/buildings>
"""

import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from building_craft import Joinery, barrel, doorway, fence, pennant, plot, ridge_cloth, shield, window
from architectural_paint import apply_architectural_paint
from common_utils import add_socket, export_glb, reset_scene
from generator_cli import generator_args, selected_assets
from hero_royal import PROFILE, carved_gatepost, keep_crown, lamp, stone_well, thatched_hall, tower
from royal_masonry import (TAU, battlement, clipped, crest_banner, lancet, masonry_face,
                           opening, place, remove_buried_faces, roof_panels, royal_palette, spun, turret)


def steps(g, x, front, width, count=4, tread=.115, riser=.066):
    for i in range(count):
        clipped(g,x,front+tread*i,.082+i*riser,width-i*.018,tread+.05,riser+.008,
                "creamstone" if i%2 else "ashlar",.023)


def square_flag(g,x,y,z,height,span):
    """A broad fly with a forked lower corner, a woven hoist and a gilt finial."""
    g.stick((x,y,z),(x,y,z+height+.075),.043,"wood",n=7)
    spun(g,x,y,[(z+height+.038,.021),(z+height+.080,.046),(z+height+.157,.006)],7,
         ["brass","brass"])
    top=z+height
    folds=[(0,0,.73),(.24,-.063,.73),(.53,-.025,.77),(.80,.053,.72),(1,.014,.79)]
    upper=[(x+u*span,y+v,top-.08*u) for u,v,_ in folds]
    lower=[(x+u*span,y+v,top-drop*span-.035*u) for u,v,drop in folds]
    for i in range(len(folds)-1):
        panel=[upper[i],upper[i+1],lower[i+1],lower[i]]
        g.rings([panel,[(a,b+.006,c) for a,b,c in panel]],"team")
        a,b,c=upper[i]; d,e,f=upper[i+1]
        hem=[(a,b-.003,c-.02),(d,e-.003,f-.02),(d,e-.003,f-.042),(a,b-.003,c-.042)]
        g.solid(hem,[(0,3,2,1)],"brass")
    # Gold wheat-spray device from the Shield Kingdom's royal standard.
    def fly(u,v):
        left=next(i for i in range(4) if folds[i][0]<=u<=folds[i+1][0])
        a,ya,_=folds[left]; b,yb,_=folds[left+1]
        return (x+span*u,y+ya+(yb-ya)*(u-a)/(b-a)-.006,top-.08*u-span*v)
    for fillet in [
        [(.39,.57),(.43,.56),(.52,.24),(.48,.22)],
        [(.47,.40),(.39,.37),(.36,.25),(.45,.30)],
        [(.49,.34),(.53,.23),(.65,.18),(.60,.31)],
    ]:
        front=[fly(a,b) for a,b in fillet]
        g.solid(front,[(0,1,2,3)],"brass")


def border_herbs(g,x,y):
    """Low rubble and garden herbs merge the masonry into the small patch of earth."""
    for i,(dx,dy,r) in enumerate(((-.17,.014,.13),(0,0,.17),(.15,.045,.11))):
        g.pillar(x+dx,y+dy,.085,r,r*.73,.075+i*.009,"lichen" if i!=1 else "leaf",7)
        for k in range(3):
            a=i+2*k
            cx=x+dx+r*.52*math.cos(a); cy=y+dy+r*.48*math.sin(a)
            flower=[(cx+.031*math.cos(i*TAU/5),cy+.031*math.sin(i*TAU/5),.173)
                    for i in range(5)]+[(cx,cy,.157)]
            g.solid(flower,[(5,j,(j+1)%5) for j in range(5)],"wheat" if k%2 else "ember")


def court(g, paved=False):
    plot(g,4)
    # Unequal polygonal pavers along the main path and square, rather than a bare plinth.
    for iy in range(4):
        y=-1.59+iy*.34
        for ix in range(5):
            x=(ix-2)*.49+(iy%2)*.11
            if (ix+iy)%4==1 and not paved: continue
            a=.18+((iy+ix)%3)*.018; b=.118
            outline=[(x-a,y-b*.8),(x-a*.5,y-b),(x+a*.82,y-b),(x+a,y-b*.3),
                     (x+a*.91,y+b),(x-a*.82,y+b*.88)]
            g.horizontal(outline,.083,.011,"ashlar" if (ix+iy)%3 else "mossstone")
    if paved:
        clipped(g,0,.45,.084,3.33,2.18,.17,"mortar")
        clipped(g,0,.45,.25,3.26,2.14,.09,"creamstone")


def bell(g,x,y,z,r):
    spun(g,x,y,[(z,r),(z+.034,r*1.07),(z+r*.25,r*.85),(z+r*.71,r*.56),
                (z+r*1.05,r*.51),(z+r*1.23,r*.25)],10,["bronze","brass","bronze","brass","bronze"])
    g.stick((x,y,z-.065),(x,y,z+.03),r*.24,"iron",n=6)


def wooden_belfry(g,x,y,z,span,height,roof_color):
    half=span*.34
    for i in (-1,1):
        for j in (-1,1):
            g.box(x+i*half,y+j*half,z,.10,.10,height,"wood")
            g.stick((x+i*half,y+j*half,z+height*.67),(x+i*half*.22,y+j*half,z+height),
                    .063,"oak")
    for side in (-1,1):
        g.box(x,y+side*half,z+height-.06,span*.84,.098,.11,"oak")
    g.stick((x-half-.02,y,z+height*.83),(x+half+.02,y,z+height*.83),.08,"wood")
    bell(g,x,y,z+height*.40,span*.235)
    roof_panels(g,x,y,z+height,span*1.07,span,.34,roof_color)


def well(g,x,y):
    z=.085
    g.pillar(x,y,z,.235,.25,.23,"ashlar",9)
    g.pillar(x,y,z+.23,.262,.262,.060,"creamstone",9)
    g.pillar(x,y,z+.289,.185,.177,.005,"dusk",9)
    for sign in (-1,1):
        g.box(x+sign*.214,y,z+.25,.048,.07,.390,"wood")
    g.stick((x-.267,y,z+.605),(x+.28,y,z+.605),.055,"oak",n=7)
    g.stick((x,y,z+.329),(x,y,z+.60),.016,"rush",n=5)


def trestle(g,x,y,z):
    for px in (-.39,.39):
        for sign in (-1,1):
            g.stick((x+px,y+sign*.15,z),(x+px,y-sign*.095,z+.30),.063,"wood")
    for i in (-1,0,1):
        g.box(x,y+i*.087,z+.276,1.07,.082,.044,"oak" if i else "sap")


def dark_hall(g):
    court(g)
    # Open shire moot: old longhouse to the rear, public bench and bell facing the square.
    thatched_hall(g,-.43,.38)
    front=.38-1.93/2
    doorway(g,-.43,front,.105,.47,.84)
    for dx in (-.62,.62):
        window(g,-.43+dx,front-.012,.61,.27,.34)
    # Carved gable portal and two quartered heater-roundels frame the public entrance.
    for side in (-1,1):
        px=-.43+side*.50
        g.box(px,front-.26,.09,.13,.14,.99,"wood")
        g.stick((px,front-.26,.84),(px-side*.30,front-.26,1.19),.08,"oak")
        for j in range(8):
            a=TAU*j/8; b=TAU*(j+1)/8
            r=.155; zz=.78
            g.front([(px,zz),(px+math.cos(a)*r,zz+math.sin(a)*r),
                     (px+math.cos(b)*r,zz+math.sin(b)*r)],front-.35,.022,
                    "team" if j%2 else "linen")
        g.stick((px,front-.367,zz),(px,front-.34,zz),.068,"brass",n=7)
    g.box(-.43,front-.26,1.09,1.16,.17,.10,"oak")
    g.front([(-1.03,1.17),(-.43,1.62),(.17,1.17)],front-.34,.10,"rush")
    for side in (-1,1):
        g.stick((-.43+side*.63,front-.36,1.14),(-.43,front-.36,1.64),.078,"wood")
    ridge_cloth(g,-.43,.33,1.32,2.07,.82,.27)
    for shoulder in (-1,1):
        g.stick((-.43+shoulder*.17,front-.164,2.02),
                (-.43-shoulder*.24,front-.19,2.27),.075,"oak",.044,n=5)
    shield(g,-.43,front-.095,1.17,.31,.38)
    for py in (-.36,.40,1.10):
        g.stick((.475,py,.29),(.65,py,1.15),.083,"wood")
    # The bell is separate from the hall, leaving a clear short arcade and footpath between them.
    clipped(g,1.06,.28,.085,.89,.88,.20,"mortar")
    g.box(1.06,.28,.27,.66,.65,.66,"oak")
    for sx in (-1,1):
        for sy in (-1,1):
            g.box(1.06+sx*.31,.28+sy*.30,.27,.085,.091,.66,"wood")
    g.stick((.76,-.037,.32),(1.35,-.037,.89),.076,"wood")
    wooden_belfry(g,1.06,.28,.92,.93,.85,"thatch")
    square_flag(g,1.06,.28,2.10,.49,.59)
    fence(g,(-1.65,-1.30),(-1.65,.26),5,.42)
    for xx in (-1.64,.41):
        carved_gatepost(g,xx,-1.43)
    fence(g,(-1.62,-1.43),(-1.02,-1.43),3,.32)
    fence(g,(.41,-1.43),(.91,-1.43),3,.32)
    trestle(g,-1.05,-1.035,.095)
    barrel(g,-1.34,-.84,.09,.15,.35)
    stone_well(g,1.20,-.96)
    steps(g,-.43,-1.37,.62,3,.158,.031)
    for dx in (-.52,.52):
        lamp(g,-.43+dx,front-.37,1.02)
    for i in range(3):
        g.box(-1.33+i*.28,-1.04,.421,.16,.15,.038,
              "linen" if i%2==0 else "oxblood")
    # Exposed individual straws on top of the overlapping thatch sheaves.
    for s in (-1,1):
        for i in range(21):
            yy=-.59+i*.097
            fraction=.21+(i%5)*.13
            x0=-.43+s*fraction*.97
            x1=-.43+s*(fraction+.14)*.97
            z0=1.24+.82*(1-fraction)+.051
            z1=z0-.82*.14
            g.front([(x0,z0),(x1,z1),(x1+s*.018,z1-.004)],yy,.009,
                    "rush" if i%3 else "wheat")
    border_herbs(g,-1.13,-1.57)
    return (1.06,.28,1.59),(-.43,.38,1.76)


def stone_hall(g,x,y,z,w,d,h,roof_kind,rise,plaster_band=False):
    # Hipped longhouse. Ashlar coursing remains visible around windows, oriel and buttresses.
    clipped(g,x,y,z,w+.10,d+.10,.12,"ashlar")
    clipped(g,x,y,z+.105,w,d,h-.105,"mortar" if not plaster_band else "plaster")
    front=y-d/2
    if plaster_band:
        for col in range(5):
            xx=x+(col-2)*(w-.11)/4
            g.box(xx,front,z+.12,.073,.083,h-.12,"wood")
            if col<4:
                g.stick((xx+.04,front-.027,z+.14),(xx+w/4-.05,front-.027,z+h-.12),.065,"wood")
        for yy in (y-d*.41,y,y+d*.41):
            g.box(x+w/2,yy,z+.12,.071,.077,h-.12,"wood")
    else:
        for a,l in [(0,w),(math.pi/2,d)]:
            facade=Joinery()
            masonry_face(facade,l,h*.83,4)
            place(g,facade,x+(w/2 if a else 0),y-(0 if a else d/2),z+.10,a)
    clipped(g,x,y,z+h-.085,w+.12,d+.12,.11,"oak" if plaster_band else "creamstone")
    for xx in (x-w*.42,x-w*.16,x+w*.16,x+w*.42):
        g.stick((xx,front+.019,z+h-.20),(xx,front-.11,z+h-.034),.061,
                "wood" if plaster_band else "ashlar")
    roof_panels(g,x,y,z+h+.023,w+.23,d+.22,rise,roof_kind)


def gate_arch(g,x,y,z,width,spring,depth,portcullis=False):
    r=width*.31; band=width*.13; rise=r*1.04
    opening(g,x,y,z,r,spring,rise,band,depth)
    cap=z+spring+rise+band
    for sign in (-1,1):
        g.box(x+sign*(width*.50-band*.35),y+depth/2,z,band*.8,depth,cap-z,"ashlar")
    clipped(g,x,y+depth/2,cap-.010,width+.07,depth+.09,.126,"creamstone")
    if portcullis:
        # Open air behind a partly raised grille. The irregular teeth stand clear of the sill.
        for i in range(-3,4):
            xx=x+i*r*.253
            low=z+spring*.37+.06*abs(i)
            high=z+spring+math.sqrt(max(r*r-(xx-x)**2,0))
            g.stick((xx,y+.079,low),(xx,y+.079,high),.034,"iron")
            g.stick((xx,y+.079,low-.07),(xx,y+.079,low+.012),.008,"iron",.038)
        for dz in (.64,.88):
            g.box(x,y+.068,z+spring*dz,r*1.85,.041,.038,"iron")
    return cap+.115


def feudal_hall(g):
    court(g)
    stone_hall(g,-.15,.70,.086,2.39,1.36,1.24,"tile",.75,True)
    for xx in (-.74,.43):
        lancet(g,xx,.005,.46,.24,.62)
    clipped(g,-.90,.67,1.56,.63,.63,.51,"ashlar")
    wooden_belfry(g,-.90,.67,2.06,.80,.62,"tile")
    pennant(g,-.90,.67,3.01,.34,.40)
    # Two wings and a full stone portal enclose the forecourt. The roof shelters a real open span.
    top=gate_arch(g,.28,-1.01,.086,1.15,.53,.54)
    roof_panels(g,.28,-.73,top+.01,1.48,.93,.43,"tile")
    crest_banner(g,.82,-1.02,top-.08,.23,.50)
    for xx in (-1.40,1.41):
        clipped(g,xx,-.26,.086,.34,1.82,.49,"mortar")
        g.box(xx,-.26,.555,.37,1.84,.068,"ashlar")
        for yy in (-1.08,-.66,-.21,.26,.53):
            g.box(xx,yy,.613,.34,.23,.113,"creamstone")
    g.box(-.80,-1.11,.09,1.08,.22,.42,"ashlar")
    shield(g,-.87,-1.244,.195,.24,.28)
    steps(g,.28,-1.57,.78,3,.14,.055)
    barrel(g,1.08,.02,.086,.15,.35)
    well(g,-.87,-.66)
    crest_banner(g,.28,-1.09,top+.12,.30,.32)
    border_herbs(g,-1.18,-1.45)
    return (-.90,.67,2.48),(-.15,.70,1.74)


def arcade(g,x,y,z,count,bay):
    """A vaulted public loggia: actual voids read as one dark horizontal band."""
    for i in range(count):
        xx=x+(i-(count-1)/2)*bay
        opening(g,xx,y,z,bay*.34,.42,.32,bay*.105,.38,gothic=True)
    clipped(g,x,y+.17,z+.79,count*bay+.05,.51,.095,"creamstone")


def castle_hall(g):
    court(g,True)
    stone_hall(g,0,.67,.32,2.55,1.27,1.68,"slate",.65)
    for xx in (-.68,0,.68):
        lancet(g,xx,.002,1.13,.30,.63)
    arcade(g,0,-.57,.335,3,.72)
    for sign in (-1,1):
        turret(g,sign*1.30,-.30,.087,.37,1.87,"crenel")
        crest_banner(g,sign*1.30,-.677,1.60,.25,.56)
    doorway(g,0,.026,.34,.46,.63)
    steps(g,0,-1.20,1.74,4,.15)
    pennant(g,.91,.66,2.51,.75,.69)
    clipped(g,1.39,.80,.342,.24,.29,1.73,"ashlar")
    shield(g,0,-.626,1.03,.27,.31)
    for sign in (-1,1):
        border_herbs(g,sign*1.29,-.89)
    return (1.3,-.3,1.86),(0,.67,1.92)


def cupola(g,x,y,z,r):
    spun(g,x,y,[(z,r*.89),(z+.045,r),(z+.095,r*.94),(z+.16,r*.88),
                (z+.25,r*.64),(z+.31,r*.29),(z+.32,r*.20),(z+.43,r*.055)],
         10,["bronze","brass","brass","brass","brass","bronze","brass"])


def imperial_hall(g):
    court(g,True)
    stone_hall(g,0,.58,.32,2.73,1.31,1.63,"slate",.79)
    arcade(g,0,-.56,.335,3,.74)
    for xx in (-.74,0,.74):
        lancet(g,xx,-.095,1.24,.34,.59)
    for sign in (-1,1):
        # Flanking chapels with gilded ribbed cupolas, vaulted behind the royal loggia.
        turret(g,sign*1.34,.20,.32,.31,1.34,"drum")
        cupola(g,sign*1.34,.20,1.84,.35)
        crest_banner(g,sign*1.25,-.47,1.24,.33,.74)
    # Royal belfry and needle: an open tracery stage under a concave copper/slate spire.
    g.pillar(0,.56,2.15,.45,.43,.47,"ashlar",8,math.pi/8)
    spun(g,0,.56,[(2.59,.45),(2.65,.48),(2.72,.45)],8,["creamstone","brass"],math.pi/8)
    for i in range(8):
        a=TAU*i/8+math.pi/8
        xx=.36*math.cos(a); yy=.56+.36*math.sin(a)
        g.pillar(xx,yy,2.68,.068,.046,.55,"creamstone",6)
    bell(g,0,.56,2.74,.18)
    spun(g,0,.56,[(3.18,.45),(3.24,.49),(3.32,.45),(3.57,.26),
                  (3.91,.11),(4.14,.046),(4.23,.020)],8,
         ["creamstone","brass","lead","slateblue","lead","brass"],math.pi/8)
    for i in range(4):
        a=math.pi/4+i*math.pi/2
        x=.37*math.cos(a); y=.56+.37*math.sin(a)
        spun(g,x,y,[(3.17,.087),(3.22,.10),(3.39,.045),(3.56,.008)],
             6,["creamstone","lead","brass"])
    square_flag(g,0,.56,4.14,.40,.74)
    # A projecting pointed entrance pavilion gives the royal hall a full-height civic facade.
    # The jambs and the broken gable leave the entrance and its stained tympanum recessed.
    opening(g,0,-.75,.336,.27,.62,.48,.10,.19,True)
    for side in (-1,1):
        xx=side*.37
        g.box(xx,-.57,1.16,.13,.40,.82,"creamstone")
        g.stick((xx,-.78,1.95),(0,-.78,2.50),.077,"creamstone")
        spun(g,xx,-.72,[(1.85,.082),(1.94,.087),(2.12,.037),(2.23,.009)],6,
             ["creamstone","lead","brass"])
    g.front([(-.35,1.89),(.35,1.89),(0,2.45)],-.736,.20,"ashlar")
    lancet(g,0,-.761,1.73,.35,.49,"creamstone")
    crest_banner(g,0,-.802,1.72,.32,.38)
    for sign in (-1,1):
        # Front pair of ceremonial standards flank the carved fan stair.
        xx=sign*1.12
        clipped(g,xx,-1.09,.085,.20,.20,.12,"ashlar")
        g.pillar(xx,-1.09,.20,.038,.026,1.05,"bronze",7)
        crest_banner(g,xx,-1.09,1.21,.34,.65)
    steps(g,0,-1.37,1.78,4,.17)
    for sign in (-1,1):
        border_herbs(g,sign*1.33,-.91)
    return (0,.56,3.05),(0,.56,2.30)


def curtain(g,length,height):
    clipped(g,0,0,.084,length,.24,height,"mortar")
    face=Joinery()
    masonry_face(face,length-.02,height-.05,3)
    place(g,face,0,-.118,.10)
    g.box(0,0,.084+height-.045,length+.03,.31,.081,"creamstone")
    battlement(g,0,0,.084+height+.033,length,.18,max(3,round(length/.34)))


def fortress(g):
    court(g)
    # The enceinte is genuinely hollow. Walkways, open towers and the central donjon
    # form three successively taller silhouettes behind the suspended outer grille.
    for x in (-1.41,1.41):
        wall=Joinery();curtain(wall,2.66,.78)
        place(g,wall,x,0,0,math.pi/2 if x>0 else -math.pi/2)
    back=Joinery();curtain(back,2.75,.79);place(g,back,0,1.32,0,math.pi)
    for sign in (-1,1):
        short=Joinery();curtain(short,.80,.67);place(g,short,sign*.96,-1.32)
    top=gate_arch(g,0,-1.48,.093,1.36,.74,.47,True)
    battlement(g,0,-1.22,top,1.39,.30,4)
    shield(g,0,-1.526,top-.19,.31,.34)
    for xx in (-1.38,1.38):
        for yy in (-1.28,1.27):
            tower(g,xx,yy,1.53 if yy<0 else 1.79)
    # Keep offset to the uphill corner; a slated stair-turret breaks the rectangle.
    x,y=-.23,.27
    clipped(g,x,y,.093,1.59,1.25,2.23,"mortar",.11)
    for a,l in ((0,1.49),(math.pi/2,1.15)):
        facade=Joinery();masonry_face(facade,l,2.04,6)
        place(g,facade,x+(.793 if a else 0),y-(0 if a else .619),.14,a)
    for sign in (-1,1):
        xx=x+sign*.65
        g.front([(xx-.09,.11),(xx+.09,.11),(xx+.068,1.10),(xx-.055,1.28)],
                y-.72,.17,"ashlar")
    for xx in (x-.40,x,x+.40):
        lancet(g,xx,y-.66,1.47,.22,.50,"creamstone",True)
    clipped(g,x,y,2.24,1.72,1.39,.18,"ashlar",.12)
    # An open, crenellated fighting platform crowns the keep above the slated stair turret.
    clipped(g,x,y,2.41,1.56,1.23,.13,"slate",.08)
    for sy in (-1,1):
        battlement(g,x,y+sy*.61,2.53,1.60,.15,5)
    for sx in (-1,1):
        battlement(g,x+sx*.72,y,2.53,1.07,.15,3,"y")
    turret(g,x-.61,y+.41,.085,.29,2.55,"spire")
    keep_crown(g,x,y)
    square_flag(g,x,y,3.23,.79,.84)
    crest_banner(g,x+.17,y-.70,1.38,.41,.63)
    # Drawbridge front planks, long side runners, chains anchored in both gate piers.
    for j in range(5):
        g.box(0,-1.52-j*.078,.09,.72,.072,.046,"oak" if j%3 else "sap")
    for sign in (-1,1):
        xx=sign*.33
        g.box(xx,-1.66,.130,.034,.46,.018,"iron")
        g.stick((xx,-1.83,.147),(sign*.47,-1.48,.73),.021,"iron",n=5)
        lamp(g,sign*.575,-1.537,.89)
    return (.0,-1.26,top+.11),(x,y,2.6)


SCHEMES={"dark":dark_hall,"feudal":feudal_hall,"castle":castle_hall,"imperial":imperial_hall}


def build_one(asset_id, recipe, out_path):
    reset_scene()
    g=Joinery()
    muzzle,fire=recipe(g)
    remove_buried_faces(g)
    paints=royal_palette()
    if recipe in (dark_hall,fortress):
        from pbr_craft import finish_pbr
        paints['cord']=paints['linen']
        obj=g.object(asset_id,paints,ao=True)
        finish_pbr(obj,[PROFILE[tag] for tag in g.materials])
    else:
        obj=g.object(asset_id,paints,ao=True)
        apply_architectural_paint(obj,g.materials)
    add_socket("SOCKET_MUZZLE",muzzle)
    add_socket("SOCKET_RALLY",(0,-1.86,.10))
    add_socket("SOCKET_FIRE_01",fire)
    export_glb(str(out_path),export_vertex_color="ACTIVE",export_tangents=recipe in (dark_hall,fortress))


def build_town_center(out_path):
    build_one("town_center_west_europe_dark",dark_hall,out_path)


def main(out_dir, only=None):
    out_dir.mkdir(parents=True,exist_ok=True)
    recipes = [("town_center_west_europe_" + age, recipe) for age, recipe in SCHEMES.items()]
    recipes.append(("castle_west_europe_castle", fortress))
    for key, recipe in selected_assets(recipes, only):
        build_one(key,recipe,out_dir/(key+".glb"))


if __name__=="__main__":
    main(*generator_args())
