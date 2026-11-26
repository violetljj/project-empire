"""The royal college of astronomy and the cathedral of the golden crossing."""

import argparse
from math import cos, pi, sin, tau
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from architectural_paint import apply_architectural_paint
from building_craft import palette, plot
from common_utils import add_socket, export_glb, reset_scene
from gen_guilds import GuildGeometry, panel, plinth
from landmark6_carving import (
    arch_rib, cloth, finial, hoop, roof, set_local, skins, stairs, turn, window,
)
from landmark6_illumination import apply_illuminations, illuminate_palette, mural, veneer


def gilded_instrument(g,x,y,z,r):
    center=(x,y,z)
    hoop(g,center,(1,0,0),(0,1,0),r*1.09,.027,"brass",18)
    hoop(g,center,(.84,.54,0),(0,0,1),r,.025,"brass",18)
    hoop(g,center,(-.34,.94,0),(.40,.145,.905),r*.92,.025,"brass",18)
    hoop(g,center,(1,0,0),(0,.72,.694),r*.83,.020,"brass",16)
    turn(g,x,y,[(z-r*.27,r*.056),(z-r*.17,r*.228),(z,r*.28),
                (z+r*.17,r*.23),(z+r*.26,r*.055)],"ocean",10)
    g.stick((x-r*.27,y-r*.13,z-r*.97),(x+r*.27,y+r*.13,z+r*.97),.032,"brass",n=6)
    turn(g,x+r*.27,y+r*.13,[(z+r*.96,.025),(z+r*1.05,.043),(z+r*1.14,.011)],"brass")
    for dx in (-1,1):
        g.stick((x+dx*.16,y,z-r*.85),(x+dx*r*.92,y,z-.04),.033,"brass")


def band(g,x,y,z,r,h,n=12):
    for i in range(n):
        a,b=tau*(i+.5)/n,tau*(i+1.5)/n
        p=(x+r*cos(a),y+r*sin(a))
        q=(x+r*cos(b),y+r*sin(b))
        quad=[(*p,z),(*q,z),(*q,z+h),(*p,z+h)]
        mural(g,quad,(cos((a+b)/2),sin((a+b)/2),0),"zodiac")


def framed_bookcase(g,x,y,z,w,h,facing=0):
    start=len(g.verts)
    g.box(0,0,z,w,.10,h,"wood")
    mural(g,[(-w*.46,-.053,z+.025),(w*.46,-.053,z+.025),
             (w*.46,-.053,z+h-.028),(-w*.46,-.053,z+h-.028)],(0,-1,0),"codices")
    for level in (0,.97):
        g.box(0,-.060,z+h*level,w+.03,.054,.020,"oak")
    panel(g,[(-w*.5,-.061,z+h*.45),(w*.5,-.061,z+h*.45),
             (w*.5,-.061,z+h*.49),(-w*.5,-.061,z+h*.49)],(0,-1,0),"oak")
    set_local(g,start,x,y,facing)


def dormer(g,x,y,z,angle):
    start=len(g.verts)
    g.front([(-.105,z),(.105,z),(.105,z+.15),(0,z+.31),(-.105,z+.15)],0,.19,"ashlar")
    for sign in (-1,1):
        panel(g,[(sign*.119,-.015,z+.145),(sign*.119,.20,z+.145),
                 (0,.20,z+.315),(0,-.015,z+.315)],(sign,0,1),"roof_blue")
        g.stick((sign*.112,-.015,z+.15),(0,-.015,z+.322),.022,"limestone")
    window(g,0,0,z+.023,.113,.156,"glazed",trim=False)
    set_local(g,start,x,y,angle)


