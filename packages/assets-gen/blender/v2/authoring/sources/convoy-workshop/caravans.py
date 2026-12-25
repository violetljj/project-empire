"""Carried trade, mobile household and ore haulage. Shapes follow the original joint pivots."""
from math import tau, sin, cos
import numpy as np
from joinery import X,Y,Z,cloth_arc


def wheel(m, bone, ore=False):
    m.bone=bone
    p=m.pivot[bone]
    r=p[1]
    side=1 if p[0]>0 else -1
    face=X*side
    breadth=.055 if ore else .065
    m.ring(p,X,r-.009,breadth,.038,'cedar',36)
    m.ring(p,X,r,breadth+.003,.012,'iron',40)
    m.turn(p,face,[(-.069,.038),(-.045,.058),(.026,.058),(.057,.049),(.063,.044)],'oak',16)
    m.turn(p,face,[(.047,.056),(.064,.054),(.072,.038),(.074,.038)],'iron',16)
    m.stud(p+face*.074,face,.024)
    spokes=8 if ore or m.culture=='steppe_nomad' else 12
    for i in range(spokes):
        angle=i*tau/spokes
        d=Y*sin(angle)+Z*cos(angle)
        m.spar(p+.041*d,p+(r-.04)*d,.028,.024,'oak',up=face)
        if i%2==0:
            m.stud(p+(r-.025)*d+face*(breadth/2),face,.008,'bronze',6)
    m.bone='Cart'


def yoke(m,front,level,horse=False):
    """Leather bows follow the shoulders; the two ash shafts blend into the bed."""
    owner='Withers' if horse else 'Torso'
    y,z=(.545,.609) if horse else (.635,m.pivot['Neck'][2]-.055)
    neck=.156 if horse else .195
    m.bone=owner
    breeching(m,horse)
    for side in (-1,1):
        loop=[(side*x,y-d,z+f) for x,d,f in
              ((.045,0,0),(neck*.67,.05,.01),(neck*.88,.151,.025),
               (neck,.155,.04),(neck+.015,.089,.021),(neck+.01,.004,0))]
        m.tube(loop,.015,'leather',9)
        m.ring((side*(neck+.014),y-.068,z),X,.033,.009,.007,'bronze',14)
        m.turn((side*(neck+.016),y-.095,z),-Y,[(0,.009),(.024,.017),(.028,.023)],'bronze',10)
        m.bone=('Cart',owner,front,z)
        m.spar((side*neck,level-.045,front-.135),(side*(neck+.012),y-.019,z),.044,.039,'oak')
        m.bone=owner
        m.spar((side*(neck+.012),y-.019,z-.039),(side*(neck+.012),y-.019,z+.026),.05,.043,'iron')
        m.stud((side*(neck+.039),y-.019,z),side*X,.011)
    m.tube([(-neck-.05,y-.013,z),(-neck*.58,y,z),(0,y+.027,z),
            (neck*.58,y,z),(neck+.05,y-.013,z)],.033,'oak',10)
    m.bone='Cart'


