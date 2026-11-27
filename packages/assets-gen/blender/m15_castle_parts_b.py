"""Sculptural components for the northern, Mediterranean, solar and guild keeps."""
from math import atan2, cos, pi, sin, tau, hypot, sqrt

class DetailKit:
    """Bind semantic pigments once per fortress and pass welded component loops to the atlas kit."""
    pigments = {
        'rock': ('#667584','granite'), 'stone': ('#97a396','masonry'),
        'ash': ('#788484','stone'), 'wood': ('#50382e','wood'), 'oak': ('#a57347','wood'),
        'roof': ('#554d4d','shingle'), 'roof_alt': ('#66605b','shingle'),
        'fire': ('#ffb22f','amber'), 'gold': ('#d6a753','gilt_bronze'),
        'iron': ('#45515a','cast_iron'), 'sand': ('#bba586','masonry'),
        'cream': ('#dac9a5','masonry'), 'brick': ('#a95541','masonry'),
        'tile': ('#a74634','glazed_tile'), 'tile_alt': ('#be6044','glazed_tile'),
        'dark': ('#212b32','stone'), 'jade': ('#468c81','porphyry'),
        'obsidian': ('#30404a','obsidian'),
    }

    def __init__(self, kit):
        self.kit = kit
        self.materials = {'team':kit.team}

    def mat(self, key):
        if key not in self.materials:
            self.materials[key]=self.kit.mat(key,*self.pigments[key])
        return self.materials[key]

    def rings(self,loops,key,caps=True):
        # The caps point along the extrusion; the two gable slopes wind oppositely.
        if caps:
            a,b,c=loops[0][:3]
            u=[j-i for i,j in zip(a,b)]
            v=[j-i for i,j in zip(b,c)]
            n=(u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0])
            d=[sum(t[j]-b[j] for t,b in zip(loops[-1],loops[0])) for j in range(3)]
            if sum(i*j for i,j in zip(n,d))<0:
                loops=[list(reversed(loop)) for loop in loops]
        self.kit.rings(key,loops,self.mat(key),caps=caps)

    def ball(self,p,r,key):
        self.kit.ball(key,p,r,self.mat(key),n=10,lat=6)

    def stick(self,a,b,width,key,end_width=None,n=6):
        vec=[v-u for u,v in zip(a,b)]
        length=sqrt(sum(c*c for c in vec))
        dx,dy,dz=(c/length for c in vec)
        xy=hypot(dx,dy)
        u=(-dy/xy,dx/xy,0) if xy>.00001 else (1,0,0)
        v=(dy*u[2]-dz*u[1],dz*u[0]-dx*u[2],dx*u[1]-dy*u[0])
        self.rings([[tuple(p[c]+r*.5*(u[c]*cos(tau*i/n)+v[c]*sin(tau*i/n))
                          for c in range(3)) for i in range(n)]
                    for p,r in ((a,width),(b,end_width or width))],key)

def rect(x, y, w, d, yaw=0):
    a, b = cos(yaw), sin(yaw)
    return [(x+w*u*a-d*v*b, y+w*u*b+d*v*a)
            for u, v in ((-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5))]

def layers(k, sections, mat):
    k.rings([[(x,y,z) for x,y in loop] for loop,z in sections], mat)

def box(k, x, y, z, w, d, h, mat, yaw=0):
    k.kit.box(mat,(x,y,z+h/2),(w,d,h),k.mat(mat),rot=yaw,bevel=min(.020,min(w,d,h)*.18))

def taper(k,x,y,z,w,d,h,ww,dd,mat):
    layers(k, [(rect(x,y,w,d),z),(rect(x,y,ww,dd),z+h)],mat)

def radial(k,x,y,rings,mat,n=16,yaw=0):
    layers(k,[([(x+r*cos(yaw+i*tau/n),y+r*sin(yaw+i*tau/n)) for i in range(n)],z)
              for z,r in rings],mat)

def stroke(k, a, b, width, mat, end=None,n=6):
    k.stick(a,b,width,mat,end_width=end,n=n)

def face(k, coords, y, thickness, mat):
    k.rings([[(x,d,z) for x,z in coords] for d in (y,y+thickness)],mat)

