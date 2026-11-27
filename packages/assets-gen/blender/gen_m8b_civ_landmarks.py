"""Eight civilization landmarks sculpted from their M9D four-view concept sheets."""
from math import cos, pi, sin, tau
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from mathutils import Vector
from building_craft import Joinery, doorway
from civ6_details import archrow, banner, face, front_disc, stair
from gen_courts import tube
from generator_cli import generator_args
from landmark6_carving import cloth, turn
from m9d_landmark_helpers import export_landmarks
from royal_masonry import clipped, opening, place, spun


def build(directory, only=None):
    recipes = [(chapter_house,3,'silt'), (ovoo_pasture,2,'verge'), (imperial_academy,3,'paving'),
               (caravanserai_palace,3,'sand'), (mead_hall,3,'verge'), (aqueduct_cistern,2,'silt'),
               (sun_pyramid,3,'verge'), (steam_foundry,3,'silt')]
    export_landmarks(directory, only, recipes)


def chapter_house(g):
    from gen_guilds import gable, rose_window, side_window, slate_nave_roof
    from landmark6_carving import arch_rib, finial, hoop
    x, front, rear, eave = -.51, -1.09, 1.11, 1.38
    clipped(g,x,.01,.073,1.50,2.28,.13,'mossstone')
    clipped(g,x,.01,.195,1.36,2.20,eave-.195,'creamstone')
    gable(g,x,.01,eave,1.36,2.20,.75,'creamstone')
    slate_nave_roof(g,x,.01,eave,1.47,2.27,.79)
    # The two masonry gables stand proud of the roof, with dressed coping and ridge crosses.
    for y in (front-.055,rear+.045):
        g.front([(x-.67,1.31),(x+.67,1.31),(x,2.26)],y,.065,'limestone')
        for side in (-1,1):
            g.stick((x+side*.72,y,1.35),(x,y,2.28),.056,'creamstone',n=5)
        g.stick((x,y,2.23),(x,y,2.40),.020,'brass',n=5)
        g.stick((x-.050,y,2.35),(x+.050,y,2.35),.017,'brass',n=5)
    for side in (-1,1):
        for y in (front,-.39,.35,rear):
            xx = x+side*.68
            g.box(xx,y,.10,.184,.17,.24,'mossstone')
            g.rings([[(xx+side*u,y+v,z) for u,v in ((-.054,-.074),(ext,-.074),(ext,.074),(-.054,.074))]
                     for ext,z in ((.112,.26),(.112,.55),(.068,.62),(.060,1.08),(.014,1.23),(.014,1.48))],'limestone')
            finial(g,xx,y,1.46,.245,.076)
        for y in (-.74,-.035,.71):
            window=Joinery()
            side_window(window,0,0,0,.248,.66)
            place(g,window,x+side*.676,y,.52,0 if side>0 else pi)
        # Long swallowtail standards with raised salt-gold crosses flank the portal.
        bx=x+side*.495
        cloth(g,bx,front-.061,.37,.190,.478,False)
        g.box(bx,front-.119,.534,.027,.012,.234,'brass')
        g.box(bx,front-.119,.653,.117,.012,.029,'brass')
    doorway(g,x,front-.083,.178,.44,.69)
    for size in range(3):
        arch_rib(g,x,front-.125+.025*size,.182,.57-.047*size,.83-.042*size,thick=.040,depth=.050)
    stair(g,x,-1.41,.078,.70,4,.070,.026)
    rose_y=front-.096
    rose_window(g,x,rose_y,1.48,.361)
    for radius,wire,tag in ((.247,.018,'brass'),(.390,.022,'creamstone'),(.423,.014,'limestone')):
        hoop(g,(x,rose_y-.045,1.48),(1,0,0),(0,0,1),radius,wire,tag,32)
    for i in range(8):
        a=(i+.5)*tau/8
        cx,cz=x+.235*cos(a),1.48+.235*sin(a)
        hoop(g,(cx,rose_y-.055,cz),(1,0,0),(0,0,1),.067,.012,'brass',10)
        g.stick((x+.093*cos(a),rose_y-.061,1.48+.093*sin(a)),(cx,rose_y-.061,cz),.013,'brass',n=4)
    # The rear elevation has a three-light pointed window; the roof lantern is open all round.
    for j in (-1,0,1):
        window=Joinery()
        side_window(window,0,0,0,.235,.77-.13*abs(j))
        place(g,window,x+j*.227,rear,.47,pi/2)
    for dx in (-.44,.44):
        finial(g,x+dx,rear+.025,1.52,.23,.071)
    rose_window(g,x,front-.129,1.966,.083)
    rear_rose=Joinery()
    rose_window(rear_rose,0,0,0,.163)
    place(g,rear_rose,x,rear+.132,1.57,pi)
    ly=.34
    spun(g,x,ly,[(2.04,.168),(2.18,.16),(2.22,.181)],8,['roof_blue','brass'])
    for j in range(8):
        a=j*tau/8+pi/8
        g.stick((x+.128*cos(a),ly+.128*sin(a),2.19),(x+.128*cos(a),ly+.128*sin(a),2.44),.033,'oak',n=5)
    spun(g,x,ly,[(2.42,.155),(2.46,.190),(2.51,.151),(2.71,.080),(2.96,.012)],8,
         ['wood','blue_lip','roof_blue','blue_lip'])
    g.stick((x,ly,2.93),(x,ly,3.06),.018,'brass',n=4)
    g.stick((x-.039,ly,3.025),(x+.039,ly,3.025),.015,'brass',n=4)
    # A separate three-bay cloister opens towards the forecourt, with timber stall fronts.
    wx, wy = .751, -.03
    clipped(g,wx,wy,.074,1.29,1.71,.079,'mossstone')
    archrow(g,wx,wy-.78,.15,3,.394,.58,.13)
    archrow(g,wx+.572,wy,.15,3,.493,.58,.13,side=True)
    g.box(wx,wy+.745,.145,1.18,.10,.725,'ashlar')
    local=Joinery()
    gable(local,0,0,.97,1.60,1.25,.30,'ashlar')
    slate_nave_roof(local,0,0,.97,1.71,1.34,.33)
    place(g,local,wx,wy,0,pi/2)
    for j in (-1,0,1):
        bx=wx+j*.394
        for k in range(5):
            g.box(bx+(k-2)*.058,wy-.72,.155,.051,.039,.23+.027*cos(k),'oak')
        g.box(bx,wy-.748,.333,.345,.041,.039,'wood')
    for j in range(4):
        g.box(wx+(j-1.5)*.394,wy-.78,.91,.10,.14,.14,'limestone')


