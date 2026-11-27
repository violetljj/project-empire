"""Build the twelve concept-led M9C economic, trade and academic buildings."""

from math import cos, pi, sin, sqrt, tau
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy
from mathutils import Vector
from building_craft import Joinery, barrel, doorway, fence, pennant, shield, window
from common_utils import add_socket, export_glb, reset_scene
from generator_cli import generator_args, selected_assets
from royal_masonry import clipped, place, spun
import m9c_eco_helpers as craft
from m9c_eco_helpers import ridge_roof


MILL_Y=.11
AXLE=(0,-.545,1.43)


def tapered_masonry(g):
    """Lay running bond across the eight battered walls without cutting through the corners."""
    sides,rows=8,7
    angle=pi/sides
    def radius(z): return .586-.131*(z-.08)
    spun(g,0,MILL_Y,[(.078,.571),(.12,.595),(.17,.575),(1.14,radius(1.14))],sides,
         ['mossstone','stone','mortar'],angle)
    for side in range(sides):
        panel=Joinery()
        for row in range(rows):
            low=.157+row*.139
            high=low+.139
            cuts=[-.995,-.32,.36,.995] if row%2 else [-.995,-.67,.02,.69,.995]
            for j,(u,v) in enumerate(zip(cuts,cuts[1:])):
                tint=('ashlar','stone','mossstone','creamstone','dust','ashlar')[(7*j+row*5+side*3)%6]
                def point(t,z,reveal):
                    return (t*radius(z)*sin(angle),-radius(z)*cos(angle)-reveal,z)
                # The front surface is pitched with the batter; the shaded lower bevel
                # and warm upper edge give each stone a readable thickness.
                u+=.009; v-=.009
                face=[point(u,low+.017,.014),point(u+.025,low+.006,.014),
                      point(v-.022,low+.006,.014),point(v,low+.020,.014),
                      point(v,high-.013,.014),point(v-.020,high-.009,.014),
                      point(u+.014,high-.009,.014),point(u,high-.019,.014)]
                back=[point(v,high-.003,.003),point(u,high-.003,.003),
                      point(v+.006,low+.005,.003),point(u-.006,low+.004,.003)]
                panel.solid(face+back,[(0,1,2,3,4,5,6,7),(4,8,9,6,5),(3,10,8,4),
                                      (0,7,6,9,11,1),(1,11,10,2)],tint)
        place(g,panel,0,MILL_Y,yaw=side*tau/sides)


def windmill(g):
    from gen_wave3_mill import grain_yard
    from royal_masonry import opening
    tapered_masonry(g)
    spun(g,0,MILL_Y,[(1.10,.452),(1.15,.499),(1.19,.494),(1.22,.459),(1.48,.430),
                      (1.515,.487)],8,['wood','oak','dark','plaster','wood'],pi/8)
    for i in range(8):
        a=pi/8+i*pi/4
        g.stick((.458*cos(a),MILL_Y+.458*sin(a),1.17),
                (.432*cos(a),MILL_Y+.432*sin(a),1.502),.052,'wood')
        panel=Joinery()
        panel.stick((-.147,-.427,1.20),(.134,-.403,1.473),.045,'oak')
        place(g,panel,0,MILL_Y,yaw=i*pi/4)
    # Staggered, overlapping radial shakes share a dark under-roof at their joints.
    spun(g,0,MILL_Y,[(1.494,.537),(1.522,.54),(2.075,.028)],16,['wood','shakeshade'])
    for row in range(8):
        n=24-2*row
        z=1.503+row*.069
        r0=.548-row*.064
        for i in range(n):
            a=tau*(i+.46*(row%2))/n
            b=a+tau/n
            def tile(t,r,h): return (r*cos(t),MILL_Y+r*sin(t),h)
            pts=[tile(a,r0,z+.011),tile((a+b)/2,r0+.006,z+.007),tile(b,r0,z+.013),
                 tile(b,r0-.062,z+.091),tile(a,r0-.062,z+.091),tile(a,r0-.01,z-.001),
                 tile((a+b)/2,r0-.01,z-.005),tile(b,r0-.01,z)]
            mat=('oak','shakeoak','shakeshade','shakeoak','oak')[(i*11+row*3)%5]
            g.solid(pts,[(0,1,4),(1,3,4),(1,2,3),(0,5,6,1),(1,6,7,2)],mat)
    spun(g,0,MILL_Y,[(2.057,.065),(2.081,.055),(2.102,.030),(2.143,.016),(2.173,.003)],
         10,['oak','bronze','shakeoak','bronze'])
    arch=Joinery()
    arch.front([(-.139,.094),(.139,.094),(.139,.405),(.106,.481),(0,.519),
                (-.105,.481),(-.139,.405)],-.009,.026,'dark')
    for j in range(6):
        x=(j-2.5)*.043
        h=.314+.096*sqrt(max(0,1-(x/.144)**2))
        arch.box(x,-.018,.103,.040,.021,h,'oak' if j%2 else 'shakeoak')
    opening(arch,0,-.039,.084,.144,.303,.150,.042,.053)
    for z in (.19,.339): arch.box(0,-.039,z,.262,.014,.022,'wood')
    place(g,arch,0,MILL_Y-.535)
    for j in range(3):
        clipped(g,0,-.648+j*.066,.075+j*.025,.37-j*.025,.114,.035,'ashlar',.013)
    for i in (0,2,4,6):
        gable=Joinery()
        gable.box(0,-.014,.752,.115,.033,.162,'dusk')
        gable.box(0,-.032,.744,.154,.052,.023,'carved')
        gable.box(0,-.024,.923,.133,.042,.028,'ashlar')
        gable.stick((0,-.034,.765),(0,-.034,.910),.014,'oak')
        a=i*pi/4
        place(g,gable,.457*sin(a),MILL_Y-.457*cos(a),yaw=a)
    # Reuse the existing sewn sack geometry; stand the replacement millstone upright.
    sacks=Joinery(); grain_yard(sacks)
    for face,tag in zip(sacks.faces,sacks.materials):
        if tag in ('linen','cord'):
            points=[sacks.verts[i] for i in face]
            g.solid([tuple(p+Vector((-.01,-.185,0))) for p in points],[tuple(range(len(face)))],tag)
    pillarstone=Joinery()
    for j in range(16):
        a,b=j*tau/16,(j+1)*tau/16
        def edge(r,t,y): return (r*cos(t),y,.211+r*sin(t))
        pts=[edge(r,t,y) for y in (0,.061) for r,t in ((.044,a),(.173,a),(.173,b),(.044,b))]
        pillarstone.solid(pts,[(0,1,2,3),(4,7,6,5),(1,5,6,2),(0,3,7,4)],'creamstone' if j%4 else 'ashlar')
        pillarstone.stick(edge(.053,a+.15,-.004),edge(.150,b+.10,-.004),.006,'mortar',n=3)
    place(g,pillarstone,-.47,-.335,yaw=-.30)
    g.stick((0,-.268,AXLE[2]),AXLE,.129,'wood',n=12)