def brazier(k,x,y,z,r):
    radial(k,x,y,[(z,r*.68),(z+.09,r*.46),(z+.16,r*.95),(z+.21,r)],'iron')
    for i in range(5):
        a=i*tau/5
        px,py=x+r*.42*cos(a),y+r*.42*sin(a)
        radial(k,px,py,[(z+.19,r*.44),(z+.27,r*.32),(z+.30+.09*(i%3),.005)],'fire',6)

def pennant(k,x,y,z,h,w):
    stroke(k,(x,y,z),(x,y,z+h),.04,'gold',n=8)
    with k.kit.wind((x,y,z+h-.12),(x+w,y,z+h-.12)):
        face(k,[(x,z+h-.04),(x+w*.55,z+h-.08),(x+w,z+h-.04),
            (x+w*.72,z+h-.20),(x+w,z+h-.29),(x+w*.48,z+h-.32),(x,z+h-.26)],
         y,.024,'team')

def carved_wall(k, x, y, length, yaw, z, h, rows, columns, colors, depth=.27):
    """Coursed exterior with staggered joints and dressed corners at each end."""
    a,b=cos(yaw),sin(yaw)
    box(k,x,y,z,length,depth,h,colors[0],yaw)
    for row in range(rows):
        n=columns+(row%2)
        for i in range(n):
            t=length*((i+.5)/n-.5)
            proj=depth/2 + .012*((i*11+row*7)%4)
            box(k,x+t*a+b*proj,y+t*b-a*proj,z+row*h/rows+.007,length/n-.012,.035,
                h/rows-.013,colors[(i*7+row*3)%len(colors)],yaw)

def shingle_hall(k,x,y,z,w,d,eave,rise,dragon=True):
    """Longitudinal gable, thick bargeboards and individually overlapping shakes."""
    box(k,x,y,z,w*.87,d*.94,eave,'wood')
    face(k,[(x-w*.45,z+eave-.015),(x+w*.45,z+eave-.015),(x,z+eave+rise)],
         y-d*.47,d*.94,'wood')
    top=z+eave
    for side in (-1,1):
        for row in range(8):
            u0,u1=row/8,(row+1)/8+.015
            n=max(3,round(d/.18))+(row%2)
            for j in range(n):
                lo,hi=y+d*(j/n-.5),y+d*((j+1)/n-.5)-.008
                x0,x1=x+side*w*.5*(1-u0),x+side*w*.5*(1-u1)
                z0,z1=top+rise*u0,top+rise*u1
                clip=.09*(hi-lo)
                quad=[(x0,lo+clip,z0),(x0,hi-clip,z0),(x0*.93+x1*.07,hi,z0*.93+z1*.07),
                      (x1,hi,z1),(x1,lo,z1),(x0*.93+x1*.07,lo,z0*.93+z1*.07)]
                k.rings([[(a,b,c-.045) for a,b,c in quad],quad],
                        ['roof','roof','roof_alt'][(row*7+j*5)%3])
        for end in (-1,1):
            yy=y+end*d*.505
            stroke(k,(x+side*w*.52,yy,top-.06),(x,yy,top+rise+.045),.073,'oak',n=6)
    stroke(k,(x,y-d*.53,top+rise),(x,y+d*.53,top+rise),.095,'oak')
    if dragon:
        for end in (-1,1):
            yy=y+end*d*.46
            pts=[(x,yy,top+rise),(x,yy+end*.18,top+rise+.08),
                 (x,yy+end*.23,top+rise+.27),(x,yy+end*.34,top+rise+.30)]
            for i in range(3):
                stroke(k,pts[i],pts[i+1],.135-i*.016,'oak')
            stroke(k,pts[2],(x,yy+end*.17,top+rise+.39),.065,'gold',.015)
            stroke(k,(x,yy+end*.28,top+rise+.28),(x,yy+end*.36,top+rise+.25),.066,'gold',.025)