def ovoo_pasture(g):
    from gen_steppe import wool_tent
    from gen_wave5_eastern import feather_grass
    cx, cy = -.19, .035
    wool_tent(g,.48,.32,.355)
    # Broad rubble at the foot grades into flat, overlapping slabs at the summit.
    for level,(n,r,z) in enumerate(((12,.32,.08),(10,.27,.22),(9,.23,.345),(8,.18,.47),
                                    (7,.14,.58),(6,.103,.69),(4,.060,.785))):
        for i in range(n):
            a=tau*i/n+level*1.84
            phase=i*2.39+.73*level
            x=cx+r*cos(a)+.023*sin(level)
            y=cy+.86*r*sin(a)
            w=(.145-.009*level)*(1+.14*sin(phase))
            rim=[(x+w*cos(t)*(.98+.14*sin(j*4+phase)),
                  y+w*.83*sin(t)*(1+.15*cos(j*3-phase)),.019*sin(2*t+phase))
                 for j,t in enumerate(a+k*tau/7 for k in range(7))]
            g.rings([[(x+(px-x)*s,y+(py-y)*s,z+h+pz) for px,py,pz in rim]
                     for s,h in ((.79,0),(1,.056),(.85,.123-level*.004),(.56,.154-level*.006))],
                    ('mossstone','stone','ashlar','slate','lightstone')[(i*3+level)%5])
    # Silk khatags hug the mound, dip over each stone ledge, and show on the reverse.
    for k,(radius,z) in enumerate(((.398,.29),(.264,.54),(.167,.73))):
        pts=[]
        for j in range(29):
            a=tau*j/28; r=radius+.011*cos(3*a+k)
            top=z+.028*cos(3*a+k)
            pts.extend([(cx+r*cos(a),cy+r*.87*sin(a),top),
                        (cx+(r+.012)*cos(a),cy+(r+.012)*.87*sin(a),top-.036)])
        for j in range(28):
            face(g,pts[j*2:j*2+2]+[pts[j*2+3],pts[j*2+2]],'team',(cos(tau*j/28),sin(tau*j/28),0))
    g.stick((cx,cy,.75),(cx,cy,1.43),.042,'mahogany',.029,n=7)
    for k in range(9):
        a=k*tau/9
        rings=[[(cx+dx+r*cos(b),cy+dy+r*.70*sin(b),z+.009*cos(b))
                for b in (a+j*tau/6 for j in range(6))]
               for z,dx,dy,r in ((1.38,.023*cos(a),.022*sin(a),.019),
                                  (1.27,.048*cos(a)+.027,.040*sin(a),.035),
                                  (1.16,.065*cos(a)+.068,.048*sin(a),.021),
                                  (1.055+.026*sin(a),.084*cos(a)+.114,.052*sin(a),.001))]
        g.rings(rings,('hide','bone','dark','felt')[k%4])
    spun(g,cx,cy,[(1.335,.07),(1.37,.069),(1.405,.043),(1.426,.027)],8,['brass','satin_gilt','brass'])
    for s in (-1,0,1):
        tube(g,[(cx,cy,1.403),(cx+s*.06,cy,1.47),(cx+s*.074,cy,1.53-.025*abs(s))],.013,'brass',5)
        g.pillar(cx+s*.074,cy,1.53-.025*abs(s),.022,.002,.045,'satin_gilt',5)
    for k in range(2):
        path=[(cx+.03+j*.06,cy+.032*sin(j+k),1.347-k*.048-.024*j+.024*sin(j*2+k)) for j in range(6)]
        for j,(p,q) in enumerate(zip(path,path[1:])):
            face(g,[p,q,(q[0],q[1],q[2]-.043+.008*j),(p[0],p[1],p[2]-.045+.008*j)],'team',(0,-1,.2))
    dyes=('team','madder','saffron','cyan','bone')
    fence=[(.84*cos(a),-.01+.78*sin(a)) for a in (-1.24+i*(tau-.68)/18 for i in range(19))]
    for j,(x,y) in enumerate(fence):
        g.stick((x,y,.075),(x,y,.37+.026*sin(j)),.061,'oak',.051,n=7)
        if j:
            for z in (.16,.25,.33):
                g.stick((*fence[j-1],z),(x,y,z+.009*sin(j)),.051,'wood' if j%3 else 'sap',n=6)
    for k,j in enumerate((0,5,12,18)):
        x,y=fence[j]
        def line(t):
            return Vector((cx+(x-cx)*t,cy+(y-cy)*t,1.115+(.55-1.115)*t-.098*sin(pi*t)))
        g.stick((x,y,.31),(x,y,.60),.036,'oak',.026,n=6)
        tube(g,[line(i/7) for i in range(8)],.008,'cord',4)
        for i in range(7):
            p,q=line(.03+i*.137),line(.142+i*.137)
            fold=(p+q)*.5+Vector((.020,-.014,.004))
            hem=Vector((.026,.014,-.10-.018*sin(i+k)))
            for left,right in ((p,fold),(fold,q)):
                face(g,[left,right,right+hem,left+hem],dyes[(i+k)%5],(y-cy,cx-x,.35))
        if j in (0,18):
            banner(g,x,y-.008,.44,.168,.24)
    banner(g,cx,cy-.392,.627,.260,.254)
    for j in range(9):
        x,y=fence[2*j]
        feather_grass(g,x*.83,y*.86,.9*j)


