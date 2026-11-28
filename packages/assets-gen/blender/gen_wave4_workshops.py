"""Shield Kingdom guilds: the armourer's coal forge and the heavy timber yard."""

from math import cos, pi, sin, tau
from pathlib import Path
import sys

from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from building_craft import Joinery, barrel, doorway, palette, plot, shield, window
from common_utils import add_socket, export_glb, make_pbr_material, reset_scene
from gen_guilds import circular_section, guild_palette, plinth, swept_metal, voussoirs, wheel
from gen_wave2_timber import hewn_log
from generator_cli import generator_args, selected_assets
from hero_royal import PROFILE, lamp
from pbr_craft import finish_pbr
from royal_masonry import place, royal_palette, spun


def garniture(g,x,y):
    """A burnished cuirass on an oak display stand; the breast ridge casts a clear shadow."""
    rack=Joinery()
    for side in (-1,1):
        rack.stick((side*.24,.06,.10),(side*.22,.06,1.08),.058,'wood')
        rack.stick((side*.22,-.080,.086),(side*.22,.170,.086),.062,'wood')
    rack.stick((-.27,.055,1.04),(.27,.055,1.04),.051,'oak',n=6)
    for side in (-1,1):
        rack.stick((side*.112,.049,1.04),(side*.122,-.012,.956),.023,'oxblood')
    # The silhouette narrows below the armpit, widens over the ribs, then pinches at the waist.
    rows = [(.56,.121,.058),(.606,.142,.075),(.67,.139,.090),(.73,.169,.111),
            (.802,.187,.117),(.846,.166,.114),(.90,.157,.091),(.946,.148,.067)]
    sections=[]
    for i,(z,r,d) in enumerate(rows):
        ring=[]
        for j in range(12):
            a = -pi/2+j*tau/12
            zz = z+(.037*abs(cos(a))-.020*max(0,-sin(a)) if i==7 else 0)
            if i==0: zz-=.036*max(0,-sin(a))**5
            ring.append((r*cos(a),-.023+d*sin(a)-.017*max(0,-sin(a))**7,zz))
        sections.append(ring)
    tone = ['iron']+['steeltrim' if k==0 else 'plate' for k in range(7) for _ in range(12)]+['iron']
    rack.rings(sections,tone)
    for side in (-1,1):
        for index in range(3):
            r=.087-.009*index
            xx=side*(.161+.009*(2-index))
            spun(rack,xx,-.01,[(.815+.030*index,r),(.842+.030*index,r*.99),
                                (.862+.030*index,r*.80)],8,['steeltrim','plate'])
        for i in range(3):
            z=.56-i*.037
            rack.front([(side*.008,z+.014),(side*.121,z+.017),(side*.145,z-.032),
                        (side*.101,z-.045),(side*.009,z-.039)],-.102-.002*i,.025,'plate')
            rack.stick((side*.11,-.111,z-.01),(side*.11,-.122,z-.01),.014,'brass',n=6)
    place(g,rack,x,y,yaw=-.12)


def slack_tub(g,x,y):
    # Individual staves surround a low water surface visible between the iron bindings.
    for i in range(12):
        a,b=i*tau/12+.012,(i+1)*tau/12-.012
        block=[]
        for z,r in ((.087,.129),(.305,.168),(.305,.147),(.273,.143)):
            block.extend([(x+r*cos(t),y+r*sin(t),z+.006*sin(i*2.2)) for t in (a,b)])
        g.solid(block,[(0,1,3,2),(2,3,5,4),(4,5,7,6)],'oak' if i%3 else 'sap')
    for z,r in ((.135,.138),(.261,.160)):
        for i in range(12):
            a,b=i*tau/12,(i+1)*tau/12
            g.solid([(x+r*cos(t),y+r*sin(t),z+h) for h in (0,.027) for t in (a,b)],
                    [(0,1,3,2)],'iron')
    g.pillar(x,y,.252,.148,.148,.012,'water',12,angle=0)