def turning_sails():
    """One rigid rotor, revolving around its own stationary windshaft in four seconds."""
    rotor=Joinery()
    for j in range(4):
        theta=(j+.5)*pi/2
        def point(r,w,y):
            return (r*sin(theta)+w*cos(theta),y,r*cos(theta)-w*sin(theta))
        rotor.stick(point(.032,0,0),point(.866,0,0),.048,'wood',.028,n=6)
        for w in (.106,.211):
            rotor.stick(point(.238,w*.81,.003),point(.864,w,.003),.016,'oak')
        for i in range(8):
            r=.236+i*.089
            rotor.stick(point(r,-.016,.006),point(r,.183+.034*r,.006),.017,'oak')
        for i in range(1,7):
            r=.236+i*.089
            for k in range(2):
                w0,w1=.005+k*.102,.107+k*.102
                pts=[point(rr,w*(.83+.17*rr/.86),-.013-.024*sin(pi*w/.211)-(.009 if rr>r else 0))
                     for rr,w in ((r,w0),(r,w1),(r+.089,w1),(r+.089,w0))]
                rotor.solid(pts+[(x,y+.009,z) for x,y,z in pts],
                    [(0,1,2,3),(7,6,5,4),(0,4,5,1),(2,6,7,3)],
                    'team' if i==6 else 'flax')
    for y1,y2,r,tag in ((-.095,-.051,.067,'iron'),(-.053,.040,.082,'oak'),(.038,.101,.062,'iron')):
        rotor.stick((0,y1,0),(0,y2,0),2*r,tag,n=12)
    for p in rotor.verts: p+=Vector(AXLE)
    obj=craft.finish_building(rotor,'Canvas_Sails')
    axle=add_socket('Mill_Axle',AXLE)
    obj.parent=axle
    obj.location=-Vector(AXLE)
    scene=bpy.context.scene
    scene.render.fps=24
    scene.frame_start,scene.frame_end=0,96
    for f in range(0,97,24):
        axle.rotation_euler.y=tau*f/96
        axle.keyframe_insert(data_path='rotation_euler',index=1,frame=f)
    action=axle.animation_data.action
    action.name='idle'
    for channel in action.layers[0].strips[0].channelbag(axle.animation_data.action_slot).fcurves:
        for k in channel.keyframe_points: k.interpolation='LINEAR'
    scene.frame_set(0)


# Houses and work yards

from gen_wave3_camps import saw_log
from gen_wave3_houses import jetty, log_stack, reed_roof
from royal_masonry import crest_banner


def yard_stonework(g,x,y,z,w,d,h,rows=2):
    """Rubblestone with staggered, slightly uneven faces on all four elevations."""
    clipped(g,x,y,z,w-.015,d-.015,h,'slate',.045)
    for sx,sy,length,angle in ((0,-d/2,w,0),(w/2,0,d,pi/2),(0,d/2,w,pi),(-w/2,0,d,-pi/2)):
        face=Joinery()
        count=max(2,round(length/.17))
        for row in range(rows):
            cuts=[0]+[(i+.50*(row%2)+.12*sin(i*4.7+row)) / count for i in range(count) if i+.50*(row%2)>0]+[1]
            for i,(a,b) in enumerate(zip(cuts,cuts[1:])):
                mat=('stone','lightstone','ashlar','mossstone','stone')[(row*3+i)%5]
                left,right=(a-.5)*length+.004,(b-.5)*length-.004
                low,high=z+row*h/rows+.004,z+(row+1)*h/rows-.002
                k=min((right-left)*.16,.013)
                outline=[(left,low+k),(left+k,low),(right,low+.003),(right,high-k),
                         (right-k,high),(left+.006,high-.003)]
                outer=[(xx,-.013-.002*sin(i+row),zz) for xx,zz in outline]
                inset=[(xx,.018,zz) for xx,zz in outline]
                face.solid(outer+inset,[tuple(range(6))]+[(k,(k+1)%6,6+(k+1)%6,6+k) for k in range(6)],mat)
        place(g,face,x+sx,y+sy,0,angle)