def courtyard(g):
    # Four parterres flank a cross of paving; the open middle keeps the
    # low cloister and its cabinets readable from over the front gables.
    for x in (-.29,.29):
        for y in (-.74,-.25):
            g.box(x,y,.085,.43,.32,.065,"ashlar")
            g.box(x,y,.148,.39,.29,.033,"soil")
            for dy in (-.071,.067):
                plinth(g,x,y+dy,.176,.325,.099,.070,"grass_dark",.018)
    turn(g,0,-.49,[(.085,.130),(.15,.130),(.18,.082),(.29,.056),(.31,.091)],
         "limestone",8)
    turn(g,0,-.49,[(.31,.118),(.33,.118)],"brass",12)
    g.front([(-.068,.333),(.055,.333),(-.026,.425)],-.507,.022,"brass")
    # Two facing parchment leaves lie open on an oak reading slope at the entry.
    x,y=.28,-1.09
    turn(g,x,y,[(.11,.094),(.145,.097),(.17,.053),(.26,.047)],"oak",6)
    g.box(x,y,.255,.22,.138,.033,"wood")
    for sign in (-1,1):
        xx=x+sign*.107
        points=[(x,y-.052,.283),(xx,y-.056,.296),(xx,y+.068,.327),(x,y+.069,.314)]
        panel(g,points,(0,-.3,1),"linen")
        for j in range(3):
            by=y-.025+.018*j
            panel(g,[(x+sign*.014,by,.292+.0045*j),(x+sign*.086,by,.301+.0045*j),
                     (x+sign*.084,by+.004,.303+.0045*j),(x+sign*.014,by+.004,.294+.0045*j)],
                  (0,-.3,1),"wood")


def university(g):
    plot(g,3)
    g.bevel_box(0,0,.074,2.73,2.73,.039,"paving",.035)
    # Gabled lecture hall and opposing wing of open stacks.
    for x,w,eave,rise in [(-.90,.83,1.12,.49),(.98,.65,.88,.35)]:
        d=2.18 if x<0 else 1.94
        y=-.01 if x<0 else -.07
        front=y-d*.5
        g.box(x,y,.11,w,d,eave-.11,"ashlar")
        g.box(x,y,.13,w+.033,d+.029,.071,"lightstone")
        g.box(x,y,eave-.072,w+.045,d+.04,.058,"limestone")
        roof(g,x,y,eave,w+.067,d+.08,rise)
        for side in (-1,1):
            px=x+side*(w*.5-.025)
            g.box(px,front-.021,.12,.075,.095,eave-.095,"limestone")
            finial(g,px,front-.02,eave-.045,.245,.045)
        if x<0:
            window(g,x,front,.58,.49,.69,"glazed")
            window(g,x,front,.15,.27,.39,"portal")
            for dx in (-.302,.302):
                cloth(g,x+dx,front-.039,.35,.136,.23)
            stairs(g,x,front-.18,.10,.43,2)
        else:
            for dx in (-.144,.144):
                framed_bookcase(g,x+dx,front-.028,.20,.257,.43)
                arch_rib(g,x+dx,front-.072,.16,.248,.55,thick=.026,depth=.024)
                window(g,x+dx,front,.71,.10,.18,"glazed",trim=False)
        for yy in (-.66,-.13,.39,.82):
            if x>0 and yy>.45:
                continue
            window(g,x+w*.5,yy,.36,.25,.47,"glazed",facing=pi/2)
        for yy in ((-.68,-.08,.48) if x<0 else (-.52,-.02)):
            dormer(g,x+w*.43,yy,eave+.080,pi/2)
        if x>0:
            for yy in (-.40,.15):
                start=len(g.verts)
                cloth(g,0,0,.32,.188,.38)
                set_local(g,start,x+w*.5+.023,yy,pi/2)
    # Rear collegiate hall and the shaded open cloister crossing its facade.
    g.box(0,.83,.115,1.64,.64,1.05,"ashlar")
    roof(g,0,.83,1.16,.71,1.77,.35,pi/2)
    for x in (-.52,-.10,.32,.66):
        window(g,x,.509,.77,.19,.31,"glazed",trim=False)
        framed_bookcase(g,x,.47,.21,.27,.40)
    for x in (-.57,-.18,.21,.60):
        arch_rib(g,x,.26,.16,.35,.50,thick=.034,depth=.078)
    # Warm single-pitch pantile canopy with its fall towards the courtyard.
    for j in range(5):
        x0,x1=-.8+j*.32,-.8+(j+1)*.32
        mural(g,[(x0,.19,.69),(x1,.19,.69),(x1,.52,.84),(x0,.52,.84)],(0,-1,1),"terracotta")
    g.box(0,.204,.65,1.62,.084,.046,"oak")
    for x in (-.77,-.38,.015,.40,.79):
        turn(g,x,.245,[(.115,.062),(.157,.062),(.184,.037),(.48,.035),
                       (.51,.053),(.54,.055)],"limestone",6)
    # Astronomer's tower has its own open skyline, with a zodiac frieze.
    tx,ty=.845,.70
    turn(g,tx,ty,[(.112,.38),(.23,.38),(.265,.336),(1.37,.336),
                  (1.41,.36),(1.46,.347),(1.97,.347),(2.0,.38),(2.18,.38),
                  (2.22,.40),(2.25,.36)],"ashlar",12,pi/12)
    for i in range(8):
        a=tau*i/8
        x,y=tx+.336*cos(a),ty+.336*sin(a)
        window(g,x,y,1.55,.09,.28,"lancet",facing=a+pi/2,trim=False)
    band(g,tx,ty,2.008,.389,.16)
    gilded_instrument(g,tx,ty,2.584,.352)
    courtyard(g)
    add_socket("SOCKET_RALLY",(0,-1.20,.114))