def build_nordic(kit):
    k=DetailKit(kit)
    taper(k,0,0,0,4.99,4.99,.16,4.90,4.90,'rock')
    for x,y,l,a in ((-1.39,-1.98,1.35,0),(1.39,-1.98,1.35,0),
                      (0,1.98,4.12,pi),(-1.99,0,3.98,-pi/2),(1.99,0,3.98,pi/2)):
        carved_wall(k,x,y,l,a,.14,.83,5,round(l/.34),['rock','stone','rock','ash'])
        box(k,x,y,.97,l,.37,.095,'wood',a)
        for i in range(round(l/.26)):
            t=(i+.5)*l/round(l/.26)-l/2
            xx,yy=x+t*cos(a),y+t*sin(a)
            radial(k,xx,yy,[(1.04,.093),(1.33,.089),(1.43,.018)],'wood',7)
            if i%2==0:
                ux,uy=sin(a),-cos(a)
                p=(xx+.17*ux,yy+.17*uy,1.12)
                for offset,width,mat in ((.045,.38,'gold'),(.066,.335,'team'),(.084,.115,'iron')):
                    stroke(k,(p[0]+ux*(offset-.026),p[1]+uy*(offset-.026),p[2]),
                           (p[0]+ux*offset,p[1]+uy*offset,p[2]),width,mat,n=16)
    for x in (-1.91,1.91):
        for y in (-1.88,1.88):
            taper(k,x,y,.15,.93,1.00,.95,.72,.77,'rock')
            for dx in (-.29,.29):
                for dy in (-.28,.28):
                    radial(k,x+dx,y+dy,[(1.05,.077),(1.83,.072)],'wood',8)
            for s in (-1,1):
                stroke(k,(x-.30,y+s*.28,1.07),(x+.30,y+s*.28,1.55),.065,'oak')
                stroke(k,(x+.30,y+s*.28,1.07),(x-.30,y+s*.28,1.55),.065,'oak')
            box(k,x,y,1.54,.77,.80,.17,'oak')
            shingle_hall(k,x,y,1.69,.98,.97,.19,.74,False)
    taper(k,0,.29,.15,2.25,2.64,.55,2.09,2.40,'stone')
    shingle_hall(k,0,.31,.68,2.18,2.63,1.19,1.19)
    for s in (-1,1):
        for i in range(7):
            yy=-.78+i*.355
            stroke(k,(s*1.09,yy,.64),(s*.925,yy,1.87),.12,'oak')
    for i in range(5):
        box(k,0,-1.46+i*.12,.15,1.02,.13,.10*(i+1),'ash')
    face(k,[(-.45,.65),(.45,.65),(.45,1.54),(0,1.76),(-.45,1.54)],-.937,.075,'iron')
    # Raised gabled foreporch gives the hall a processional entrance.
    shingle_hall(k,0,-1.17,.54,.98,.72,.63,.51,False)
    for j in range(7):
        box(k,(j-3)*.088,-1.522,.55,.080,.044,.61,'oak' if j%2 else 'wood')
    for j in range(15):
        yy=-.89+j*.165
        radial(k,0,yy,[(3.06,.053),(3.12,.046),(3.16,.01)],'gold',8)
    for s in (-1,1):
        brazier(k,s*.59,-1.40,.16,.16)
        pennant(k,s*1.45,-1.96,1.0,.77,s*.31)

def arch(k,x,y,z,r,shoulder,depth,mat,accent,yaw=0):
    """Segmental voussoirs permit a real opening between two load-bearing piers."""
    a,b=cos(yaw),sin(yaw)
    def segment(profile, material):
        k.rings([[(x+a*u-b*v,y+b*u+a*v,z+h) for u,h in profile]
                 for v in (-depth/2,depth/2)],material)
    t=max(.045,r*.24)
    for s in (-1,1):
        box(k,x+s*(r+t/2)*a,y+s*(r+t/2)*b,z,t,depth,shoulder,mat,yaw)
        box(k,x+s*(r+t/2)*a,y+s*(r+t/2)*b,z+shoulder-.055,t*1.30,depth+.05,.055,accent,yaw)
    for i in range(11):
        lo,hi=i*pi/11,(i+1)*pi/11
        section=[(rr*cos(angle),shoulder+rr*sin(angle)) for rr,angle in
                 ((r,lo),(r+t,lo),(r+t,hi),(r,hi))]
        segment(section, accent if i%2==0 else mat)