def yard_roof(g,x,y,z,w,d,rise,style,across=False,wall='plaster'):
    """Close the gable under the eaves and expose its king posts and rake timbers."""
    part=Joinery()
    if wall:
        part.front([(-w*.445,z-.055),(w*.445,z-.055),(0,z+rise-.035)],-d*.45,d*.9,wall)
        for s in (-1,1):
            end=s*d*.452
            part.stick((0,end,z-.042),(0,end,z+rise-.037),.042,'wood')
            for side in (-1,1):
                part.stick((side*w*.444,end,z-.034),(0,end,z+rise-.018),.044,'wood')
    if style=='thatch':
        sheaves=Joinery()
        reed_roof(sheaves,0,0,0)
        for side in (-1,1):
            for i in range(123):
                u=-.978+1.956*((i*.618034)%1)
                t=.08+(i%4)*.25+.071*sin(i*1.52)
                def straw_end(t,u,h):
                    return (side*.677*t,.687*u,.478*(1-t)+.048*sin(pi*t)+.041*(1-t)**2*abs(u)**3+h)
                end=t+.115+.032*sin(i*2.16)
                sheaves.solid([straw_end(t,u,.051),straw_end(t+.012,u+.006,.052),
                               straw_end(end,u+.008*sin(i),.042)],[(0,1,2)],'wheat' if i%4 else 'rush')
        for point in sheaves.verts:
            point.x*=w/1.354
            point.y*=d/1.374
            point.z*=rise/.478
        place(part,sheaves,0,0,z)
    else:
        ridge_roof(part,0,0,z,w,d,rise,style)
    place(g,part,x,y,0,pi/2 if across else 0)


def yard_frame(g,x,y,z,w,d,h):
    g.box(x,y,z,w,d,h,'plaster')
    for sx,sy,length,yaw in ((0,-d/2,w,0),(w/2,0,d,pi/2),(0,d/2,w,pi),(-w/2,0,d,-pi/2)):
        f=Joinery()
        for u in (-.48,-.17,.17,.48):
            f.box(u*length,0,z,.042,.049,h,'wood')
        for level in (0,h-.045):
            f.box(0,0,z+level,length,.051,.047,'dark')
        for s in (-1,1):
            f.stick((s*length*.475,0,z+h*.19),(s*length*.26,0,z+h*.89),.042,'oak')
        place(g,f,x+sx,y+sy,0,yaw)


def yard_chimney(g,x,y,z,h):
    width=.175
    yard_stonework(g,x,y,z,width,width,h,max(3,round(h/.1)))
    clipped(g,x,y,z+h-.01,.208,.201,.053,'lightstone',.014)
    g.box(x,y,z+h+.040,.12,.112,.005,'shaft')


def yard_lights(g,x,y,z,w,h):
    """Diamond-leaded glass and a separate sill casting a shadow across the wall."""
    g.box(x,y,z,w+.026,.041,h+.024,'dark')
    g.box(x,y-.026,z+.014,w,.021,h,'amber')
    for sign in (-1,1):
        for i in range(-2,5):
            u,v=i/3,(i+3)/3
            a,b=max(0,u),min(1,v)
            if a>=b:
                continue
            def pt(t):
                return (x+(t-.5)*w,y-.041,z+.014+(.5+sign*((t-u)-.5))*h)
            g.stick(pt(a),pt(b),.008,'iron')
    g.box(x,y-.02,z-.025,w+.072,.08,.038,'oak')


def yard_canvas(g,x,y,z,w,d,fall,mat='team'):
    """Rope-lashed fabric with separate bent panels and a scalloped valance at the hem."""
    def p(i,t):
        u=i/6
        return (x+(u-.5)*w,y-t*d,z-fall*t-.038*sin(pi*t)-.031*sin(pi*u)*t+.008*cos(i*pi)*t)
    for i in range(6):
        top=[p(i,0),p(i+1,0),p(i+1,.5),p(i,.5)]
        lip=[p(i,.5),p(i+1,.5),p(i+1,1),p(i,1)]
        for patch in (top,lip):
            g.rings([patch,[(a,b,c-.011) for a,b,c in patch]],mat)
        a,b=p(i,1),p(i+1,1)
        g.front([(a[0],a[2]),(b[0],b[2]),(b[0],b[2]-.036),
                 ((a[0]+b[0])/2,(a[2]+b[2])/2-.056),(a[0],a[2]-.036)],y-d,.010,mat)
    for s in (-1,1):
        g.stick((x+s*(w/2-.012),y,z-.075),(x+s*(w/2-.012),y-d,z-fall-.021),.025,'sap')


def yard_cottage(g):
    yard_stonework(g,0,.09,.08,1.40,.91,.18)
    yard_frame(g,0,.09,.255,1.37,.88,.49)
    yard_roof(g,0,.09,.755,1.20,1.58,.54,'thatch',True)
    yard_chimney(g,-.603,.27,.27,1.15)
    doorway(g,.115,-.379,.14,.242,.46)
    yard_canvas(g,.115,-.37,.696,.379,.169,.046)
    for x in (-.50,.520):
        yard_lights(g,x,-.364,.456,.141,.160)
    log_stack(g,-.467,-.487)
    g.box(-.464,-.489,.337,.422,.305,.039,'oak')
    for k in range(3):
        clipped(g,.115+.018*sin(k*3),-.598-k*.07,.081,.295+k*.034,.11,.046-.009*k,'stone',.021)
    side=Joinery()
    yard_lights(side,0,0,.401,.148,.175)
    place(g,side,.697,.143,0,pi/2)