def imperial_academy(g):
    from gen_courts import lantern
    from landmark6_carving import hoop
    cy=.06
    corners=[Vector((cos((i+.5)*tau/8),sin((i+.5)*tau/8),0)) for i in range(8)]
    def at(v,r,z):
        return (v.x*r,cy+v.y*r,z)
    # White terrace with an open parapet; the approach rises between two carved cheeks.
    spun(g,0,cy,[(.075,1.25),(.13,1.28),(.17,1.23),(.40,1.20),(.43,1.26),(.47,1.26)],
         8,['stone','creamstone','ashlar','creamstone','lightstone'],pi/8)
    stair(g,0,-1.41,.075,.63,8,.072,.049)
    for i,v in enumerate(corners):
        w=corners[(i+1)%8]
        if i!=5:
            for z,d in ((.515,.040),(.65,.040)):
                g.stick(at(v,1.215,z),at(w,1.215,z),d,'lightstone')
            for t in (.26,.5,.74):
                p=v.lerp(w,t)
                g.stick(at(p,1.215,.515),at(p,1.215,.65),.035,'creamstone')
        spun(g,*at(v,1.215,0)[:2],[(.466,.048),(.646,.037),(.673,.046),(.716,.013)],6,
             ['lightstone','creamstone','lightstone'])
    for s in (-1,1):
        x=s*.35
        g.stick((x,-1.40,.18),(x,-.88,.57),.056,'lightstone')
        for j in (0,3,7):
            g.pillar(x,-1.38+j*.072,.09+j*.049,.034,.030,.111,'lightstone',6)
        banner(g,s*.63,-1.11,.76,.268,.49)
    # Both levels have clear sightlines through lacquered columns to a round sky altar.
    spun(g,0,cy,[(.47,.34),(.51,.36),(.54,.31),(.71,.30),(.74,.35),(.76,.31)],12,
         ['ashlar','brass','bronze','satin_gilt','bronze'])
    for tier,(base,r,eave,rise) in enumerate(((.47,.81,1.27,.35),(1.59,.49,1.89,.24))):
        for i,v in enumerate(corners):
            w=corners[(i+1)%8]; x,y,_=at(v,r,0)
            spun(g,x,y,[(base,.072),(base+.047,.077),(base+.072,.056),(eave-.095,.051),(eave-.062,.067)],
                 8,['stone','satin_gilt','cinnabar','brass'])
            g.stick(at(v,r,eave-.034),at(w,r,eave-.034),.076,'lacquer')
            for dv in (v,Vector((-v.y,v.x,0))):
                g.stick((x-.092*dv.x,y-.092*dv.y,eave-.017),(x+.092*dv.x,y+.092*dv.y,eave-.017),.055,'satin_gilt')
            # The scalloped tile lip is thickest at the upturned corner.
            def tile(t,h):
                xy=v.lerp(w,t); swell=(2*t-1)**4
                return Vector(at(xy,r*(1.52-.79*h),eave+.025+rise*h*h+.16*swell*(1-h)**2))
            for j in range(6):
                l,u=j/6,(j+1)/6
                for h,k in ((0,.37),(.37,.71),(.71,1)):
                    face(g,[tile(l,h),tile(u,h),tile(u,k),tile(l,k)],
                         ('jade','celadon','jade','celadon','jade','cyan')[j],(0,0,1))
                p,q=tile(l,0),tile(u,0)
                drop=Vector((0,0,.041))
                face(g,[p,q,q-drop,p-drop],'satin_gilt',v+w)
                if j%2==0:
                    tube(g,[tile(l,h) for h in (0,.37,.71,1)],.012 if j else .021,'gilt' if not j else 'cyan',4)
            # The cast corner shoe leaves the roofline as a small hooked finial.
            tip=tile(0,0)
            elbow=tip+v*.045+Vector((0,0,.054))
            g.stick(tip,elbow,.038,'satin_gilt',.025)
            g.stick(elbow,tip+v*.075+Vector((0,0,.124)),.025,'satin_gilt',.006)
            if i%2==0:
                start=len(g.materials)
                lx,ly,lz=at(v,r*1.48,eave+.145)
                lantern(g,lx,ly,lz,.61 if tier else .87)
                g.materials[start:]=['lamp_silk' if m=='cinnabar' else m for m in g.materials[start:]]
        spun(g,0,cy,[(eave+rise+.003,r*.79),(eave+rise+.039,r*.81)],8,['brass'],pi/8)
    # Broad graduated meridian and thinner tilted ecliptic cross in front of the polar axis.
    z,r=2.68,.573
    c=Vector((0,cy,z)); axis=Vector((.301,.272,.914)).normalized()
    u=Vector((.88,.475,0)).normalized(); v=Vector((0,0,1))
    for a,b,rad,wire,m in ((u,v,r,.032,'satin_gilt'),((1,0,0),(0,.94,.342),r*.96,.024,'bronze'),
                           ((-.50,.866,0),(.47,.27,.84),r*.90,.023,'brass'),((1,0,0),(0,.41,.912),r*.78,.021,'satin_gilt')):
        hoop(g,c,a,b,rad,wire,m,28)
    for j in range(20):
        a=tau*j/20
        p=c+(u*cos(a)+v*sin(a))*r
        g.stick(p-.020*(u*cos(a)+v*sin(a)),p+.020*(u*cos(a)+v*sin(a)),.011,'bronze',n=4)
    g.stick(c-axis*r*1.14,c+axis*r*1.19,.040,'satin_gilt',n=7)
    spun(g,0,cy,[(z-.104,.026),(z-.047,.097),(z+.041,.103),(z+.098,.030)],12,['brass','bronze','satin_gilt'])
    for s in (-1,1):
        pts=[(s*x,cy+h,z+k) for x,h,k in ((.19,0,-.51),(.33,0,-.48),(.43,0,-.37),(.40,0,-.30),(.48,0,-.23),(.56,0,-.25))]
        tube(g,pts,.032,'satin_gilt',6)
        g.stick(pts[-2],(s*.46,cy,z-.174),.047,'brass',.004,n=5)