def bell_tower(g,x,y):
    w=.65
    plinth(g,x,y,.11,w+.097,w+.10,.20,"lightstone",.028)
    g.box(x,y,.28,w,w,1.94,"ashlar")
    front=y-w/2
    for z in (.84,1.48,2.12):
        g.box(x,y,z,w+.055,w+.055,.061,"limestone")
    for level in (.29,.95,1.59):
        for delta in (-.135,.135):
            window(g,x+delta,front,level,.172,.45,"lancet",trim=False)
            window(g,x+w*.5,y+delta,level,.172,.45,"lancet",facing=pi/2,trim=False)
    # Belfry is open on all four elevations; the actual bronze bell remains in view.
    for dx in (-1,1):
        for dy in (-1,1):
            px=x+dx*w*.45
            py=y+dy*w*.45
            g.box(px,py,.22,.072,.072,2.52,"limestone")
            finial(g,px,py,2.75,.38,.063)
    turn(g,x,y-.028,[(2.245,.02),(2.258,.047),(2.288,.046),(2.34,.024)],"iron",8)
    turn(g,x,y-.028,[(2.307,.19),(2.323,.205),(2.35,.192),(2.395,.147),
                      (2.514,.107),(2.565,.066),(2.58,.031)],"brass",12)
    g.stick((x-.188,y-.03,2.63),(x+.188,y-.03,2.63),.045,"oak")
    g.stick((x,y-.028,2.55),(x,y-.028,2.78),.038,"iron")
    for angle in (0,pi/2,pi,3*pi/2):
        fx=x+sin(angle)*w*.47
        fy=y-cos(angle)*w*.47
        arch_rib(g,fx,fy,2.16,.462,.62,angle,thick=.056,depth=.045)
    g.box(x,y,2.766,w+.058,w+.058,.090,"lightstone")
    turn(g,x,y,[(2.85,.37),(2.89,.33),(3.01,.20)],"roof_blue",4,pi/4)
    for dy in (-1,1):
        for dx in (-1,1):
            finial(g,x+dx*.166,y+dy*.166,2.85,.24,.032)
    for angle in (0,pi/2,pi,3*pi/2):
        first=len(g.verts)
        mural(g,[(-.28,-.358,2.778),(.28,-.358,2.778),(.28,-.358,2.845),
                 (-.28,-.358,2.845)],(0,-1,0),"diaper")
        set_local(g,first,x,y,angle)