def yard_townhouse(g):
    yard_stonework(g,-.043,.075,.08,1.07,1.00,.596,4)
    jetty(g,-.043,.075,.685,1.206,1.102)
    yard_frame(g,-.043,.075,.704,1.188,1.105,.53)
    yard_roof(g,-.043,.075,1.237,1.262,1.376,.484,'red',True)
    # The left upper cross-gable projects over the porch. A small dormer balances it.
    for x,face,w,depth,base,rise in ((-.277,-.566,.652,.62,1.257,.443),(.328,-.408,.265,.30,1.432,.161)):
        h=.315 if w>.3 else .132
        g.box(x,face+depth/2,base-h,w*.88,depth,h,'plaster')
        for sign in (-1,1):
            g.box(x+sign*w*.400,face,base-h,.033,.051,h,'wood')
        g.box(x,face,base-h,w*.91,.061,.047,'oak')
        yard_roof(g,x,face+depth/2-.019,base,w,depth+.085,rise,'red')
        yard_lights(g,x,face-.018,base-h+.036,w*.43,h*.72)
    doorway(g,-.266,-.440,.137,.273,.423)
    for x in (-.456,-.081):
        g.stick((x,-.678,.098),(x,-.678,.532),.040,'oak')
    yard_roof(g,-.268,-.516,.522,.485,.403,.169,'red',wall=None)
    yard_lights(g,.259,-.44,.267,.204,.235)
    rear=Joinery()
    for x in (-.325,.325):
        yard_lights(rear,x,0,.854,.151,.255)
    place(g,rear,-.04,.63,0,pi)
    yard_chimney(g,-.525,.249,1.254,.569)
    awning=Joinery()
    yard_canvas(awning,0,0,.767,.687,.236,.139,'linen')
    for x in (-.322,.322):
        awning.stick((x,-.221,.083),(x,-.221,.627),.036,'wood')
    place(g,awning,.567,.075,0,pi/2)
    barrel(g,.316,-.557,.082,.083,.195)
    fence(g,(-.748,-.707),(-.521,-.707),count=2,height=.20)
    g.stick((-.475,-.50,1.204),(-.780,-.557,1.204),.034,'iron')
    crest_banner(g,-.707,-.559,1.171,.156,.292)


def yard_lumber(g):
    yard_stonework(g,-.460,.103,.08,.597,.895,.589,4)
    yard_roof(g,-.462,.087,.674,.731,1.074,.367,'wood')
    yard_chimney(g,-.638,.325,.651,.440)
    g.box(-.458,-.354,.345,.084,.025,.133,'dark')
    g.box(-.458,-.370,.346,.016,.010,.136,'wood')
    for x in (-.12,.26,.691):
        for y in (-.197,.642):
            g.box(x,y,.082,.071,.079,.550,'wood')
            for s in (-1,1):
                g.stick((x,y,.461),(x+s*.149,y,.626),.046,'oak')
    for y in (-.197,.642):
        g.box(.259,y,.602,.916,.081,.078,'oak')
    yard_roof(g,.265,.215,.661,1.038,1.062,.192,'wood',True,None)
    yard_canvas(g,.170,-.210,.649,.500,.169,.055)
    for row,count in ((0,3),(1,2),(2,1)):
        for i in range(count):
            saw_log(g,.652+(i-(count-1)/2)*.143,-.408+.019*cos(i+row),.152+row*.128,.993,.076)
    for y in (-.403,.477):
        for x in (.442,.838):
            g.stick((x,y,.088),(x,y,.530),.046,'oak')
    # Bunked sawbuck, an iron saw with triangular teeth, and pale curls below the cut.
    for x in (-.175,.206):
        for s in (-1,1):
            g.stick((x,-.438+s*.135,.083),(x,-.438-s*.112,.354),.051,'wood')
    g.stick((-.240,-.435,.282),(.281,-.435,.282),.106,'oak',n=9)
    g.stick((-.243,-.435,.282),(-.239,-.435,.282),.092,'sapwood',n=9)
    for x in (-.073,.099):
        g.stick((x,-.500,.309),(x,-.500,.487),.019,'wood')
    g.box(.013,-.5,.459,.205,.020,.022,'oak')
    g.box(.013,-.5,.323,.185,.009,.021,'metal')
    for i in range(9):
        x=-.080+i*.020
        g.front([(x,.325),(x+.016,.325),(x+.002,.313)],-.506,.010,'metal')
    for i in range(30):
        a=i*2.4
        x=.032+.26*cos(a)*(.41+(i%5)*.14); y=-.497+.15*sin(a)
        g.horizontal([(x-.013,y),(x+.017,y+.009),(x+.012,y+.020)],.085,.004,'chips')
    fence(g,(-.778,-.667),(-.314,-.667),3,.254)