def caravanserai_palace(g):
    from gen_courts import awning, bulb, vase
    def bay(x,y,z,w,h,a=0,blind=False):
        # The pointed horseshoe retreats behind its imposts before rising to the apex.
        part=Joinery()
        arc=[(-.47,.10),(-.47,.41),(-.50,.53),(-.48,.64),(-.39,.74),(-.22,.85),(0,.98),
             (.22,.85),(.39,.74),(.48,.64),(.50,.53),(.47,.41),(.47,.10)]
        if blind:
            part.front([(u*w,v*h) for u,v in arc],.022,.016,'coffee')
            for i in range(-2,3):
                hh=h*(.68-.075*abs(i))
                part.box(i*w*.138,-.001,h*.12,.012,.019,hh,'oak')
            for v in (.29,.51,.72):
                part.box(0,-.002,v*h,w*(.84 if v<.7 else .65),.019,.014,'brass')
        for j,((u,v),(b,c)) in enumerate(zip(arc,arc[1:])):
            q=[(u*w,v*h),(b*w,c*h),(b*(w+.106),c*(h+.055)),(u*(w+.106),v*(h+.055))]
            # Adjacent stones share their radial cuts; only the faces and the intrados show.
            fg=[(p,-.043,t) for p,t in q]
            bg=[(p,.049,t) for p,t in q]
            pigment='sand_light' if j%3 else 'terrace'
            face(part,fg,pigment,(0,-1,0))
            if not blind: face(part,bg,pigment,(0,1,0))
            face(part,[fg[0],fg[1],bg[1],bg[0]],pigment,(-u-b,0,-.25))
            if 1<=j<=10:
                a0,a1=q[3],q[2]
                face(part,[(a0[0],0,a0[1]),(a1[0],0,a1[1]),(a1[0],0,h+.078),(a0[0],0,h+.078)],'adobe',(0,-1,0))
        for s in (-1,1):
            part.box(s*w*.50,0,0,.116,.14,h*.45,'sand_light')
            part.box(s*w*.50,0,h*.39,.14,.16,.05,'terrace')
        place(g,part,x,y,z,a)
    clipped(g,0,.01,.072,2.78,2.76,.056,'sand_light')
    # A broad tiled rug directs the eye from the entrance to the fountain and the iwan.
    g.box(0,-.27,.129,1.61,1.80,.018,'glaze')
    g.box(0,-.27,.146,1.50,1.69,.010,'terrace')
    for i in range(3):
        for j in range(4):
            xx,yy=(i-1)*.44,-.88+j*.394
            for k in range(8):
                a=k*pi/4
                pts=[(xx+r*cos(a+b),yy+r*sin(a+b),.158)
                     for r,b in ((0,0),(.087,-pi/8),(.184,0),(.087,pi/8))]
                face(g,pts,'cyan' if k%2 else 'enamel',(0,0,1))
    for side in (-1,1):
        x=side*1.083
        for j in range(4):
            y=-.98+j*.53
            bay(side*.884,y,.13,.47,.685,-side*pi/2)
        clipped(g,x,-.23,.84,.49,2.14,.087,'sand_light')
        g.box(x,-.23,.923,.487,2.11,.029,'glaze')
        g.box(x,-.23,.947,.475,2.10,.035,'sand_light')
        g.box(side*1.292,-.23,.968,.065,2.10,.054,'terrace')
        for j in range(13):
            g.box(side*1.293,-1.22+j*.16,1.019,.078,.083,.054,'terrace')
        bay(x,-1.235,.13,.39,.68)
        bay(side*.91,.33,.13,.62,.94)
        clipped(g,side*.94,.865,1.11,.78,1.12,.088,'sand_light')
        bay(side*.97,.68,1.193,.44,.32,blind=True)
        g.box(side*.95,1.31,1.169,.70,.09,.39,'adobe')
        g.box(side*1.254,1.015,1.169,.092,.63,.39,'adobe')
        g.box(side*.635,1.015,1.169,.086,.63,.39,'adobe')
        clipped(g,side*.94,1.04,1.54,.71,.72,.050,'terrace')
        awning(g,x,-.90,.87,.535,.43,.174,['team','saffron','team','ivory','team'])
        silk=Joinery()
        awning(silk,0,0,.86,.79,.19,.15,['team','ivory','team','saffron','team'])
        place(g,silk,side*1.24,-.21,0,side*pi/2)
        for j in range(3):
            vase(g,side*(.83+.105*j),-1.18+.082*(j%2),.129,.066+.016*(j%2),.23+.021*j,'tile' if j==1 else 'ochre')
        banner(g,x+side*.218,-1.272,.84,.131,.34)
    # Shadow behind the deep central arch, flanked by carved turquoise pilasters.
    bay(0,.34,.13,.84,1.30)
    g.box(0,1.185,.13,1.07,.17,1.40,'adobe')
    bay(0,1.087,.15,.56,.94,blind=True)
    for x in (-.54,.54):
        g.box(x,.755,.13,.16,.99,1.37,'adobe')
        g.box(x,.254,.16,.132,.043,1.30,'glaze')
        banner(g,x,.210,1.39,.13,.33)
    for side in (-1,1):
        panel=[(.44*side,.79),(.44*side,1.49),(.025*side,1.49),(.29*side,1.26),(.403*side,1.03)]
        face(g,[(u,.281,v) for u,v in panel],'glaze',(0,-1,0))
        for j in range(4):
            xx=side*(.389-.071*j); zz=1.12+.091*j
            face(g,[(xx-.022,.274,zz),(xx,.274,zz+.036),(xx+.022,.274,zz),(xx,.274,zz-.036)],'satin_gilt',(0,-1,0))
    clipped(g,0,.81,1.50,1.31,1.18,.084,'glaze')
    clipped(g,0,.81,1.578,1.35,1.215,.042,'sand_light')
    for j in range(13):
        x=(j-6)*.089
        g.front([(x-.038,1.541),(x,1.567),(x+.038,1.541),(x,1.515)],.208,.009,'brass')
    spun(g,0,.81,[(1.614,.458),(1.68,.496),(1.78,.49),(1.804,.511)],16,['sand_light','enamel','brass'])
    start=len(g.materials)
    bulb(g,0,.81,1.797,.593,.582)
    g.materials[start:]=['satin_gilt' if tag in ('glaze','ocean','enamel') else tag for tag in g.materials[start:]]
    for x in (-.9,0,.9):
        back=Joinery()
        back.box(0,.036,.13,.75,.094,1.02,'adobe')
        place(g,back,x,1.287,0,pi)
        bay(x,1.309,.29,.39,.66,pi,True)
    # Eight-lobed pool lined with turquoise glaze and a gold-tipped, two-tier fountain.
    star=[(.337 if i%2==0 else .237) for i in range(16)]
    g.rings([[(r*s*cos(i*pi/8),-.30+r*s*sin(i*pi/8),z) for i,r in enumerate(star)]
             for z,s in ((.166,1),(.268,1),(.275,.84),(.207,.81))],'sand_light')
    g.horizontal([(.836*r*cos(i*pi/8),-.30+.836*r*sin(i*pi/8)) for i,r in enumerate(star)],.251,.006,'water')
    spun(g,0,-.30,[(.25,.077),(.31,.045),(.355,.126),(.373,.108),(.413,.032),(.452,.065),(.472,.021)],10,
         ['brass','terrace','glaze','brass','satin_gilt','brass'])
    # The date palm sits behind the western parapet, where its fan breaks the low roofline.
    px,py=-1.103,.908
    tube(g,[(px-.11,py,.13),(px-.09,py,.66),(px,py,1.15),(px+.075,py,1.67)],.047,'oak',7)
    for j in range(11):
        a=j*2.40
        frond=Vector((cos(a),sin(a),0)); side=Vector((-sin(a),cos(a),0))
        crown=Vector((px+.075,py,1.67))
        for k in range(6):
            t=(k+.5)/6
            base=crown+frond*.43*t+Vector((0,0,.13*sin(pi*t)-.12*t*t))
            for sg in (-1,1):
                tip=base+frond*.10+side*sg*.114*sin(pi*t)+Vector((0,0,-.054*t))
                face(g,[base-frond*.021,base+frond*.049,tip], 'leaf_lit' if j%3 else 'leaf',(0,0,1))
    for side in (-1,1):
        for j,tint in enumerate(('saffron','wine','team','ivory')):
            x=side*(.94+.065*j)
            g.stick((x,-1.21,.143),(x,-1.19,.41),.069,tint,n=7)