def chapel(k,x,y,z,r,h):
    radial(k,x,y,[(z,r*1.12),(z+.11,r*1.12),(z+.13,r),(z+h,r)],'cream',12,pi/12)
    for i in range(12):
        a=tau*i/12
        box(k,x+r*.97*sin(a),y-r*.97*cos(a),z+h*.39,r*.29,.032,h*.41,'dark',a)
        arch(k,x+r*.997*sin(a),y-r*.997*cos(a),z+h*.39,r*.15,h*.30,.043,'brick','cream',a)
    for zoff,scale in ((-.08,1.045),(0,1.14),(.06,1.10)):
        radial(k,x,y,[(z+h+zoff,r*scale),(z+h+zoff+.045,r*scale)],'brick',24)
    for i in range(7):
        t0,t1=i*pi/14,(i+1)*pi/14
        radial(k,x,y,[(z+h+.10+r*.94*sin(t0),r*1.08*cos(t0)),
                      (z+h+.10+r*.94*sin(t1),max(.012,r*1.08*cos(t1)))],
               ['tile','tile','tile_alt'][i%3],24)
    radial(k,x,y,[(z+h+.09+r*.94,.063),(z+h+.25+r*.94,.03)],'gold',8)

def build_byzantine(kit):
    k=DetailKit(kit)
    taper(k,0,0,0,4.96,4.96,.14,4.89,4.89,'rock')
    for x,y,l,a in ((-1.57,-1.98,1.19,0),(1.57,-1.98,1.19,0),(0,1.99,4.3,pi),
                      (-2.02,0,4,-pi/2),(2.02,0,4,pi/2)):
        carved_wall(k,x,y,l,a,.14,1.11,8,round(l/.29),['cream','sand','cream'])
        for row in (1,3,5,7):
            box(k,x,y,.14+row*.133,l,.38,.065,'brick',a)
        for i in range(round(l/.35)):
            u=(i+.5)*l/round(l/.35)-l/2
            box(k,x+u*cos(a),y+u*sin(a),1.25,.21,.29,.205,'cream',a)
    for x in (-1.96,1.96):
        for y in (-1.94,1.94):
            chapel(k,x,y,.14,.438,1.40 if y<0 else 1.69)
    for x in (-.85,.85):
        taper(k,x,-1.92,.14,.45,.54,1.42,.36,.46,'cream')
        for j in range(4):
            box(k,x,-1.92,.35+j*.30,.46,.55,.07,'brick')
    arch(k,0,-1.92,.14,.56,.68,.46,'brick','cream')
    box(k,0,-1.92,1.45,1.65,.49,.12,'brick')
    for i in range(5):
        box(k,(i-2)*.31,-1.92,1.57,.19,.30,.25,'cream')
    x,y=0,.35
    for bottom,rad,height,mat in ((.14,1.42,.18,'sand'),(.32,1.34,1.82,'cream'),
                                  (2.14,1.38,.14,'brick'),(2.28,1.27,.72,'cream')):
        radial(k,x,y,[(bottom,rad),(bottom+height,rad)],mat,8,pi/8)
    for i in range(8):
        a=tau*i/8
        for level in range(6):
            radial_position=1.34*cos(pi/8)+.005
            box(k,x+sin(a)*radial_position,y-cos(a)*radial_position,.42+level*.26,1.019,.043,.065,'brick',a)
        for s in (-1,1):
            u=s*.22
            xx=x+1.267*sin(a)+u*cos(a)
            yy=y-1.267*cos(a)+u*sin(a)
            box(k,xx,yy,1.20,.27,.039,.58,'dark',a)
            arch(k,xx+.013*sin(a),yy-.013*cos(a),1.20,.132,.49,.095,'brick','cream',a)
        for j in range(3):
            u=(j-1)*.31
            xx=x+1.18*sin(a)+u*cos(a)
            yy=y-1.18*cos(a)+u*sin(a)
            box(k,xx,yy,2.39,.17,.037,.33,'dark',a)
            arch(k,xx+.013*sin(a),yy-.013*cos(a),2.39,.08,.22,.07,'brick','cream',a)
    radial(k,x,y,[(2.96,1.32),(3.07,1.42),(3.21,1.08)],'tile',8,pi/8)
    radial(k,x,y,[(3.14,1.28),(3.54,.13),(3.57,.08)],'tile',8,pi/8)
    for i in range(8):
        a=tau*i/8+pi/8
        stroke(k,(x+1.275*cos(a),y+1.275*sin(a),3.15),(x+.10*cos(a),y+.10*sin(a),3.55),.038,'gold')
        a-=pi/8
        xx,yy=x+1.255*sin(a),y-1.255*cos(a)
        for j in range(9):
            u=(j-4)*.076
            box(k,xx+u*cos(a),yy+u*sin(a),1.02+.16*(abs(j-4)/4)**1.8,.076,.034,.13,'team',a)
    radial(k,x,y,[(3.53,.067),(3.69,.044),(3.78,.005)],'gold',12)
    for s in (-1,1):
        pennant(k,s*.86,-1.93,1.54,.67,s*.28)