def yard_mine(g):
    from random import Random
    from gen_wave3_camps import rock
    rng=Random(65)
    for x in (-.66,-.433):
        for y in (-.157,.243):
            yard_stonework(g,x,y,.081,.146,.144,.179,2)
            g.box(x,y,.235,.094,.101,.970,'wood')
            for z in (.422,1.015):
                g.box(x,y,z,.103,.113,.037,'iron')
    for y in (-.157,.243):
        g.stick((-.637,y,.286),(-.454,y,.824),.071,'oak')
    for x in (-.648,-.436):
        g.box(x,.040,1.111,.115,.553,.095,'wood')
    g.box(-.259,-.015,1.202,.897,.141,.103,'oak')
    g.stick((-.431,-.017,.745),(.003,-.017,1.207),.085,'wood')
    g.stick((.091,-.114,1.186),(.091,.072,1.186),.057,'iron',n=8)
    g.stick((-.53,-.25,.48),(-.53,.270,.48),.138,'dark',n=12)
    for k in range(8):
        y=-.135+k*.035
        g.stick((-.53,y,.48),(-.53,y+.021,.48),.158,'cord',n=10)
    g.stick((-.53,-.247,.480),(-.653,-.247,.527),.028,'iron')
    g.stick((-.653,-.25,.527),(-.653,-.321,.527),.033,'sap',n=6)
    for y in (-.085,-.015):
        g.stick((.091,y,1.126),(.091,y+.035,1.126),.123,'dark',n=12)
    g.stick((.091,-.04,1.083),(.091,-.04,.854),.014,'cord',n=6)
    for s in (-1,1):
        g.stick((.091,-.04,.854),(.091+s*.062,-.04,.773),.014,'iron')
    spun(g,.091,-.04,[(.699,.047),(.765,.069),(.784,.066)],9,['oak','iron'])
    for s in (-1,1):
        g.box(-.045+s*.214,-.558,.081,.042,.270,.147,'stone')
        g.stick((-.045+s*.2,-.458,.239),(-.045+s*.2,.297,.646),.046,'oak')
        g.stick((-.045+s*.2,.297,.085),(-.045+s*.2,.297,.648),.061,'wood')
    g.box(-.045,-.697,.081,.466,.046,.154,'lightstone')
    def sieve(x,t):
        return (-.045+x,-.458+t*.755,.233+t*.407)
    for i in range(12):
        x=(i-5.5)*.031
        g.stick(sieve(x,0),sieve(x,1),.013,'iron')
    for i in range(15):
        t=i/14
        g.stick(sieve(-.195,t),sieve(.195,t),.015,'metal')
    for i in range(34):
        x,y,z=sieve(rng.uniform(-.163,.163),rng.uniform(.11,.91))
        rock(g,rng,x,y,z,.046,.062,.035,'electrum' if i%5==0 else 'slate')
    for x in (.306,.792):
        for y in (-.368,.583):
            g.box(x,y,.085,.057,.062,.474 if y<0 else .611,'wood')
    yard_canvas(g,.553,.641,.704,.656,1.077,.168)
    for k in range(4):
        g.box(.549,.593,.112+k*.105,.559,.042,.091,'wood' if k%2 else 'oak')
    for x in (.48,.741):
        for y in (-.413,-.122):
            g.box(x,y,.085,.036,.039,.181,'dark')
        g.box(x,-.267,.096,.038,.323,.141,'oak')
    for y in (-.40,-.126):
        g.box(.612,y,.096,.272,.034,.141,'adze')
    for i in range(15):
        rock(g,rng,rng.uniform(.521,.680),rng.uniform(-.36,-.17),.207,.065,.062,.045,'slate')
    for i in range(2):
        x=.272+i*.104
        g.stick((x-.047,-.517,.089),(x+.028,-.413,.434-i*.027),.022,'sap',n=6)
        p=(x+.025,-.416,.414-i*.027)
        for s in (-1,1):
            g.stick(p,(p[0]+s*.079,p[1],p[2]-.033),.035,'iron',.006,n=5)
    barrel(g,-.739,-.381,.083,.080,.190)


def workyard(g,kind):
    dict(zip(WORKYARDS,(yard_cottage,yard_townhouse,yard_lumber,yard_mine)))[kind](g)

# End houses and work yards


# Markets and forge

from gen_guilds import panel, swept_metal, wheel
from gen_wave4_civic import bag, balance, canopy, crate, plaza
from gen_wave4_workshops import slack_tub

COMMERCE_COLORS = {
    'sandwall': ('c19d74','stone'), 'sandtrim': ('dec593','stone'), 'burntbrick': ('a76b51','stone'),
    'paprika': ('ce5437','earth'), 'saffron': ('edaa35','earth'), 'sumac': ('98494e','earth'),
    'mustard': ('d79b3e','cloth'), 'marketjade': ('619887','bronze'), 'goatskin': ('8a6549','leather'),
    'smoke': ('554d49','masonry'), 'water': ('608286','armour'),
}


def street_arch(g,x,y,z,width,depth,spring,r,rise,top,tints):
    """Open passage through a solid arcade wall; the underside carries its own stone courses."""
    wall,light,shade=tints
    band=min(.085*r/.28,(width/2-r)*.68)
    for s in (-1,1):
        edge=(width/2-r)/2
        xx=x+s*(r+edge)
        g.box(xx,y+depth/2,z,2*edge,depth,top-z,wall)
        for zz,hh,tint in ((z,.047,shade),(spring-.045,.048,light)):
            g.box(xx,y+depth/2,zz,2*edge+.020,depth+.027,hh,tint)
    for i in range(8):
        a,b=pi*i/8,pi*(i+1)/8
        l,h=x+r*cos(a),x+r*cos(b)
        low,high=spring+rise*sin(a),spring+rise*sin(b)
        span=[(l,low),(h,high),(h,top),(l,top)]
        for yy,side in ((y,-1),(y+depth,1)):
            panel(g,[(u,yy,v) for u,v in span],(0,side,0),wall)
        points=[(x+(r+outer)*cos(t),spring+(rise+outer)*sin(t)) for t,outer in
                ((a+.006,0),(b-.006,0),(b-.006,band),(a+.006,band))]
        color=shade if i%3==0 else light
        for yy,side in ((y-.012,-1),(y+depth+.012,1)):
            panel(g,[(u,yy,v) for u,v in points],(0,side,0),color)
        panel(g,[(l,y-.012,low),(h,y-.012,high),(h,y+depth+.012,high),(l,y+depth+.012,low)],
              (-cos((a+b)/2),0,-sin((a+b)/2)),color)