def mead_hall(g):
    from gen_new_civs import dragon
    from gen_wave5_highlands import fire
    # The shingled planes sag amidships and sweep up into the carved prows.
    for s in (-1,1):
        def skin(t,u,h=0):
            bow=abs(2*u-1)**2.7
            return (s*1.10*t*(1+.035*(1-bow)),.06+(u-.5)*2.30,
                    .74+.89*(1-t)**1.20+bow*(.44-.315*t)+h)
        for i in range(12):
            a,b=i/12,(i+1)/12
            for j in range(5):
                t,v=j/5,(j+1)/5
                face(g,[skin(t,a,-.022),skin(t,b,-.022),skin(v,b,-.022),skin(v,a,-.022)],'tar',(s,0,-1))
            face(g,[skin(1,a,.017),skin(1,b,.017),skin(1,b,-.025),skin(1,a,-.025)],'oak',(s,0,0))
        for row in range(6):
            cuts=sorted({0,1,*[(j+(row%2)*.5)/11 for j in range(12) if 0<(j+(row%2)*.5)/11<1]})
            for j,(a,b) in enumerate(zip(cuts,cuts[1:])):
                t,v=row/6,(row+1)/6
                a+=.0006; b-=.0006
                toe=min(1,v+.015)
                lo=[skin(v,a,.035),skin(toe,a*.55+b*.45,.035),skin(v,b,.035)]
                ink=('shake','shake','shake_lit','shake','shake_dark')[(s+j*7+row*3)%5]
                face(g,[skin(t,a,.009),skin(t,b,.009),*reversed(lo)],ink,(s,0,1))
                face(g,[*lo,(lo[-1][0],lo[-1][1],lo[-1][2]-.029),(lo[0][0],lo[0][1],lo[0][2]-.029)],ink,(s,0,.25))
        for u in (0,1):
            tube(g,[skin(i/6,u,.042) for i in range(7)],.040,'carving',5)
    tube(g,[skin(0,i/15,.045) for i in range(16)],.055,'oak',7)
    clipped(g,0,.06,.075,1.47,2.13,.11,'mossstone')
    g.box(0,.06,.18,1.36,2.06,.61,'tar')
    for end in (-1,1):
        y = .06+end*1.038
        g.front([(-.70,.72),(.70,.72),(0,1.96)],y-.028,.056,'pinewood')
        for j in range(-6,7):
            x=j*.10
            g.box(x,y+end*.036,.18,.094,.041,1.72-1.35*abs(x),'oak' if j%3 else 'wood')
        for s in (-1,1):
            edge=[(s*x,y+end*.074,z) for x,z in ((1.08,.82),(.77,1.06),(.46,1.40),(.20,1.76),(0,2.06))]
            tube(g,edge,.052,'carving',6)
            for hand in (-1,1):
                weave=[(s*(1-u)*.86,y+end*.106,1.002+.60*u+.36*u*u+.028*hand*sin(4*pi*u))
                       for u in (i/10 for i in range(11))]
                tube(g,weave,.011,'carving' if hand>0 else 'oak',4)
        prow=Joinery()
        dragon(prow,0,0,0,1.31,end)
        # Teeth, brow, recurved horns and feathered mane cast a profile at play scale.
        for cheek in (-1,1):
            for j in range(4):
                h=.23+.042*j
                prow.stick((cheek*.047,end*.026,h),(cheek*.083,end*(-.075-.016*j),h+.08),.049,'carving',.008,n=5)
            prow.stick((cheek*.055,end*.081,.444),(cheek*.112,end*(-.083),.506),.045,'oak',.004,n=5)
            prow.stick((cheek*.047,end*.202,.387),(cheek*.049,end*.195,.335),.023,'ivory',.003,n=4)
        place(g,prow,0,y+end*.092,2.02,end*.27)
    for s in (-1,1):
        for j in range(7):
            yy=-1.02+j*.36
            xx=s*1.02
            clipped(g,xx,yy,.075,.146,.143,.116,'slate',.021)
            spun(g,xx,yy,[(.175,.059),(.23,.062),(.58,.041),(.65,.053),(.76,.058)],6,
                 ['oak','wood','carving','pinewood'])
            for dy in (-.11,.11):
                g.stick((xx,yy,.57),(xx,yy+dy,.73),.055,'carving',.039)
        for z in (.26,.70):
            g.box(s*1.02,.06,z,.095,2.24,.061,'oak')
        for j in range(6):
            yy=-.84+j*.36
            plate=Joinery()
            r=.141
            front_disc(plate,0,0,0,r,'brass',12)
            front_disc(plate,0,-.009,0,r*.92,'team' if j%2==0 else 'oxblood',12)
            plate.stick((0,-.017,0),(0,-.065,0),.084,'brass',.043,n=9)
            place(g,plate,s*1.063,yy,.428,0.5*pi*s)
        fire(g,s*.52,-1.25,.079,.122)
        banner(g,s*.46,-1.072,1.22,.203,.37)
    stair(g,0,-1.40,.076,.625,4,.081,.039)
    cloth(g,0,-1.050,.226,.43,.79)
    for s in (-1,1):
        g.box(s*.279,-1.008,.175,.083,.147,.90,'carving')
    tube(g,[(-.328,-1.063,1.032),(-.17,-1.077,1.136),(0,-1.084,1.178),
            (.17,-1.077,1.136),(.328,-1.063,1.032)],.043,'carving',6)
    tube(g,[(0,-1.041,1.18),(0,-1.074,1.58),(0,-1.078,2.01)],.036,'oak',6)