def serpent(k,x,y,z):
    """Twin feathered serpent heads flank the central stair at ground level."""
    taper(k,x,y,z,.50,.71,.18,.50,.66,'jade')
    box(k,x,y-.17,z+.18,.43,.47,.07,'gold')
    box(k,x,y+.08,z+.24,.44,.42,.31,'jade')
    taper(k,x,y-.16,z+.35,.51,.49,.15,.45,.39,'jade')
    for side in (-1,1):
        for j in range(3):
            radial(k,x+side*.166,y-.31+j*.091,[(z+.235,.007),(z+.36,.031)],'cream',5)
        box(k,x+side*.222,y+.017,z+.39,.024,.10,.072,'dark')
        for j in range(3):
            stroke(k,(x+side*.18,y+.13,z+.36+j*.044),
                   (x+side*(.26+j*.034),y+.30+j*.037,z+.53+j*.064),.084,'jade',.018)

def build_meso(kit):
    k=DetailKit(kit)
    tiers=[(4.96,.30),(4.41,.37),(3.72,.42),(3.02,.43),(2.33,.42)]
    def horseshoe(w,d):
        front,back=.04-d/2,.04+d/2
        return [(-w/2,front),(-.76,front),(-.76,-.33),(.76,-.33),
                (.76,front),(w/2,front),(w/2,back),(-w/2,back)]
    z=0
    for level,(w,h) in enumerate(tiers):
        bottom,top=horseshoe(w,w*.94),horseshoe(w-.15,w*.94-.14)
        layers(k,[(bottom,z),(top,z+h)],'stone')
        layers(k,[(horseshoe(w-.025,w*.94-.025),q) for q in (z+h-.065,z+h+.02)],'cream')
        for side in range(4):
            a=side*pi/2
            length=(w if side%2==0 else w*.94)-.26
            reach=(w*.94 if side%2==0 else w)/2-.02
            n=round(length/.22)
            for j in range(n):
                u=(j+.5)*length/n-length/2
                if side==0 and abs(u)-length/n/2<.76: continue
                xx,yy=u*cos(a)+reach*sin(a),.04+u*sin(a)-reach*cos(a)
                box(k,xx,yy,z+.075,length/n-.012,.036,h-.16,
                    ['ash','stone','sand','stone'][(j+side+level)%4],a)
                if level:
                    box(k,xx,yy,z+h-.17,length/n-.008,.058,.095,'jade' if level%2==0 else 'brick',a)
                    box(k,xx+.027*sin(a),yy-.027*cos(a),z+h-.16,.079,.022,.038,'gold' if level%2==0 else 'sand',a)
        z+=h
    # The last tread meets the temple threshold. Each riser has an independent light-catching nose.
    front,end,count=-2.50,-.425,17
    tread,rise=(end-front)/count,(z+.12)/count
    for i in range(count):
        yy,hh=front+i*tread,(i+1)*rise
        box(k,0,yy+tread/2,0,1.25,tread+.004,hh,'sand')
        box(k,0,yy+tread/2-.006,hh-.024,1.25,tread+.015,.024,'cream')
    for sign in (-1,1):
        rail=[(front,0),(end,0),(end,z+.21),(front,.145)]
        k.rings([[(sign*x,y,h) for y,h in rail] for x in (.620,.760)],'brick')
        stroke(k,(sign*.690,front,.145),(sign*.690,end,z+.21),.118,'jade',n=8)
        serpent(k,sign*.69,-2.10,.016)
        for j in range(18):
            t=(j+1)/19
            yy,hh=front+(end-front)*t,.145+(z+.065)*t
            stroke(k,(sign*.678,yy,hh),(sign*.764,yy+.064,hh+.095),.105,'gold' if j%4==0 else 'jade',.019,n=8)
    for x in (-1.69,1.69):
        for y in (-1.58,1.62):
            taper(k,x,y,.55,.87,.86,.60,.71,.70,'stone')
            box(k,x,y,1.14,.81,.82,.09,'jade')
            for dx in (-.245,.245):
                for dy in (-.22,.22):
                    box(k,x+dx,y+dy,1.22,.14,.14,.37,'ash')
            box(k,x,y,1.59,.79,.79,.13,'stone')
            for i in (-1,0,1):
                for sign in (-1,1):
                    box(k,x+i*.265,y+sign*.305,1.71,.14,.16,.13,'cream')
    box(k,0,.25,z,1.69,1.35,.12,'dark')
    box(k,0,.34,z+.11,1.47,.89,.81,'obsidian')
    for s in (-1,1):
        taper(k,s*.61,-.24,z+.12,.24,.28,.72,.195,.20,'jade')
    box(k,0,.20,z+.84,1.77,1.38,.16,'obsidian')
    box(k,0,.20,z+.982,1.81,1.39,.064,'gold')
    taper(k,0,.24,z+1.035,1.77,1.34,.30,1.23,.90,'obsidian')
    for s in (-1,1):
        box(k,s*.40,.18,z+1.32,.16,.22,.34,'jade')
    box(k,0,.18,z+1.65,1.04,.23,.13,'obsidian')
    for j in range(26):
        a=j*tau/26
        stroke(k,(.239*cos(a),-.488,z+.91+.239*sin(a)),(.352*cos(a),-.488,z+.91+.352*sin(a)),
               .080,'gold',.019,n=8)
    for j,r in enumerate((.245,.200,.148)):
        stroke(k,(0,-.48-j*.025,z+.91),(0,-.53-j*.025,z+.91),2*r,'gold' if j!=1 else 'jade',n=28)
    for j in range(7):
        box(k,(j-3)*.143,.18,z+1.78,.077,.22,.09 if j%2 else .15,'gold')
    for s in (-1,1):
        brazier(k,s*.925,-.67,z+.02,.164)
        pennant(k,s*.79,.60,z+.98,.74,s*.33)