def painted_courses(g,x,y,z,w,h,tones,rows=5):
    """Individual external stones break up broad walls without concealing the mortar bed."""
    for row in range(rows):
        count=max(2,round(w/.18))
        cuts=sorted({0,1}|{(i+.48*(row%2))/count for i in range(count+1) if 0<(i+.48*(row%2))/count<1})
        for col,(a,b) in enumerate(zip(cuts,cuts[1:])):
            u=x+(a-.5)*w+.005; v=x+(b-.5)*w-.005
            low=z+row*h/rows+.006; top=z+(row+1)*h/rows-.006
            if v-u>.027:
                panel(g,[(u+.008,y,low),(v,y,low+.003),(v-.004,y,top),(u,y,top-.006)],
                      (0,-1,0),tones[(row*7+col*5+row*col)%len(tones)])


def market_gable(g,x,y,w,d,eave,rise):
    """White gable with jetty, tie beam, two braces and a shuttered loft."""
    for front in (y-d/2,y+d/2):
        g.front([(x-w/2,eave-.021),(x+w/2,eave-.021),(x,eave+rise)],front-.022,.044,'plaster')
        g.box(x,front,eave-.021,w+.036,.061,.056,'wood')
        g.stick((x,front,eave),(x,front,eave+rise),.056,'wood')
        for s in (-1,1):
            g.stick((x+s*w*.49,front,eave),(x,front,eave+rise+.012),.049,'oak')
            g.stick((x+s*w*.24,front,eave),(x+s*w*.06,front,eave+rise*.55),.041,'wood')
        g.box(x,front,eave+.083,w*.17,.068,rise*.43,'dark')
        g.stick((x,front,eave+.086),(x,front,eave+.082+rise*.42),.021,'oak')


def spicery(g,x,y,z,r,color):
    n=7
    rings=[[(x+rr*cos(tau*i/n),y+rr*sin(tau*i/n),zz) for i in range(n)]
           for zz,rr in ((z,r*.7),(z+.047,r),(z+.056,r),(z+r*1.04,.012))]
    faces=[(k*n+i,k*n+(i+1)%n,(k+1)*n+(i+1)%n,(k+1)*n+i) for k in range(3) for i in range(n)]
    g.solid(sum(rings,[]),faces+[tuple(range(3*n,4*n))],['oak']*n+['sap']*n+[color]*(n+1))