def breeching(m,horse):
    """Contour the surcingle to the actual working animal's ribs via section cuts."""
    block=m.blocks[0]
    verts=block[0][block[-1]]
    a=np.concatenate([verts[:,i] for i in range(3)])
    b=np.concatenate([verts[:,i] for i in (1,2,0)])
    anchor=.46 if horse else m.pivot['Neck'][2]-.317
    arc=np.linspace(-.32,np.pi+.32,27)
    dirs=np.array([np.cos(arc), np.sin(arc)]).T
    center=np.array([-.014 if horse else .003,.399 if horse else .431])
    rows=[]
    for z in np.linspace(anchor-.064,anchor+.064,9):
        cut=(a[:,2]-z)*(b[:,2]-z)<0
        p,q=a[cut],b[cut]
        sample=p+(z-p[:,2:])/(q[:,2:]-p[:,2:])*(q-p)
        diff=sample[:,:2]-center
        angles=np.arctan2(diff[:,1],diff[:,0])
        lengths=np.linalg.norm(diff,axis=1)
        order=angles.argsort()
        radius=np.interp(arc,angles[order],lengths[order],period=tau)+.009
        rows.append(np.column_stack((center+dirs*radius[:,None],np.full(len(arc),z))))
    m.grid(rows,'brocade',full=True)
    for row in (rows[0],rows[-1]):
        m.tube(row,.006,'honey',6)
    strap=np.array(rows[4])
    strap[:,:2]+=dirs*.005
    m.tube(strap,.015,'leather',8,up=Z,flat=1.45)
    for n,side in [(1,1),(-2,-1)]:
        c=strap[n]
        m.ring(c,X,.028,.018,.006,'bronze',16)
        m.tube([strap[n],(side*(.17 if horse else .19),.475 if horse else .563,anchor+.042)],.011,'leather')


def plate(m,center,normal,r=.066):
    """Embossed transport seal: colored field, two stepped rims and directional boss."""
    n=8 if m.culture in ('ironforge_guild','east_asia') else 16
    p=np.asarray(center)
    m.turn(p,normal,[(-.006,r*1.03),(.002,r*1.04),(.007,r)],'bronze',n)
    m.turn(p,normal,[(.007,r*.87),(.011,r*.86)],'team',n)
    m.turn(p,normal,[(.011,r*.51),(.020,r*.24)],'bronze',4 if n==8 else 6)


def platform(m,half,a,b,floor,ore=False):
    m.bone='Cart'
    for x in (-half*.67,half*.67):
        m.spar((x,floor-.058,a),(x,floor-.058,b),.061,.052,'cedar')
    for i in range(8):
        x=half*((2*i+1)/8-1)
        m.spar((x,floor-.017,a),(x,floor-.017,b),half/4-.002,.034,'honey' if i%3==1 else 'oak')
    rail=floor+(.246 if ore else .157)
    for side in (-1,1):
        x=side*half
        for i in range(3):
            h=(rail-floor)/3
            m.spar((x,floor+h*(i+.49),a),(x,floor+h*(i+.49),b),.032,h-.003,
                   'enamel' if i==1 or ore else 'cedar')
        m.spar((x,rail,a-.019),(x,rail,b+.019),.051,.031,'honey')
        for z in [a+.013,(a+b)/2,b-.013]:
            m.spar((x+side*.018,floor-.035,z),(x+side*.018,rail+.022,z),.047,.03,'iron',up=X)
            for y in [rail-.019,floor+.005]:
                m.stud((x+side*.034,y,z),X*side,.010)
        for z in [(a*3+b)/4,(a+3*b)/4]:
            plate(m,(x+side*.02,rail-.082,z),X*side)
    for z in (a,b):
        count=3 if ore else 2
        h=(rail-floor)/count
        for i in range(count):
            m.spar((-half,floor+(i+.5)*h,z),(half,floor+(i+.5)*h,z),.035,h-.002,'enamel' if i==1 else 'oak',up=Y)
        for x in [-half*.74,half*.74]:
            s=1 if z==b else -1
            m.block((x,floor+.022,z+s*.021),(.043,.095,.019),'iron')
            m.stud((x,floor+.043,z+s*.034),s*Z,.009)
        plate(m,(0,rail-.068,z+(-.023 if z==a else .023)),Z*(-1 if z==a else 1),.067)