def cannon(k):
    x,y,z=0,.00,1.29
    radial(k,x,y,[(z,.89),(z+.12,.94),(z+.23,.96),(z+.52,.84),
                  (z+.73,.60),(z+.84,.30),(z+.85,.05)],'gold',32)
    for j in range(16):
        a=j*tau/16
        shell=[(.96,.23),(.84,.52),(.60,.73),(.30,.84)]
        for (ra,za),(rb,zb) in zip(shell,shell[1:]):
            stroke(k,(ra*cos(a),ra*sin(a),z+za),(rb*cos(a),rb*sin(a),z+zb),.043,'iron')
        for i in range(3):
            t=(i+.5)/3
            r=.94-.30*t
            p=(r*cos(a),r*sin(a),z+.23+.52*t)
            k.ball(p,(.036,.036,.031),'iron')
    # Open muzzle and stepped trunnion bands share the same gun axis.
    a=(.0,-.48,z+.31)
    axis=(-.20,-.95,.239)
    side=(.978,-.206,0)
    up=(.049,.234,.971)
    def hoop(t,r):
        return [tuple(a[c]+axis[c]*t+r*(side[c]*cos(i*tau/20)+up[c]*sin(i*tau/20))
                      for c in range(3)) for i in range(20)]
    for lo,hi,r0,r1,mat in ((0,.40,.29,.23,'iron'),(.38,.48,.29,.29,'gold'),
                             (.47,1.24,.23,.16,'gold'),(1.22,1.36,.21,.21,'gold')):
        k.rings([hoop(lo,r0),hoop(hi,r1)],mat,caps=False)
    k.rings([hoop(1.36,.21),hoop(1.36,.135),hoop(1.08,.12)],'iron',caps=False)
    k.rings([hoop(1.07,.121),hoop(1.08,.121)],'dark')
    for s in (-1,1):
        radial(k,s*.67,-.15,[(z+.23,.11),(z+.34,.12)],'iron',12)