def feudal_market(g):
    plaza(g,0,-.07,2.61,2.50,9,9)
    masonry=('stone','lightstone','ashlar')
    for x,w,r in ((-.86,.82,.235),(0,.90,.337),(.86,.82,.235)):
        for y in (.26,1.00):
            street_arch(g,x,y,.083,w,.156,.61,r,r*.92,1.06,masonry)
    # A vaulted transverse passage, with the high merchant's loft above its centre.
    for s in (-1,1):
        arcade=Joinery()
        street_arch(arcade,0,0,.08,.83,.118,.585,.253,.248,1.06,masonry)
        place(g,arcade,s*1.245,.708,yaw=s*pi/2)
    roof=Joinery(); ridge_roof(roof,0,0,1.055,1.02,2.70,.32,'red')
    place(g,roof,0,.71,yaw=pi/2)
    g.box(0,.70,1.042,.95,.96,.425,'plaster')
    for yy in (.205,1.195):
        g.box(0,yy,1.052,1,.073,.078,'wood')
        for xx in (-.45,-.21,.21,.45):
            g.box(xx,yy,1.082,.044,.074,.394,'wood')
    market_gable(g,0,.70,.97,.98,1.46,.44)
    ridge_roof(g,0,.70,1.455,1.09,1.17,.49,'red')
    g.box(.805,.912,1.13,.135,.158,.443,'ashlar')
    clipped(g,.805,.912,1.548,.175,.197,.069,'creamstone',.015)
    for side in (-1,1):
        g.box(side*1.122,1.079,.082,.267,.16,.965,'stone')
        painted_courses(g,side*1.122,.996,.094,.258,.922,('ashlar','stone','lightstone'),7)
    shield(g,0,.145,.987,.18,.38)
    for j,(x,y,w,d,z,colors) in enumerate((
        (-.878,-.48,.82,.83,.710,('team','flax','team','flax','team')),
        (.430,-.19,.61,.71,.610,('wine','wine','wine','wine')),
        (.953,-.77,.62,.61,.576,('mustard','mustard','mustard','mustard')))):
        canopy(g,x,y,z,w,d,.156,colors)
        crate(g,x,y-.04,.090,w*.89,d*.67,.253)
        for k in range(4):
            spicery(g,x+(k%2-.5)*w*.40,y-.066+(k//2-.5)*d*.32,.331,.103-.008*j,
                    ('saffron','paprika','fern','sumac')[(k+j)%4])
    balance(g,-.685,-1.076)
    for x,y,r in ((.99,.07,.116),(-1.13,.05,.113),(-.884,.02,.094)):
        barrel(g,x,y,.089,r,r*2.12)
    # A two-wheeled barrow, its shallow bins filled with sacks, loose saffron and paprika.
    x,y=.359,-1.021
    for s in (-1,1):
        wheel(g,x+s*.218,y,.270,.181,n=10)
        g.stick((x+s*.159,y-.211,.23),(x+s*.193,y+.51,.242),.036,'oak')
    crate(g,x,y,.253,.368,.437,.146)
    spicery(g,x-.075,y-.082,.37,.080,'paprika'); bag(g,x+.071,y+.073,.364,.074,.121)
    pennant(g,-.75,.716,1.27,.34,.22)


def eastern_market(g):
    wall=('sandwall','sandtrim','burntbrick')
    plaza(g,0,-.01,1.68,1.66,8,9)
    # Both storeys wrap a genuine open-air courtyard. The portal, balcony and cupola share one axis.
    for x in (-.615,.615):
        for y in (-.48,.593):
            g.box(x,y,.083,.422,.417,.799,'sandwall')
            g.box(x,y,.55,.450,.440,.042,'burntbrick')
            g.box(x,y,.868,.45,.44,.048,'sandtrim')
            ridge_roof(g,x,y,.915,.501,.51,.109,'red')
            for sign in (-1,1):
                yy=y+sign*.212
                g.box(x,yy,.648,.066,.012,.132,'dark')
                g.box(x,yy,.645,.076,.019,.018,'sandtrim')
            painted_courses(g,x,y-.211,.106,.405,.171,('burntbrick','sandwall','sandtrim'),2)
    for s in (-1,1):
        g.box(s*.76,.055,.082,.145,.79,.631,'sandwall')
        g.box(s*.76,.055,.692,.156,.80,.041,'sandtrim')
        for j in range(6):
            g.box(s*.76,-.265+j*.129,.726,.14,.070,.062,'sandtrim')
        for yy in (-.12,.148,.398):
            g.box(s*.835,yy,.452,.012,.042,.104,'dark')
    for x in (-.54,.54):
        street_arch(g,x,-.753,.08,.502,.118,.331,.166,.156,.545,wall)
        for xx in (x-.20,x+.20):
            g.box(xx,-.713,.54,.036,.045,.281,'oak')
        g.box(x,-.707,.809,.472,.131,.042,'wood')
        tint='wine' if x<0 else 'mustard'
        g.front([(x-.103,.79),(x+.103,.79),(x+.081,.518),(x+.013,.485),(x-.092,.535)],-.793,.014,tint)
        spun(g,x,-.713,[(.309,.022),(.329,.039),(.416,.038),(.435,.048),(.481,.014)],
             6,['bronze','amber','bronze','brass'])
    street_arch(g,0,-.767,.083,.561,.260,.44,.196,.218,.760,wall)
    g.box(0,-.631,.754,.56,.295,.198,'sandwall')
    for xx in (-.139,0,.139):
        g.front([(xx-.031,.791),(xx+.031,.791),(xx+.031,.859),(xx,.890),(xx-.031,.859)],
                -.783,.014,'dark')
    for s in (-1,1):
        g.box(0,-.63+s*.145,.942,.591,.053,.051,'sandtrim')
        for j in range(6):
            g.box(-.247+j*.099,-.63+s*.144,.984,.055,.051,.055,'sandtrim')
    for xx in (-.088,.088):
        for yy in (-.69,-.57):
            g.pillar(xx,yy,.964,.018,.016,.154,'sandtrim',6)
    spun(g,0,-.63,[(1.101,.151),(1.124,.158),(1.161,.145),(1.204,.099),(1.243,.028),
                    (1.262,.014),(1.286,.004)],12,['brass','marketjade','marketjade','marketjade','brass','brass'])
    for xx in (-.3,0,.3):
        street_arch(g,xx,.410,.081,.30,.080,.353,.101,.103,.58,wall)
    g.box(0,.588,.568,.93,.32,.099,'sandwall')
    g.box(0,.757,.083,.989,.071,.672,'sandwall')
    for xx in (-.32,0,.32): g.box(xx,.795,.477,.049,.013,.114,'dark')
    for j in range(8): g.box(-.442+.126*j,.75,.745,.071,.062,.069,'sandtrim')
    canopy(g,.015,.252,.402,.493,.325,.073,('wine','wine','wine'))
    for k,(xx,yy) in enumerate(((-.49,-.826),(-.702,-.764),(.707,-.752),(.381,.186))):
        bag(g,xx,yy,.088,.068,.122,('flax','mustard','goatskin')[k%3])
    for x in (.230,.644): g.pillar(x,-.837,.084,.025,.023,.186,'wood',6)
    g.stick((.230,-.837,.218),(.644,-.837,.218),.028,'oak',n=5)
    return {'SOCKET_RALLY':(0,-.868,.09)}

def feudal_smith(g):
    x,y=-.755,.10
    plaza(g,-.03,-.12,2.54,2.19,11,10)
    g.box(x,y,.08,.96,1.69,.937,'stone')
    for face in (-.752,.951):
        dressed=Joinery()
        painted_courses(dressed,0,0,.128,.947,.705,('ashlar','stone','lightstone','mossstone'),6)
        place(g,dressed,x,face,yaw=0 if face<0 else pi)
        for off in (-.446,.446):
            g.box(x+off,face,.826,.055,.075,.193,'wood')
        g.box(x,face,.822,.969,.07,.065,'wood')
    window(g,x,-.775,.347,.277,.303)
    rear=Joinery()
    doorway(rear,0,0,.084,.355,.646)
    place(g,rear,x,.945,yaw=pi)
    market_gable(g,x,y,.964,1.72,1.006,.552)
    ridge_roof(g,x,y,1.005,1.113,1.91,.598,'red')
    # The long smithy roof spans a completely open work bay facing the anvil yard.
    g.box(.422,.875,.083,1.43,.103,.876,'stone')
    for xx in (-.255,1.089):
        for yy in (-.583,.853):
            clipped(g,xx,yy,.082,.149,.150,.154,'stone',.019)
            g.box(xx,yy,.209,.094,.105,.775,'wood')
            g.stick((xx,yy,.699),(xx+(.185 if xx<0 else -.185),yy,.941),.063,'oak')
    g.box(.419,-.579,.922,1.496,.111,.085,'wood')
    roof=Joinery(); ridge_roof(roof,0,0,1.010,1.64,1.56,.351,'red')
    place(g,roof,.428,.156,yaw=pi/2)
    x,y=.509,-.074
    clipped(g,x,y,.088,.832,.749,.223,'slate',.034)
    street_arch(g,x,y-.365,.304,.827,.263,.55,.258,.170,.843,('slate','ashlar','burntbrick'))
    g.box(x,y+.201,.304,.800,.252,.542,'dark')
    g.front([(x-.215,.317),(x+.215,.317),(x+.214,.443),(x+.106,.420),(x+.014,.491),
             (x-.071,.431),(x-.165,.472),(x-.214,.411)],y+.020,.022,'coalglow')
    for s in (-1,1): g.box(x+s*.335,y+.050,.297,.144,.386,.560,'slate')
    def rect(cx,cy,z,w,d):
        return [(cx+a*w/2,cy+b*d/2,z) for a,b in ((-1,-1),(1,-1),(1,1),(-1,1))]
    g.rings([rect(x,y,.835,.85,.742),rect(x,y,.905,.851,.742),
             rect(x+.036,y+.164,1.204,.455,.418),rect(x+.044,y+.270,1.414,.315,.319)],'slate')
    x+=.044; y+=.270
    g.box(x,y,1.402,.315,.319,.469,'burntbrick')
    for sign in (-1,1):
        bricks=Joinery()
        painted_courses(bricks,0,0,1.407,.315,.446,('smoke','burntbrick','tile','burntbrick'),6)
        place(g,bricks,x,y+sign*.161,yaw=0 if sign<0 else pi)
        g.box(x,y+sign*.151,1.862,.375,.071,.068,'smoke')
        g.box(x+sign*.154,y,1.862,.067,.243,.068,'smoke')
    g.box(x,y,1.859,.24,.24,.009,'dark')
    # Peaked hot cores sit behind the voussoirs; ash beds and cooling clinker fringe the lip.
    for i in range(17):
        xx=.503+(i%6-2.5)*.077+.014*sin(i*7); yy=-.358+(i//6)*.065+.011*cos(i)
        zz=.304+.009*cos(i*3); r=.042+.012*(i%3)
        spun(g,xx,yy,[(zz,r*.79),(zz+.035,r),(zz+.059+.016*(i%3),r*.42)],5,
             ['coalglow','firegold' if i%3==0 else 'coalglow'],i*.4)
    g.pillar(.022,-.741,.085,.188,.159,.241,'oak',8)
    swept_metal(g,.037,-.741,.326,.97)
    slack_tub(g,.824,-.781)
    for j in range(8):
        xx=.330+(j%4)*.133+.046*(j//4); zz=.159+(j//4)*.115
        g.stick((xx,.938,zz),(xx,1.103+.021*cos(j),zz),.134,'oak' if j%3 else 'sap',n=7)
    g.box(1.069,.006,.565,.098,.811,.057,'oak')
    for j in range(5):
        yy=-.078+j*.13
        g.stick((1.067,yy,.181),(1.068,yy+.032,.820),.025,'iron',n=5)
        g.stick((1.067,yy-.042,.629),(1.068,yy+.099,.629),.025,'brass')
        g.stick((1.069,yy+.034,.816),(1.070,yy+.036,.863),.040,'metal',.006,n=4)
    g.stick((1.075,-.589,.984),(1.324,-.83,.984),.036,'iron')
    sign=Joinery(); shield(sign,0,0,.545,.252,.396)
    place(g,sign,1.215,-.751,yaw=pi*.24)
    return {'SOCKET_FIRE_01':(.51,-.29,.42)}


def commerce(g,kind):
    if kind=='neutral_market':
        return eastern_market(g)
    if kind=='blacksmith_west_europe_feudal':
        return feudal_smith(g)
    feudal_market(g)

# End markets and forge


WORKYARDS = ('house_west_europe_dark','house_west_europe_feudal','lumber_camp_dark','mining_camp_dark')
COMMERCE = ('market_west_europe_feudal','neutral_market','blacksmith_west_europe_feudal')
CIVIC = ('guild_hall','university_west_europe_castle','monastery_west_europe_castle')
BUILDINGS = WORKYARDS + ('mill_dark','granary') + COMMERCE + CIVIC


def build(output, kind):
    reset_scene()
    tiles = 2 if kind in WORKYARDS+('mill_dark','granary','neutral_market') else 3
    body = Joinery()
    craft.verge(body,tiles,kind)
    sockets = {}
    if kind in WORKYARDS:
        workyard(body,kind)
    elif kind in COMMERCE:
        sockets=commerce(body,kind) or {}
    elif kind in CIVIC:
        sockets=craft.civic(body,kind) or {}
    elif kind=='mill_dark':
        windmill(body)
    else:
        craft.granary(body)
    extra=globals().get('WORKYARD_COLORS',{})|globals().get('COMMERCE_COLORS',{})|getattr(craft,'CIVIC_COLORS',{})
    craft.finish_building(body,kind,extra)
    for name,point in sockets.items():
        add_socket(name,point)
    if kind=='mill_dark':
        turning_sails()
    export_glb(str(output/(kind+'.glb')),export_tangents=True,export_vertex_color='ACTIVE')


if __name__=='__main__':
    destination,only=generator_args()
    for kind in selected_assets(BUILDINGS,only,key=str):
        build(destination,kind)