def coal_hod(g,x,y):
    # Oak slats enclose a shallow charcoal bin next to the bellows.
    for side in (-1,1):
        for i in range(4):
            g.box(x+(i-1.5)*.102,y+side*.143,.10,.097,.032,.220,'wood' if i%2 else 'oak')
        for level in (.137,.277):
            g.box(x,y+side*.157,level,.426,.023,.034,'iron')
        g.box(x+side*.205,y,.10,.029,.269,.213,'oak')
    for i in range(18):
        xx=x+(i%5-2)*.069+.014*cos(4*i)
        yy=y+(i//5-1.5)*.063+.014*sin(3.7*i)
        zz=.279+.028*(1-abs(i%5-2)/2)
        lump=[]
        r=.050+.009*sin(2*i)
        for h,s in ((0,.83),(.035,1),(.074,.61)):
            lump.append([(xx+r*s*cos(i+k*tau/5),yy+r*s*sin(i+k*tau/5),zz+h+.008*cos(k+i))
                         for k in range(5)])
        g.rings(lump,['coal']+['coal' if k%5 else 'smoke' for k in range(10)]+['coal'])


def shoe_sign(g,x,y,z):
    # Two open heel ends and the concave inner curve read as a horseshoe against the plaster.
    for k in range(9):
        a,b=pi*(.77+k*1.46/9),pi*(.77+(k+1)*1.46/9)
        pts=[(x+r*cos(t),z+r*sin(t)) for t,r in ((a,.075),(a,.049),(b,.049),(b,.075))]
        g.front(pts,y,.014,'iron')
    for k in (0,2,5,8):
        a=pi*(.77+(k+.5)*1.46/9)
        xx=x+.062*cos(a);zz=z+.062*sin(a)
        g.stick((xx,y-.008,zz),(xx,y+.004,zz),.014,'brass',n=5)


def stone_ball(g,x,y,z,r,seed):
    rings=[]
    for i,(h,s) in enumerate(((-.86,.53),(-.45,.93),(.17,1),(.68,.72),(.92,.36))):
        rings.append([(x+r*s*(1+.045*sin(k*2.13+seed))*cos(tau*k/7+.07*i+seed),
                       y+r*s*sin(tau*k/7+.07*i+seed),z+r*h) for k in range(7)])
    g.rings(rings,['slate']+['stone' if (i+seed)%7<3 else 'ashlar' for i in range(28)]+['creamstone'])



# The warm low smithy and the tall, cool wheelwright hall follow their separate M18 elevations.
PAINT = {
    'fired': ('a35941', 'shingle'), 'oxide': ('8e4936', 'shingle'),
    'clay': ('bc7451', 'shingle'), 'smoked': ('93846f', 'masonry'),
    'lime': ('bfb196', 'stone'), 'shell': ('d2bfa1', 'stone'),
    'coursed': ('8b8377', 'masonry'), 'soot': ('393735', 'granite'),
    'truss': ('725039', 'wood'), 'honey': ('9b7453', 'wood'),
    'chalk': ('d8c6a5', 'plaster'), 'ironwork': ('606364', 'cast_iron'),
    'slate1': ('57616b', 'shingle'), 'slate2': ('748089', 'shingle'),
    'slate3': ('4b5760', 'shingle'), 'paving': ('968b77', 'granite'),
    'adze': ('917052', 'wood'), 'pale': ('bb976c', 'endgrain'), 'bark': ('5a4837','bark'),
    'plate': ('8a9394','armour'), 'steeltrim': ('bcc1b8','steel'), 'coal': ('302f30','granite'),
    'water': ('576c6a','steel'), 'rope': ('a28762','rope'),
}


def stone_course(g, length, height, row, cols, materials, seed=0, depth=.075):
    """A strip of exposed hammer-dressed faces. The hidden back beds meet the mortar."""
    edges = [0] + [(i + .5*(row % 2))/cols for i in range(cols+1)
                   if 0 < i + .5*(row % 2) < cols] + [1]
    for j, (a, b) in enumerate(zip(edges, edges[1:])):
        n = (13*j + 5*row + seed) % 17
        left, right = (a-.5)*length+.0025, (b-.5)*length-.0025
        top = height-.004
        cut = min(.017, (right-left)*.12)
        contour = [(left+cut,.002),(right-.011,.002),(right,.012),
                   (right,top-cut),(right-cut,top),(left+.009,top),(left,top-.013),(left,.014)]
        # Recessed arrises on the four corners allow the key light to describe the masonry.
        mid = .5*(left+right)
        verts = [(x,depth,z) for x,z in contour]
        verts += [(x,-.001*n,z) for x,z in contour]
        verts += [(mid+(x-mid)*.946,-.010-.001*n,height/2+(z-height/2)*.90) for x,z in contour]
        faces = [(16,17,18,19,20,21,22,23)]
        for r in (0,8):
            for k in range(8):
                nxt = (k+1)%8
                faces.append((r+k,r+nxt,r+nxt+8,r+k+8))
        g.solid(verts,faces,materials[n % len(materials)])


def wall_course(g,x,y,z,length,height,row,cols,mats,yaw=0,seed=0):
    front = Joinery()
    stone_course(front,length,height,row,cols,mats,seed)
    place(g,front,x,y,z,yaw)


def apron(g):
    """Broken cobble strips around both shop thresholds and the stone curb at the verge."""
    for row in range(10):
        y=-1.25+row*.27
        for col in range(11):
            n=(23*col+17*row)%43
            x=-1.26+col*.242 + .056*(row%2)
            if y>-.64 and abs(x)<.96:
                continue
            w=.102+.006*(n%3); d=.103+.008*(n%3)
            outline=[(x-w+.021,y-d),(x+w-.025,y-d+.004),(x+w,y-d+.024),
                     (x+w-.01,y+d-.015),(x+w-.033,y+d),(x-w,y+d-.01),(x-w,y-d+.022)]
            g.horizontal(outline,.08,.027+.002*(n%5),'paving' if n%4 else 'coursed')
    for side in (-1,1):
        for i in range(13):
            p=(i-6)*.207
            g.bevel_box(p,side*1.373,.018,.20,.063,.090,'mossstone' if i%5 else 'ashlar',.009)
            g.bevel_box(side*1.372,p,.018,.067,.20,.094,'mossstone' if i%3 else 'ashlar',.009)


def pitched_roof(g,x,y,eave,span,length,rise,rows,cols,clay=False,yaw=0,sides=(-1,1)):
    """Laid roof courses. Clay tiles have an arched transverse section, slates a chipped nose."""
    roof=Joinery()
    slate=('slate1','slate1','slate2','slate1','slate3')
    ceramic=('fired','fired','oxide','fired','clay','oxide','clay')
    colors=ceramic if clay else slate
    for sign in sides:
        def point(t,v,h):
            return (sign*t*span*.5,v,eave+(1-t)*rise+h)
        shell=[point(0,-length/2,-.027),point(0,length/2,-.027),
               point(1,length/2,-.027),point(1,-length/2,-.027)]
        roof.rings([shell,[(a,b,c-.036) for a,b,c in shell]],'truss')
        roof.stick(point(1,-length/2,-.058),point(1,length/2,-.058),.088,'truss')
        for j in range(cols//2+1):
            v=-length/2+j*length/(cols//2)
            roof.stick(point(0,v,-.072),point(1.025,v,-.072),.048,'honey',.064)
        for row in range(rows):
            edges=[0]+[(j+.5*(row%2))/cols for j in range(cols+1) if 0<j+.5*(row%2)<cols]+[1]
            for j,(a,b) in enumerate(zip(edges,edges[1:])):
                code=(19*row+37*j+5*sign)%41
                y0,y1=(a-.5)*length+.0013,(b-.5)*length-.0013
                top=row/rows
                nose=(row+1)/rows+.006+.0012*(code%4)
                yy=[y0,y0+(y1-y0)*.22,(y0+y1)/2,y1-.22*(y1-y0),y1]
                crown=(.019 if clay else .004)*(1+.05*(code%3))
                hump=(0,crown*.72,crown,crown*.72,0)
                # Successive rows overlap the thin ends. Only exposed top, sides and nose are meshed.
                verts=[point(top,v,-.006+h) for v,h in zip(yy,hump)]
                verts += [point(nose-(.012 if k in (0,4) else 0),v,.023+h) for k,(v,h) in enumerate(zip(yy,hump))]
                verts += [point(nose-(.012 if k in (0,4) else 0),v,.011+h*.83) for k,(v,h) in enumerate(zip(yy,hump))]
                faces=[(k,k+1,k+6,k+5) for k in range(4)]
                faces += [(k+5,k+6,k+11,k+10) for k in range(4)]+[(0,5,10),(4,14,9)]
                roof.solid(verts,faces,colors[code%len(colors)])
    for j in range(max(3,cols//2)):
        count=max(3,cols//2); lo=(j/count-.5)*length; hi=((j+1)/count-.5)*length
        shape=[(-.077,-.036),(-.072,.031),(-.045,.077),(0,.086),(.052,.067),(.075,.023),(.078,-.035)]
        roof.rings([[(u,v,eave+rise+c) for u,c in shape] for v in (lo,hi-.001)],colors[j%len(colors)])
    place(g,roof,x,y,yaw=yaw)


def mullioned(g,x,y,z,yaw=0):
    panel=Joinery()
    window(panel,0,0,z,.29,.39)
    for k in (-1,1):
        for j in (-1,0,1):
            x0=max(-.113,j*.106-.120); x1=min(.113,j*.106+.120)
            panel.stick((x0,-.071,z+.20+k*(x0-j*.106)),
                        (x1,-.071,z+.20+k*(x1-j*.106)),.011,'ironwork',n=5)
    place(g,panel,x,y,yaw=yaw)


def forge_stack(g,x,y):
    """A corbelled open hearth, tapered limestone throat and five brick chimney courses."""
    front=y-.43
    plinth(g,x,y,.097,.87,.90,.20,'coursed')
    g.box(x,y+.29,.296,.84,.20,.67,'soot')
    for side in (-1,1):
        xx=x+side*.340
        g.box(xx,y,.295,.172,.84,.587,'coursed')
        for row in range(4):
            wall_course(g,xx,front,.293+row*.106,.184,.106,row,1,('lime','ashlar'),seed=row)
        for row in range(6):
            wall_course(g,x+side*.426,y,.296+row*.12,.838,.12,row,3,
                        ('ashlar','smoked','lime','stone','mossstone'),side*pi/2,side+2)
        for j in range(5):
            g.box(x+(j-2)*.102,y-.06,.289,.098,.59,.025,'smoked')
    for row in range(6):
        wall_course(g,x,y+.431,.296+row*.12,.842,.12,row,3,('smoked','stone','ashlar'),pi,row)
    voussoirs(g,x,front-.017,.665,.252,.173,.41,13)
    for k in range(13):
        xx=x+(.197*cos(2.13*k)); yy=y-.222+.081*sin(k*1.57)
        g.pillar(xx,yy,.31,.037+.01*(k%3),.027,.035,'charcoal_glow',7)
    for k in range(6):
        xx=x+(k-2.5)*.065
        loop=[(xx+.047*cos(a*tau/7),y-.191+.035*sin(a*tau/7),.344) for a in range(7)]
        g.rings([loop,[(xx+(u-xx)*.67+.012,v+.01,.42) for u,v,z in loop],
                      [(xx+(u-xx)*.08-.018,v+.027,.48+.052*sin(k)) for u,v,z in loop]],
                'flame_gold' if k%3==0 else 'charcoal_glow')
    for row in range(11):
        z=1.015+row*.095
        r=max(.208,.446-.026*row)
        for k in range(4):
            ang=k*pi/2
            p=Joinery()
            stone_course(p,2*r,.099,row,3 if row<7 else 2,
                         ('ashlar','stone','smoked','lime','ashlar','mossstone','smoked'),k)
            for v in p.verts:
                v.x*=1-.023*v.z/(r*.099)
                v.y+=.023*v.z/.099
            place(g,p,x+r*sin(ang),y-r*cos(ang),z,ang)
    g.box(x,y,1.03,.40,.40,1.036,'soot')
    for row in range(7):
        r=.217+(.022 if row in (2,5,6) else 0)
        for k in range(4):
            ang=k*pi/2
            wall_course(g,x+r*sin(ang),y-r*cos(ang),2.051+row*.073,r*2,.074,row,3,
                        ('fired','oxide','clay'),ang,k)
    g.box(x,y,2.46,.405,.405,.006,'soot')
    add_socket('SOCKET_FIRE_01',(x,y-.22,.43))


def furnace(g):
    # Public side is fully open. The rear and west walls hold the timber bays and forge tools.
    x,y=-.285,.12
    g.box(x,.858,.12,1.93,.12,1.13,'chalk')
    g.box(-1.24,y,.115,.108,1.48,1.19,'chalk')
    for sx in (-1.242,.668):
        g.front([(sx-.045,1.21),(sx+.045,1.21),(sx+.045,1.30),(sx-.045,1.30)],-.605,1.46,'truss')
        part=Joinery()
        part.front([(-.74,1.21),(.74,1.21),(0,1.90)],-.037,.074,'chalk')
        for side in (-1,1):
            part.stick((side*.735,-.061,1.23),(0,-.061,1.91),.079,'truss')
            part.stick((side*.31,-.062,1.24),(side*.34,-.062,1.57),.058,'truss')
        place(g,part,sx,y,yaw=pi/2)
    for xx in (-1.24,-.69,.145,.68):
        for yy in (-.61,.855):
            g.bevel_box(xx,yy,.093,.156,.164,.15,'ashlar',.017)
            hewn_log(g,(xx,yy,.23),(xx,yy,1.24),.121,.113,8)
            for side in (-1,1):
                if -1.25 < xx+side*.22 < .84:
                    g.stick((xx,yy,.935),(xx+side*.224,yy,1.218),.078,'honey',.091,5)
    for yy in (-.61,.855):
        g.box(x,yy,1.194,2.03,.15,.106,'truss')
        for xx in (-1.17,-.66,-.14,.38,.62):
            g.stick((xx,yy-.087,1.25),(xx,yy-.093,1.25),.024,'ironwork',n=7)
    for xx in (-.96,-.33,.34):
        g.stick((xx-.24,.783,.303),(xx+.24,.783,1.184),.084,'truss')
    for row in range(2):
        wall_course(g,x,.787,.099+row*.106,1.94,.106,row,7,('lime','coursed','ashlar'))
        wall_course(g,-1.306,.125,.099+row*.115,1.50,.115,row,5,('ashlar','coursed'),-pi/2)
    g.box(-.984,-.61,.23,.45,.07,.97,'chalk')
    mullioned(g,-.995,-.651,.574)
    mullioned(g,-1.31,.383,.595,-pi/2)
    doorway(g,-.337,.788,.11,.35,.74)
    slate_z=1.303
    pitched_roof(g,-.285,.125,slate_z,1.77,2.06,.68,8,21,True,pi/2)
    # Low hooded dormer over the rear of the covered anvil bench.
    g.box(-.304,.035,1.832,.278,.293,.226,'truss')
    for j in range(4):
        g.box(-.303,-.126,1.882+j*.038,.251,.049,.018,'honey')
    pitched_roof(g,-.304,.030,2.046,.38,.40,.17,3,4,True)
    forge_stack(g,.916,-.156)
    shield(g,-.62,-.697,.718,.263,.386)
    work=Joinery()
    garniture(work,0,0)
    for v in work.verts:
        v*=.76
    place(g,work,-.33,.31,.048)
    g.pillar(-.23,-.765,.095,.181,.165,.27,'bark',12)
    g.pillar(-.23,-.765,.20,.182,.18,.036,'ironwork',12)
    swept_metal(g,-.23,-.765,.363,1.00)
    slack_tub(g,.203,-.851)
    barrel(g,-.915,-.793,.115,.134,.324)
    coal_hod(g,.85,.71)
    shoe_sign(g,-1.005,-.665,.403)
    lamp(g,.328,.648,.789)


def workshop_truss(g,y):
    for s in (-1,1):
        xx=s*.91
        g.bevel_box(xx,y,.095,.182,.183,.29,'lime',.018)
        g.bevel_box(xx,y,.358,.211,.214,.058,'shell',.012)
        hewn_log(g,(xx,y,.407),(xx,y,1.334),.156,.124,8)
        g.stick((xx,y,1.291),(0,y,2.20),.134,'truss',.099)
        # Curved hammerbeam knees tie the posts to the weathered collar.
        knee=[(xx,y,.895),(s*.870,y,1.108),(s*.753,y,1.295),(s*.51,y,1.444)]
        for a,b in zip(knee,knee[1:]):
            g.stick(a,b,.105,'honey',.091,6)
        g.stick((s*.764,y,1.414),(s*.47,y,1.44),.085,'truss')
        g.stick((s*.38,y,1.462),(s*.12,y,1.869),.077,'honey')
        for z in (.631,1.215):
            g.stick((xx,y-.08,z),(xx,y+.08,z),.031,'ironwork',n=8)
    g.stick((-.59,y,1.621),(.59,y,1.621),.084,'truss')
    g.stick((0,y,1.571),(0,y,2.216),.116,'truss')


def stepped_gable(g,y):
    """Stepped limestone coping follows the rake while the central hall remains open."""
    for s in (-1,1):
        for i in range(8):
            x=s*(.995-i*.132)
            z=1.309+i*.128
            g.bevel_box(x,y,z-.12,.179,.17,.235,'lime' if i%3 else 'ashlar',.011)
            g.bevel_box(x,y,z+.097,.192,.196,.045,'shell',.009)
        for i in range(8):
            wall_course(g,s*.963,y-.09,.133+i*.144,.226,.145,i,1,('lime','ashlar','shell'))
        for i in range(6):
            x=s*(.801-i*.133); z=1.382+i*.135
            g.stick((x,y-.064,z),(x-s*.131,y-.064,z+.133),.172,'shell',.169,5)
    g.bevel_box(0,y,2.233,.23,.177,.147,'lime',.010)
    g.bevel_box(0,y,2.358,.258,.208,.044,'shell',.010)


def joiners_aisle(g):
    """A narrow lean-to closes the right-hand gable pier and shelters the long stock."""
    x,front=1.128,-.557
    g.front([(.919,.115),(1.346,.115),(1.346,.952),(.919,1.178)],front,.115,'coursed')
    for row in range(7):
        # The wall leaves a recessed opening for the joiner's narrow leaded light.
        if 2 <= row <= 5:
            for side in (-1,1):
                wall_course(g,x+side*.155,front-.008,.132+row*.107,.115,.107,row,1,('ashlar','lime'))
        else:
            wall_course(g,x,front-.008,.132+row*.107,.419,.107,row,2,('ashlar','lime','stone'))
    mullioned(g,x,front-.008,.355)
    for yy in (-.496,.187,.876):
        g.bevel_box(1.324,yy,.112,.14,.149,.158,'lime',.012)
        hewn_log(g,(1.322,yy,.269),(1.322,yy,.928),.088,.076,7)
        for sign in (-1,1):
            if -.52 < yy+sign*.19 < .91:
                g.stick((1.322,yy,.728),(1.322,yy+sign*.19,.918),.061,'honey')
    g.box(1.326,.188,.906,.071,1.48,.07,'truss')
    pitched_roof(g,.88,.181,.954,.973,1.53,.265,4,13,sides=(1,))


def yard(g):
    for yy in (-.522,.184,.912):
        workshop_truss(g,yy)
    for s in (-1,1):
        xx=s*.92
        g.box(xx,.218,.115,.104,1.53,.39,'coursed')
        for row in range(3):
            wall_course(g,xx+s*.057,.218,.118+row*.125,1.52,.125,row,6,
                        ('lime','ashlar','mossstone'),s*pi/2)
        g.box(xx,.206,1.27,.134,1.63,.13,'truss')
        for yy in (-.52,.175,.91):
            for sign in (-1,1):
                if -.54<yy+sign*.257<1.00:
                    g.stick((xx,yy,1.00),(xx,yy+sign*.258,1.294),.093,'honey',.096,6)
    # The vent lantern has dark-slit louvres on both sides and a small protective slate roof.
    pitched_roof(g,0,.213,1.343,2.168,1.70,.94,9,20)
    g.box(0,.214,2.161,.319,1.52,.337,'truss')
    for side in (-1,1):
        for i in range(8):
            yy=-.443+i*.191
            g.box(side*.172,yy,2.289,.038,.039,.211,'honey')
        for j in range(3):
            g.box(side*.161,.215,2.306+j*.062,.046,1.47,.024,'honey')
    pitched_roof(g,0,.214,2.504,.488,1.66,.161,3,16)
    for yy in (-.606,1.039):
        stepped_gable(g,yy)
    joiners_aisle(g)
    for i in range(11):
        yy=-.938+i*.181
        for side in (-1,1):
            g.box(side*.224,yy,.105,.396,.173,.045,'truss' if i%4 else 'honey')
    for xx in (-.442,.442):
        g.box(xx,.018,.123,.044,2.147,.049,'ironwork')
    # Open service hoist: the rope, hanging wheel and loose blanks identify the wheelwright.
    hewn_log(g,(-1.153,-.854,.30),(-1.153,-.854,1.543),.145,.109,9)
    g.bevel_box(-1.153,-.854,.101,.262,.254,.228,'lime',.022)
    hewn_log(g,(-1.27,-.856,1.509),(-.524,-.853,1.553),.139,.11,8)
    g.stick((-1.145,-.85,1.112),(-.79,-.85,1.55),.087,'honey',.073,6)
    wheel(g,-.585,-.849,1.51,.071,'front',16)
    for dx in (-.055,.055):
        g.stick((-.585+dx,-.86,1.49),(-.585+dx,-.86,.879),.016,'rope',n=6)
        g.stick((-.585+dx,-.86,.879),(-.585+dx*2.7,-.86,.756),.016,'rope',n=6)
    wheel(g,-.585,-.856,.586,.254,'front',24)
    for i in range(4):
        x=.633+i*.165; y=-.769
        wheel(g,x,y,.385,.273,'side',20)
        circular_section(g,(x,y,.385),.28,.266,.038,20,'ironwork','side')
    for z in (.195,.292,.393):
        for i in range(3):
            hewn_log(g,(.802+i*.101,-.24,z),(.802+i*.101,.56,z),.103,.093,8)
    for i in range(3):
        hewn_log(g,(-1.147,.074+i*.196,.19),(-1.147,.064+i*.196,.825),.139,.115,8)
    g.box(.075,.272,.485,.84,.35,.065,'honey')
    g.stick((-.207,.250,.569),(.375,.250,.569),.046,'truss',.038,8)
    for xx in (-.283,.426):
        for yy in (.144,.402):
            g.box(xx,yy,.12,.055,.056,.366,'truss')
    shield(g,.959,-.743,.798,.25,.371)
    lamp(g,-.903,-.689,.855)


RECIPES=(('blacksmith_west_europe_feudal',furnace),('siege_workshop_west_europe_castle',yard))


def build_mesh(name,recipe):
    reset_scene()
    g=Joinery()
    plot(g,3)
    apron(g)
    recipe(g)
    pigments=guild_palette() | royal_palette() | palette({key:color for key,(color,_) in PAINT.items()})
    profiles=PROFILE | {key:profile for key,(_,profile) in PAINT.items()} | {
        'smoke':'masonry','limestone':'stone','charcoal_glow':'red_coal','flame_gold':'flame_core'}
    obj=g.object(name,pigments,ao=True)
    glows={}
    if recipe is furnace:
        for key,rgb,power in (('red_coal',(1,.088,.009),1.85),('flame_core',(1,.40,.034),2.15)):
            glows[key]=make_pbr_material('MAT_'+key.upper(),(*rgb,1),roughness=.82,
                                          emission_color=(*rgb,1),emission_strength=power)
    finish_pbr(obj,[profiles[key] for key in g.materials],emissive_materials=glows,texture_size=1024)
    return obj


if __name__=='__main__':
    directory,only=generator_args()
    for name,recipe in selected_assets(RECIPES,only):
        build_mesh(name,recipe)
        export_glb(str(directory/(name+'.glb')),export_yup=True,export_vertex_color='ACTIVE',
                   export_tangents=True,export_image_format='WEBP',export_image_quality=88)