def aqueduct_cistern(g):
    # Four arcaded elevations enclose the vaulted tank. Repeated cross-section
    # gives each arch real inner reveals, with the roof basin visible from above.
    cx,cy=-.13,.02
    for side in range(4):
        yaw=side*pi/2
        arcade=Joinery()
        for level,(z,n,spring,rise) in enumerate(((.075,2,.30,.315),(.780,4,.16,.17))):
            pitch=1.42/n
            for j in range(n):
                u=(j+.5-n/2)*pitch
                r=pitch*.411
                def sector(a, inset):
                    return (u+(r+inset)*cos(a),z+spring+(rise+inset)*sin(a))
                for k in range(9):
                    a,b=k*pi/9,(k+1)*pi/9
                    p=[sector(a,0),sector(b,0),sector(b,.062),sector(a,.062)]
                    f=[(x,-.062,h) for x,h in p]; back=[(x,.062,h) for x,h in p]
                    face(arcade,f,'brick' if k%2 else 'limestone',(0,-1,0))
                    face(arcade,back,'tile' if k%2 else 'ashlar',(0,1,0))
                    face(arcade,[f[0],f[1],back[1],back[0]],'ashlar',(-cos((a+b)/2),0,-1))
                    cap=z+spring+rise+.086
                    face(arcade,[f[2],f[3],(f[3][0],-.062,cap),(f[2][0],-.062,cap)],
                         'brick' if (j+k)%4 else 'red',(0,-1,0))
            for j in range(1,n):
                x=(j-n/2)*pitch
                s=.85 if level else 1
                spun(arcade,x,0,[(z,.083*s),(z+.038,.087*s),(z+.060,.063*s),
                     (z+spring-.060,.054*s),(z+spring-.040,.079*s),(z+spring+.006,.091*s)],
                     8,['ashlar','lightstone','limestone','porphyry','brass'])
                for face_sign in (-1,1):
                    arcade.front([(x-.064*s,z+spring-.043),(x,z+spring+.011),(x+.064*s,z+spring-.043)],
                                 face_sign*.073*s,.013,'porphyry')
        # A continuous indigo tessellated frieze caps the red and white bands.
        for z,h,w,ink in ((.730,.055,.153,'limestone'),(1.166,.043,.157,'brass'),
                           (1.205,.107,.144,'indigo'),(1.305,.028,.159,'brass')):
            arcade.box(0,0,z,1.50,w,h,ink)
        for i in range(15):
            x=(i-7)*.098
            for sign in (-1,1):
                face(arcade,[(x-.045,-.075,1.259),(x,-.075,1.259+sign*.033),
                     (x+.045,-.075,1.259),(x,-.075,1.259+sign*.011)],'satin_gilt',(0,-1,0))
        for x in (-.71,.71):
            front_disc(arcade,x,-.087,1.255,.057,'satin_gilt',12)
            front_disc(arcade,x,-.091,1.255,.044,'indigo',12)
            arcade.box(x,-.094,1.220,.012,.011,.070,'satin_gilt')
            arcade.box(x,-.094,1.249,.069,.011,.013,'satin_gilt')
        place(g,arcade,cx+.71*sin(yaw),cy-.71*cos(yaw),0,yaw)
    for sx in (-1,1):
        for sy in (-1,1):
            x,y=cx+sx*.71,cy+sy*.71
            for z,h,ink in ((.075,.09,'limestone'),(.165,.17,'brick'),(.335,.06,'creamstone'),
                (.395,.17,'brick'),(.565,.075,'limestone'),(.640,.09,'porphyry'),(.731,.056,'brass'),
                (.787,.17,'brick'),(.957,.061,'limestone'),(1.018,.148,'brick'),(1.166,.18,'indigo')):
                g.box(x,y,z,.167,.167,h,ink)
            clipped(g,x,y,1.346,.215,.215,.049,'limestone',.022)
            for z in (.639,.738,1.166,1.314):
                g.box(x,y,z,.18,.18,.014,'brass')
    clipped(g,cx,cy,1.159,1.48,1.48,.076,'lightstone',.034)
    clipped(g,cx,cy,1.231,1.37,1.37,.028,'water',.012)
    def ripple(x,y):
        return 1.267+.0038*sin(17*x+13*y)+.0031*cos(32*x-19*y)
    for row in range(8):
        for col in range(9):
            quad=[((col+u)/9*1.35-.675,(row+v)/8*1.35-.675) for u,v in ((0,0),(1,0),(1,1),(0,1))]
            face(g,[(cx+x,cy+y,ripple(x,y)) for x,y in quad],'water',(0,0,1))
    for s in (-1,1):
        for j in range(8):
            k=(j-3.5)*.179
            g.box(cx+k,cy+s*.711,1.333,.177,.157,.029,'creamstone' if j%3 else 'lightstone')
            g.box(cx+s*.711,cy+k,1.333,.157,.177,.029,'creamstone' if j%3 else 'lightstone')
    # Short flecks collect at the spill, leaving the middle of the water clear.
    for i in range(22):
        x=.57*sin(i*8.31); y=.54*sin(i*3.18+.61)
        glint=[(x-.055,y),(x+.011,y+.005),(x+.066,y+.002),(x-.009,y-.003)]
        face(g,[(cx+a,cy+b,ripple(a,b)+.009) for a,b in glint],'aqua' if i%3 else 'foam',(0,0,1))
    stair(g,.767,-.79,.076,.274,13,.104,.054)
    g.stick((.912,-.74,.162),(.912,.532,.836),.067,'limestone')
    for y,z in ((-.74,.15),(.535,.807)):
        clipped(g,.904,y,z,.104,.107,.113,'lightstone',.013)
        turn(g,.904,y,[(z+.113,.025),(z+.132,.042),(z+.181,.012)],'brass',8)
    # Lion head and paired cheek ruffs above the central cascade.
    front_disc(g,cx,-.788,1.245,.086,'brass',12)
    for s in (-1,1):
        front_disc(g,cx+s*.038,-.802,1.260,.030,'gold',8)
    g.stick((cx,-.785,1.231),(cx,-.853,1.219),.083,'bronze',.056,n=7)
    tube(g,[(cx,-.849,1.213),(cx,-.871,1.155),(cx,-.884,.972),(cx,-.899,.333),(cx,-.904,.095)],.011,'water',6)
    for x in (-.680,.680):
        banner(g,cx+x,-.791,1.164,.098,.297)
    banner(g,cx,-.794,.753,.235,.302)