def build_iron(kit):
    k=DetailKit(kit)
    # Four arrowheads project from re-entrant flanks. Keep the glacis free of a square plinth.
    shape=[]
    for quarter in range(4):
        a=quarter*pi/2
        for x,y in ((-.75,-1.74),(.75,-1.74),(1.26,-1.42),(1.40,-2.04),(2.47,-2.47),
                    (2.04,-1.40),(1.42,-1.26)):
            shape.append((x*cos(a)-y*sin(a),x*sin(a)+y*cos(a)))
    def tier(z0,z1,s0,s1,mat):
        layers(k,[([(x*s0,y*s0) for x,y in shape],z0),([(x*s1,y*s1) for x,y in shape],z1)],mat)
    tier(0,.15,1,1,'rock')
    tier(.15,.75,1,.93,'ash')
    tier(.74,.80,.94,.94,'gold')
    tier(.80,.96,.94,.92,'iron')
    for i,(x,y) in enumerate(shape):
        xx,yy=shape[(i+1)%len(shape)]
        length=hypot(xx-x,yy-y)
        ux,uy=(xx-x)/length,(yy-y)/length
        yaw=atan2(uy,ux)
        n=round(length/.24)
        for j in range(n):
            t=(j+.50)/n
            px,py=(x+(xx-x)*t)*.948,(y+(yy-y)*t)*.948
            box(k,px,py,.38,length*.946/n-.021,.055,.32,'iron',yaw)
            for h in (.42,.66):
                k.ball((px+uy*.038,py-ux*.038,h),(.024,.024,.024),'gold')
        for j in range(round(length/.38)):
            t=(j+.5)/round(length/.38)
            px,py=(x+(xx-x)*t)*.899,(y+(yy-y)*t)*.899
            box(k,px,py,.96,.22,.15,.14,'iron',yaw)
    radial(k,0,0,[(.94,1.20),(1.12,1.16),(1.17,1.20),(1.24,1.20),(1.29,1)],'iron',32)
    for i in range(32):
        a=tau*i/32
        box(k,1.12*cos(a),1.12*sin(a),1.235,.13,.098,.086,'gold',a)
    with k.kit.turntable((0,0,1.29)):
        cannon(k)
    for s in (-1,1):
        box(k,s*1.14,.99,.96,.72,.83,.55,'iron')
        box(k,s*1.14,.565,1.09,.49,.03,.24,'fire')
        for j in range(5):
            box(k,s*1.14+(j-2)*.095,.535,1.074,.024,.046,.28,'gold')
    arch(k,0,-1.81,.015,.39,.35,.22,'ash','iron')
    for j in range(9):
        xx=(j-4)*.077
        box(k,xx,-1.82,.015,.035,.035,.37+(.39**2-xx**2)**.5,'iron')
    for x,y,h,r in ((-.88,.94,1.38,.22),(-1.25,1.22,1.62,.18),(1.00,.88,1.18,.19),(1.31,1.15,1.45,.16)):
        radial(k,x,y,[(.96,r*1.47),(1.07,r*1.42),(1.19,r),(1+h,r*.77)],'iron',16)
        for i in range(4):
            zz=1.20+(h-.26)*i/3
            radial(k,x,y,[(zz,r*.99),(zz+.047,r*.99)],'gold',16)
        radial(k,x,y,[(1+h,r*.90),(1.04+h,r*.90)],'dark',16)
    for s in (-1,1):
        for j in range(4):
            x=s*(1.36+j*.12)
            box(k,x,-1,.96,.09,.48+j*.08,.035,'fire')
        for j in range(7):
            box(k,s*1.52,-.77-j*.086,.995,.49,.028,.032,'iron')
        pennant(k,s*1.87,1.82,.96,.90,s*.33)