def rose(g,x,y,z,r):
    n=28
    uv=[(.5+.5*cos(tau*j/n),.5+.5*sin(tau*j/n)) for j in range(n)]
    mural(g,[(x+(u-.5)*2*r,y,z+(v-.5)*2*r) for u,v in uv],(0,-1,0),"rose",uv)
    hoop(g,(x,y-.014,z),(1,0,0),(0,0,1),r*1.005,.039,"limestone",28)
    hoop(g,(x,y-.021,z),(1,0,0),(0,0,1),r*.93,.013,"brass",20)
    hoop(g,(x,y-.021,z),(1,0,0),(0,0,1),r*.194,.015,"brass",12)
    for j in range(8):
        a=tau*j/8+pi/8
        g.stick((x+r*.22*cos(a),y-.012,z+r*.22*sin(a)),
                (x+r*.89*cos(a),y-.012,z+r*.89*sin(a)),.013,"brass",n=3)


def flying_buttress(g,side,y):
    x=side*1.54
    plinth(g,x,y,.11,.23,.256,.21,"lightstone",.025)
    g.box(x,y,.310,.158,.18,.84,"ashlar")
    g.box(x,y,1.13,.19,.218,.070,"limestone")
    g.box(x,y,1.20,.122,.158,.395,"ashlar")
    finial(g,x,y,1.58,.54,.096)
    # Concave underside sweeps clear of the aisle roof, carrying thrust to
    # a separate outpier. Two strainer arches leave a visible slit of daylight.
    for z in (1.03,1.47):
        section=[(.72,z+.56),(.72,z+.72),(1.53,z+.10),(1.55,z-.08),
                 (1.40,z+.06),(1.20,z+.25),(.99,z+.405),(.84,z+.475)]
        g.front([(side*u,h) for u,h in section],y-.052,.104,"lightstone")
        g.stick((side*.74,y,z+.705),(side*1.54,y,z+.093),.05,"limestone")


def crossing(g):
    x,y=0,.45
    n=20
    turn(g,x,y,[(1.83,.80),(1.9,.84),(1.97,.78),(2.31,.78),
                (2.35,.82),(2.40,.81)],"limestone",n,0)
    for j in range(12):
        a=tau*j/12
        px,py=x+.776*cos(a),y+.776*sin(a)
        window(g,px,py,1.986,.19,.277,"glazed",facing=a+pi/2,trim=False)
    profile=[(2.385,.806),(2.46,.80),(2.60,.77),(2.76,.70),(2.92,.59),
             (3.055,.455),(3.16,.271),(3.195,.13)]
    turn(g,x,y,profile,("gold","honey_gold","gold","pale_gold"),n,0)
    # Meridian seams taper at the lantern and produce real highlights in silhouette.
    for j in range(10):
        a=tau*j/10
        for (z0,r0),(z1,r1) in zip(profile,profile[1:]):
            p=(x+(r0+.008)*cos(a),y+(r0+.008)*sin(a),z0)
            q=(x+(r1+.008)*cos(a),y+(r1+.008)*sin(a),z1)
            u,v=(-sin(a)*.013,cos(a)*.013)
            points=[(p[0]-u,p[1]-v,p[2]),(p[0]+u,p[1]+v,p[2]),
                    (q[0]+u*.8,q[1]+v*.8,q[2]),(q[0]-u*.8,q[1]-v*.8,q[2])]
            panel(g,points,(cos(a),sin(a),.6),"brass")
    turn(g,x,y,[(3.18,.14),(3.22,.15),(3.25,.126)],"brass",10)
    for j in range(6):
        a=tau*j/6
        g.stick((x+.102*cos(a),y+.102*sin(a),3.23),
                (x+.096*cos(a),y+.096*sin(a),3.39),.028,"brass",n=4)
    turn(g,x,y,[(3.38,.142),(3.40,.141),(3.49,.09),(3.53,.034)],"brass",10)
    g.stick((x,y,3.50),(x,y,3.71),.035,"brass")
    g.stick((x-.071,y,3.64),(x+.071,y,3.64),.029,"brass")