def sun_pyramid(g):
    from gen_new_civs import batter_blocks, square_rings
    from gen_wave5_highlands import fire, fret
    from gen_guilds import circular_section
    cy = .22
    for i,(w,d) in enumerate(((2.74,2.42),(2.18,1.68),(1.65,.98))):
        z=.075+.39*i
        square_rings(g,0,cy,z,w,d,.351,.086,'sand')
        for k in (0,1):
            batter_blocks(g,0,cy,z+.152*k,w-.081*k,d-.081*k,.154,.041,i+k)
        clipped(g,0,cy,z+.285,w-.085,d-.085,.082,'jade',.035)
        for side in range(4):
            sx,sy=((0,-1),(1,0),(0,1),(-1,0))[side]
            fret(g,sx*(w-.085)/2,cy+sy*(d-.085)/2,z+.266,(d if sx else w)-.20,side)
        clipped(g,0,cy,z+.350,w-.046,d-.046,.040,'sand',.036)
    stair(g,0,-1.403,.075,.76,23,.0545,1.17/23,'sand')
    for s in (-1,1):
        x=s*.467
        g.stick((x,-1.32,.177),(x,-.143,1.279),.177,'limestone')
        # Three shingled rows of jade flight feathers track the rake of each balustrade.
        for j in range(11):
            t=j/11
            y,z=-1.214+1.072*t,.424+1.012*t
            for k in (-1,0,1):
                u=x+k*.052
                tip=(u+k*.017,y-.122,z-.076)
                leaf=[(u,y+.059,z+.079),(u-.035,y+.024,z+.064),
                      (u-.033,y-.044,z+.011),tip,(u+.035,y-.041,z+.020),(u+.037,y+.024,z+.063)]
                ridge=(u,y-.005,z+.070)
                for n in range(6):
                    face(g,[leaf[n],leaf[(n+1)%6],ridge],('jade','aqua','feather_lit')[(j+k+(n>2))%3],(0,-.7,1))
        clipped(g,x,-1.257,.078,.258,.29,.083,'sand',.032)
        for z,w,d,h,mat in ((.158,.237,.300,.059,'jade'),(.288,.266,.32,.083,'jade'),
                              (.354,.225,.193,.086,'aqua')):
            clipped(g,x,-1.241,z,w,d,h,mat,.038)
        g.box(x,-1.167,.211,.193,.095,.084,'oxblood')
        for sign in (-1,1):
            eye=(x+sign*.124,-1.219,.392)
            g.stick(eye,(eye[0]+sign*.033,eye[1],eye[2]),.077,'satin_gilt',n=9)
            g.stick((eye[0]+sign*.033,eye[1],eye[2]),(eye[0]+sign*.038,eye[1],eye[2]),.038,'basalt',n=8)
            g.stick((x+sign*.128,-1.270,.414),(x+sign*.136,-1.169,.433),.036,'aqua')
            circular_section(g,(x+sign*.119,-1.166,.271),.065,.036,.044,12,'aqua','side')
            for j in (0,1):
                g.pillar(x+sign*.098,-1.372+j*.082,.220,.003,.025,.085,'ivory',6)
            front_disc(g,x+sign*.076,-1.341,.385,.026,'gold',10)
            front_disc(g,x+sign*.076,-1.35,.388,.012,'basalt',8)
            front_disc(g,x+sign*.063,-1.407,.333,.017,'dark',8)
    top=1.245
    # A recessed stone sanctum; the four sides retain the portal, cornice and temple posts.
    g.box(0,.44,top,.98,.42,.42,'sand')
    for side in (-1,1):
        for j in (-1,0,1):
            clipped(g,side*.46,.237+.169*j,top,.112,.118,.443,'limestone',.017)
        for yface in (-.13,.63):
            clipped(g,side*.44,yface,top,.17,.18,.45,'sand',.016)
            g.box(side*.44,yface-.089,top+.31,.115,.019,.109,'cinnabar')
            front_disc(g,side*.44,yface-.106,top+.365,.034,'satin_gilt',8)
        fire(g,side*.666,-.144,top,.113)
    g.box(0,.217,top,.44,.027,.406,'basalt')
    clipped(g,0,.26,1.684,1.19,.87,.090,'jade',.027)
    clipped(g,0,.26,1.764,1.23,.91,.044,'cinnabar',.020)
    clipped(g,0,.26,1.808,1.18,.87,.041,'sand',.027)
    # The concentrically raised gold face is backed by a solid carved slab, also visible from the rear.
    x,y,z,r=0,-.222,1.878,.288
    front_disc(g,x,y,z,r*1.02,'honey_gold',32)
    for j in range(24):
        a=tau*j/24
        def p(radius,delta): return (x+radius*cos(a+delta),z+radius*sin(a+delta))
        g.front([p(r*.61,-.091),p(r*.98,-.055),p(r,.026),p(r*.62,.075)],y-.025,.037,'satin_gilt')
    circular_section(g,(x,y-.041,z),r*.55,r*.47,.042,32,'gold')
    front_disc(g,x,y-.071,z,r*.46,'satin_gilt',30)
    for px,py,yaw in [(-.75,-.606,0),(.75,-.606,0),(-.75,1.047,pi),(.75,1.047,pi),
                      (-1.076,.11,-pi/2),(1.076,.11,pi/2)]:
        silk=Joinery()
        cloth(silk,0,0,.428,.285,.423,False)
        front_disc(silk,0,-.064,.642,.045,'satin_gilt',12)
        for j in range(12):
            a=tau*j/12
            silk.stick((.052*cos(a),-.063,.642+.052*sin(a)),(.083*cos(a),-.063,.642+.083*sin(a)),.011,'brass',.003,n=3)
        for v in silk.verts: v.y-=.100*(.86-v.z)
        place(g,silk,px,py,0,yaw)