def ore_wain(m):
    a,b,fl=-.884,-.149,.401
    platform(m,.231,a,b,fl,True)
    for i in (0,1):
        for s in (-1,1):
            wheel(m,f'Axle{i}.{s}',True)
        pivot=m.pivot[f'Axle{i}.1']
        m.tube([pivot,-pivot*X+pivot*(Y+Z)],.039,'iron',12)
        for x in [-.162,.162]:
            m.spar((x,pivot[1],pivot[2]),(x,fl-.023,pivot[2]),.061,.089,'iron')
            m.spar((x,pivot[1]+.034,pivot[2]),(x,fl-.037,pivot[2]+(.125 if i else -.125)),.032,.031,'oak')
    yoke(m,b,fl,True)
    # A coarse heap, not pebbles floating above an empty tray.
    m.block((0,fl+.111,(a+b)/2),(.441,.219,.696),'stone')
    for i in range(6):
        for k in range(4):
            center=np.array([.108*(k-1.5),fl+.234+.035*(1-abs(k-1.5)),
                             a+.066+i*.118])+m.rng.random(3)*.011
            radius=m.rng.uniform(.057,.078)
            rough=m.rng.uniform(.84,1.21,(4,7,1))
            poly=[]
            for j,(height,r) in enumerate([(-1,.42),(-.27,.98),(.36,.89),(.78,.42)]):
                angle=np.arange(7)*tau/7+j*.27
                poly.append(center+radius*rough[j]*np.stack([r*np.cos(angle),np.full(7,height),-r*np.sin(angle)],axis=1))
            m.grid([np.vstack([layer,layer[:1]]) for layer in poly],'stone',seam=True)
            for k in range(7):
                m.add([poly[-1][k],poly[-1][(k+1)%7],center+Y*radius*.92],
                      [[0,1,2]],[[0,0],[.17,0],[0,.16]],'stone')
    for z in [a+.103,b-.103]:
        m.tube(cloth_arc((-.245,fl+.25,z),(0,fl+.422,z),(.245,fl+.25,z)),.009,'cord',7)


def jar(m,p,r,h,mat='enamel'):
    profile=[(0,.56),(.09,.74),(.41,1.),(.66,.93),(.82,.49),(.95,.42),(1,.55)]
    m.turn(p,Y,[(f*h,w*r) for f,w in profile],mat,15)
    m.ring(p+Y*h*.63,Y,r*.97,.018,.011,'bronze',16)
    m.turn(p,Y,[(h-.007,r*.57),(h+.013,r*.53)],'cord',12)
    for s in (-1,1):
        m.tube(cloth_arc(p+Y*h*.90+X*s*r*.4,p+Y*h*.88+X*s*r*1.4,
                         p+Y*h*.56+X*s*r*.91,8),.009,mat,6)


def bale(m,center,w,h,d,mat):
    m.block(center,(w,h,d),mat,.23)
    x,y,z=center
    for s in (-1,1):
        xp=x+w*.33*s
        m.block((xp,y+h/2,z),(.021,.013,d),'cord')
        for side in (-1,1):
            m.block((xp,y,z+d*.5*side),(.021,h,.012),'cord')


def cask(m,p,r,h):
    m.turn(p,Y,[(f*h,w*r) for f,w in [(0,.81),(.3,.98),(.5,1.),(.7,.98),(1,.81)]],'honey',16)
    for f,w in [(.06,.88),(.33,1.),(.67,1.),(.94,.88)]:
        m.ring(p+Y*h*f,Y,r*w+.005,.018,.011,'iron',16)
    m.stud(p+Y*h+X*r*.39,Y,.015,'cedar')


def drape(m,z0,z1,y,w,h,material):
    """Felt cover across bent ash ribs; eaves have physical thickness."""
    profile=np.linspace(0,np.pi,21)
    rows=[]
    for j,z in enumerate(np.linspace(z0,z1,13)):
        pts=np.array([(w*cos(a),y+h*sin(a)-.009*abs(sin(j*tau/6)),z) for a in profile])
        rows.append(pts)
        if not j%3:
            m.tube(pts,.012,'cord' if j%6 else 'leather',6)
    m.grid(rows,material,full=True)
    inside=np.array(rows)
    inside[:,:,1]-=.006
    m.grid(inside,'canvas',flip=True)
    for j in (0,-1):
        m.grid([rows[j],inside[j]],'cedar',flip=j==-1)
    for k in (0,-1):
        m.grid([np.array(rows)[:,k],inside[:,k]],'cedar',flip=k==0)