def wonder(g):
    plot(g,4)
    g.bevel_box(0,0,.079,3.71,3.70,.047,"paving",.043)
    # Central nave runs back to a polygonal chevet. Its clerestory is
    # higher than the two shed-roof aisles under the flying buttresses.
    g.box(0,-.075,.125,1.47,3.02,1.64,"ashlar")
    roof(g,0,-.075,1.765,1.52,3.12,.51)
    turn(g,0,1.16,[(.128,.69),(1.37,.69),(1.42,.72),(1.91,.18)],"ashlar",8)
    for side in (-1,1):
        g.box(side*.954,.29,.125,.46,2.32,.88,"ashlar")
        for j,y in enumerate((-.48,.31,1.085)):
            for a,b in ((0,.52),(.52,1)):
                def eave(t,yy):
                    return (side*(.713+.52*t),yy,1.376-.342*t)
                quad=[eave(b,y-.40),eave(b,y+.40),eave(a,y+.40),eave(a,y-.40)]
                mural(g,quad,(side,0,1),"tile")
            window(g,side*1.187,y,.26,.26,.61,"lancet",facing=side*pi/2)
            window(g,side*.738,y,1.32,.25,.378,"glazed",facing=side*pi/2,trim=False)
            flying_buttress(g,side,y-.22)
        bell_tower(g,side*1.016,-1.12)
        # Consecration banners over the outside aisle face. The upper border is
        # anchored beneath the belfry stringcourse, clear of the flying arches.
        start=len(g.verts)
        cloth(g,0,0,.92,.262,.552)
        set_local(g,start,side*(1.016+.35),-1.12,side*pi/2)
    fy=-1.586
    g.front([(-.763,.12),(.763,.12),(.763,1.84),(0,2.504),(-.763,1.84)],fy,.18,"ashlar")
    for side in (-1,1):
        g.stick((side*.782,fy-.046,1.815),(0,fy-.046,2.54),.075,"limestone")
        g.stick((side*.700,fy-.045,1.815),(0,fy-.045,2.452),.024,"brass")
        finial(g,side*.733,fy-.035,1.74,.48,.073)
    rose(g,0,fy-.062,1.648,.465)
    # Three deep moulded orders bring the actual portal forward of the towers.
    window(g,0,fy,.206,.649,.865,"portal",trim=False)
    for j in range(3):
        arch_rib(g,0,fy-.024-.032*j,.194,.67+.14*j,.895+.09*j,thick=.043,depth=.046,
                 mat="lightstone" if j!=1 else "brass")
    for side in (-1,1):
        px=side*.637
        cloth(g,px,fy-.077,.52,.152,.459)
        g.stick((side*.56,fy-.17,.84),(0,fy-.17,1.325),.043,"limestone")
    stairs(g,0,-1.80,.108,.96,3)
    crossing(g)
    add_socket("SOCKET_RALLY",(0,-1.83,.13))


RECIPES = {
    "university_west_europe_castle": (university,3500),
    "wonder_west_europe_imperial": (wonder,5000),
}


def build(outdir):
    outdir.mkdir(parents=True,exist_ok=True)
    for name,(recipe,limit) in RECIPES.items():
        reset_scene()
        pigments=palette({"ashlar":"c6ab86","limestone":"efdab3","lightstone":"e0c8a3",
                          "roof_blue":"455363","lead":"566173","ocean":"447e8a",
                          "grass_dark":"788345","paving":"c6b18b","gold":"d59b3d",
                          "honey_gold":"bf802d","pale_gold":"edb84e"})
        for tag in ("gold","honey_gold","pale_gold"):
            pigments[tag]=(pigments["brass"][0],pigments[tag][1])
        illuminate_palette(pigments)
        g=GuildGeometry()
        g.inlays={}
        g.face_inlays={}
        recipe(g)
        g.cull_interior()
        veneer(g)
        obj=g.object(name,pigments,ao=True)
        apply_architectural_paint(obj,g.materials)
        apply_illuminations(obj,g)
        obj.data.calc_loop_triangles()
        count=len(obj.data.loop_triangles)
        print(f"{name}: {count:,} triangles (hard limit {limit:,})",flush=True)
        if count>limit:
            raise ValueError(f"{name} exceeds triangle budget")
        export_glb(str(outdir/(name+".glb")),export_vertex_color="ACTIVE")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--outdir",type=Path,required=True)
    build(parser.parse_args(sys.argv[sys.argv.index("--")+1:]).outdir)