def steam_foundry(g):
    from gen_guilds import circular_section, gable, slate_nave_roof, voussoirs
    from gen_new_civs import square_rings
    x,y=-.49,-.09
    for row in range(10):
        z=.083+row*.188
        w,d=1.54-row*.055,1.52-row*.051
        square_rings(g,x,y,z,w,d,.195,.028,'brick')
        for side,(nx,ny) in enumerate(((0,-1),(1,0),(0,1),(-1,0))):
            width=(w if nx==0 else d)*.89
            count=6 if row<6 else 5
            for j in range(count):
                u0,u1=width*(j/count-.5),width*((j+1)/count-.5)
                pts=[(x-ny*u+nx*((w if nx else d)/2+.003-.026*h/.188),
                      y+nx*u+ny*((w if nx else d)/2+.003-.026*h/.188),z+h)
                     for u,h in ((u0+.008,.008),(u1-.008,.008),(u1-.012,.160),(u1-.037,.178),(u0+.010,.178))]
                face(g,pts,('brick','tile','brick','brick','red')[(row*3+j+side)%5],(nx,ny,.14))
    for s in (-1,1):
        for t in (-1,1):
            g.stick((x+s*.740,y+t*.737,.115),(x+s*.491,y+t*.503,2.00),.137,'boiler',.101)
            clipped(g,x+s*.675,y+t*.666,.079,.21,.22,.265,'ashlar',.022)
    for z in (.193,.846,1.49,1.946):
        t=(z-.083)/1.88; w,d=1.60-.55*t,1.58-.51*t
        clipped(g,x,y,z,w,d,.095,'boiler',.064)
        for nx,ny in ((0,-1),(1,0),(0,1),(-1,0)):
            for j in (-2,-1,0,1,2):
                u=(w if ny else d)*j*.18
                p=(x-ny*u+nx*w/2,y+nx*u+ny*d/2,z+.044)
                g.stick(p,(p[0]+nx*.023,p[1]+ny*.023,p[2]),.035,'bronze',n=6)
    # Open parapet over the furnace crown.
    for s in (-1,1):
        for t in (-1,0,1):
            g.box(x+s*.47,y+t*.475,2.024,.071,.071,.215,'boiler')
            if t: g.box(x+s*.47,y+t*.475,2.236,.083,.084,.037,'brass')
        g.box(x+s*.47,y,2.211,.068,1,.047,'iron')
        g.box(x,y+s*.475,2.211,.94,.070,.047,'iron')
    fy=y-.77
    g.front([(x-.325,.106),(x+.325,.106),(x+.325,.55),(x+.20,.71),(x,.78),
             (x-.20,.71),(x-.325,.55)],fy-.084,.152,'boiler')
    g.front([(x-.22,.135),(x+.22,.135),(x+.22,.44),(x+.154,.555),(x,.61),
             (x-.154,.555),(x-.22,.44)],fy-.095,.022,'flame')
    trim=Joinery()
    voussoirs(trim,0,0,.384,.221,.082,.109)
    trim.materials=['bronze' if i%4 else 'satin_gilt' for i in range(len(trim.materials))]
    place(g,trim,x,fy-.15)
    for j in range(-2,3):
        px=x+j*.074
        g.front([(px-.042,.14),(px+.042,.14),(px+.032,.296),(px+.005,.407-.034*abs(j)),
                 (px-.026,.256)],fy-.108,.008,'glass_amber')
    for s in (-1,1): g.box(x+s*.265,fy-.123,.097,.089,.115,.296,'bronze')
    for j in range(-2,3): g.box(x+.077*j,fy-.122,.14,.022,.026,.203-.012*abs(j),'iron')
    banner(g,x,y-.653,1.747,.415,.581)
    # The gear train is mounted on the tower's east face, in front of the annex.
    gp=.397
    for cy,cz,r,count,phase in ((-.525,1.11,.409,21,.125),(-.090,.636,.233,12,.034)):
        circular_section(g,(gp,cy,cz),r,.81*r,.088,2*count,'satin_gilt','side')
        for i in range(count):
            a=phase+tau*i/count
            tooth=[(cy+t*r*cos(a+b/count),cz+t*r*sin(a+b/count))
                   for t,b in ((.979,-1.74),(1.089,-1.06),(1.089,1.06),(.979,1.74))]
            g.rings([[(q,py,pz) for py,pz in tooth] for q in (gp-.052,gp+.052)],'brass')
            if i%3==0:
                g.stick((gp,cy,cz),(gp,cy+r*.85*cos(a),cz+r*.85*sin(a)),r*.155,'satin_gilt',n=6)
        g.stick((gp-.31,cy,cz),(gp+.066,cy,cz),r*.48,'boiler',n=12)
        g.stick((gp+.063,cy,cz),(gp+.099,cy,cz),r*.32,'gold',n=10)
    # Slate-roofed blowing house and its rear stack.
    ax,ay=.88,.56
    clipped(g,ax,ay,.075,.84,1.58,.17,'ashlar')
    g.box(ax,ay,.214,.80,1.48,.447,'brick')
    gable(g,ax,ay,.66,.80,1.48,.31,'oak')
    slate_nave_roof(g,ax,ay,.664,.92,1.60,.33)
    for yy in (.10,.49,.88):
        pane=Joinery()
        pane.front([(-.078,.29),(.078,.29),(.078,.47),(0,.535),(-.078,.47)],-.003,.015,'glass_amber')
        voussoirs(pane,0,-.025,.454,.078,.024,.028)
        pane.box(0,-.027,.29,.016,.013,.22,'iron')
        place(g,pane,ax+.404,yy,0,pi/2)
    banner(g,ax,ay-.755,.69,.217,.313)
    hx,hy=.48,.95
    spun(g,hx,hy,[(.263,.188),(.988,.186),(1.077,.157),(2.31,.124),(2.363,.153),(2.445,.153),
                 (2.445,.108),(2.348,.108)],14,['brick','boiler','boiler','bronze','boiler','iron','cinder'])
    for z,r in ((1.20,.157),(1.67,.147),(2.10,.140)):
        turn(g,hx,hy,[(z,r),(z+.046,r)],'bronze',14)
    for z,offset in ((1.56,0),(1.01,.145)):
        path=[(x+.59,y+.19,z),(x+.78,y+.19,z),(.44+offset,y+.26,z),
              (.47+offset,y+.38,z-.05),(.47+offset,y+.38,.89),(.53+offset,.52,.805),(.73,.59,.805)]
        tube(g,path,.058 if offset else .077,'bronze',10)
    for j in (-1,1): clipped(g,x+j*.30,fy-.14,.076,.16,.29,.065,'ashlar',.022)


if __name__ == '__main__':
    build(*generator_args())