def flag(m,base,h,l):
    x,y,z=base
    m.tube([base,(x,y+h,z)],.011,'cedar')
    m.stud((x,y+h,z),Y,.022)
    rows=[]
    for t in np.linspace(0.,1.,13):
        rows.append([(x+.033*sin(t*7)-.012*t*u,y+h-.033-.16*u-.042*t*t,z-l*t) for u in (0,.5,1.)])
    m.grid(rows,'team')
    m.grid(np.array(rows)+X*.001,'team',flip=True)


def train(m):
    # Pendulating panniers and their contents move together, never crossing the spine.
    m.bone='Withers'
    for z in (-.438,-.056):
        m.tube(cloth_arc((-.306,.763,z),(0,1.56,z),(.306,.763,z)),.021,'leather',8)
    m.block((0,1.059,-.287),(.345,.134,.47),'brocade',.33)
    for i,d in enumerate([-.407,-.191]):
        bale(m,(0,1.188,d),.403,.145,.214,'team' if i else 'canvas')
    m.tube([(0,.841,-.544),(0,1.528,-.544)],.014,'cedar')
    m.bone='MerchantSign'
    m.ring((0,1.42,-.543),Z,.115,.031,.015,'bronze',24)
    m.tube([(0,1.42,-.558),(0,1.42,-.528)],.101,'team',20)
    for side in (1,-1):
        plate(m,(0,1.42,-.543+.015*side),Z*side,.059)
    for side in (-1,1):
        m.bone='PannierL' if side==-1 else 'PannierR'
        p=m.pivot[m.bone]
        x,y,z=p+np.array([side*.075,-.21,0])
        for j in range(12):
            m.block((x,y-.147+j*.026,z),(.205,.025,.375),'cord' if j%3 else 'brocade',.3)
        for j in range(10):
            m.block((x+side*.103,y,z+(j-4.5)*.037),(.017,.315,.015),'oak')
        for j in (-1,1):
            m.block((x+side*.12,y,z+j*.114),(.022,.35,.034),'leather')
            m.stud((x+side*.13,y+.115,z+j*.114),X*side,.018)
            m.tube(cloth_arc((x+side*.116,y+.149,z+j*.114),(x,y+.524,z+j*.114),
                             (side*.053,1.094,z+j*.082)),.016,'leather')
        m.block((x+side*.118,y,z),(.013,.218,.151),'team')
        plate(m,(x+side*.126,y,z),X*side,.051)
        for j in (-1,1):
            if side==1:
                jar(m,np.array([x,y+.12,z+j*.089]),.075,.173)
            else:
                m.turn((x-.08,y+.197,z+j*.084),X,[(0,.061),(.164,.061)],'brocade',18)
                m.ring((x-.077,y+.197,z+j*.084),X,.066,.017,.014,'cord',16)


def goods(m,fl):
    style=m.culture
    if style=='steppe_nomad':
        for s in (-1,1):
            for z in (-1.076,-.63,-.212):
                m.spar((s*.307,fl,z),(s*.307,fl+.425,z),.026,.034,'oak')
            m.block((s*.312,fl+.289,-.637),(.022,.266,.873),'brocade')
        drape(m,-1.122,-.162,fl+.399,.369,.224,'canvas')
        for i in (-1,1):
            bale(m,(0,fl+.182,-.641+i*.207),.516,.33,.385,'team')
        for z in (-.89,-.409):
            m.tube([(x,fl+y,z) for x,y in [(-.32,.115),(-.373,.41),(-.29,.55),(0,.647),(.29,.55),(.373,.41),(.32,.115)]],.013,'leather')
    elif style=='east_asia':
        for s in (-1,1):
            for z in (-1.01,-.648):
                m.block((s*.287,fl+.195,z),(.03,.39,.03),'enamel')
        drape(m,-1.06,-.582,fl+.357,.352,.15,'brocade')
        for j in range(2):
            bale(m,(0,fl+.085+j*.17,-.827),.488,.158,.323,'canvas')
        for j in range(3):
            bale(m,(0,fl+.055+j*.107,-.403),.502,.106,.325,['enamel','brocade','team'][j])
    elif style=='byzantine_med':
        # Olive-oil amphorae are kept upright in a divided cradle. The third
        # bay carries the port seal and a bolted coffer of folded silks.
        for j in range(2):
            for side in (-1,1):
                x,z=.138*side,-.876+j*.283
                jar(m,np.array([x,fl,z]),.111,.422,'enamel')
                m.ring((x,fl+.112,z),Y,.124,.028,.018,'cord',16)
            m.spar((-.32,fl+.239,z+.137),(.32,fl+.239,z+.137),.022,.039,'oak',up=Y)
        for x in (-.306,0,.306):
            m.spar((x,fl+.22,-1.031),(x,fl+.22,-.46),.021,.031,'honey')
        for x in (-.306,.306):
            for z in (-1.012,-.456):
                m.block((x,fl+.168,z),(.028,.267,.028),'enamel')
                m.stud((x,fl+.30,z),Y,.018)
        bale(m,(0,fl+.123,-.337),.531,.231,.199,'brocade')
        m.block((0,fl+.256,-.334),(.545,.035,.208),'team')
        plate(m,(0,fl+.275,-.334),Y,.063)
        flag(m,(-.29,fl+.127,-.562),.442,.259)
    elif style=='meso_sun':
        for i in range(2):
            for j in range(3):
                jar(m,np.array([.269*(i-.5),fl,-.909+j*.259]),.115,.35+.044*((i+j)%2))
        for z in [-.777,-.522]:
            m.tube([(-.32,fl+.186,z),(.32,fl+.186,z)],.012,'cord')
        flag(m,(-.291,fl+.14,-.755),.454,.253)
    elif style=='ironforge_guild':
        for j in (0,1):
            z=-.824+j*.379
            m.block((0,fl+.146,z),(.559,.291,.337),'cedar')
            for x in (-.212,.212):
                m.block((x,fl+.315,z),(.046,.027,.374),'iron')
                for k in (-1,1):
                    m.block((x,fl+.152,z+k*.177),(.046,.311,.021),'iron')
                    m.stud((x,fl+.33,z+.135*k),Y,.009)
            m.block((0,fl+.29,z),(.584,.031,.355),'team' if j else 'enamel')
        flag(m,(-.30,fl+.132,-.794),.384,.229)
    else:
        for side in (-1,1):
            cask(m,np.array([side*.14,fl,-.864]),.125,.36 if side==1 else .41)
        for j in range(2):
            bale(m,(0,fl+.092+.184*j,-.459),.527,.177,.393,'team' if j else 'brocade')
        for x in (-.194,.194):
            m.tube([(x,fl+.135,-1.045),(x,fl+.404,-.936),(x,fl+.395,-.452),(x,fl+.385,-.27),(x,fl+.135,-.212)],.012,'cord')


def make(m,steppe,ore):
    if ore:
        ore_wain(m)
    elif m.culture=='desert_oasis':
        train(m)
    else:
        a,b,fl=(-1.101,-.185,.415) if steppe else (-1.049,-.213,.505)
        platform(m,.317,a,b,fl)
        wheel(m,'WheelL')
        wheel(m,'WheelR')
        p=m.pivot['WheelR']
        m.tube([p,m.pivot['WheelL']],.049,'iron',12)
        for s in (-1,1):
            m.spar((s*.231,p[1],p[2]),(s*.231,fl-.025,p[2]),.077,.078,'cedar')
            for k in (-1,1):
                m.spar((s*.231,p[1]+.04,p[2]),(s*.231,fl-.042,p[2]+.15*k),.034,.039,'iron')
        yoke(m,b,fl)
        goods(m,fl)
