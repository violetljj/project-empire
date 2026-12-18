"""Frost coast: keel roofs of a fishing quay and an oath hall raised like a ship."""
from nordic_viking_keel import timber, keel, net, fish, shield


def _post(k,x,y,base,z,w):
    k.box((x,y,(base+z)*.5),(w,w,z-base),'oak')
    k.drum((x,y,base),.965*w,.889*w,1.28*w,6,'quarry')
    k.box((x,y,z-w),(w*1.24,w*1.24,.65*w),'cut')


def _frame(k,at,w,d,z,bays=3,market=False):
    x,y,floor=at
    f,b=y-d*.5,y+d*.5
    h=z-floor
    left=x-w*.5
    if market:
        k.box((x,b-.04,floor+h*.5),(w,.09,h),'tar')
        k.box((x+w*.5-.04,y+d*.13,floor+h*.5),(.09,d*.74,h),'oak')
        for i in range(10):
            u=x+w*((i+.5)/10-.5)
            k.box((u,b-.096,floor+h*.49),(.205,.026,h*.9),'tar' if i%3 else 'oak')
    else:
        k.box((x,y,floor+h*.48),(w,d,h*.96),'tar')
        for j in range(6):
            k.box((x,f-.018,floor+h*(j+.5)/6),(w,.05,h*.15),'oak' if j%4 else 'tar')
            k.box((left-.018,y,floor+h*(j+.5)/6),(.05,d,h*.15),'oak' if j%4 else 'tar')
    size=min(.122,w*.074)
    for face in [f,b]:
        k.box((x,face,z-.035),(w+.133,.143,.114),'oak')
        k.box((x,face-.016,z-.102),(w+.128,.127,.049),'cut')
        for i in range(bays+1):
            u=left+i*w/bays
            if not market and face==b and 0<i<bays:
                timber(k,(u,face,floor),(u,face,z),size*.92)
                continue
            _post(k,u,face,floor,z,size)
            for sign in [-1,1]:
                if 0<=i+sign<=bays:
                    span=min(.314,h*.293)
                    timber(k,(u,face,z-span-.1),(u+sign*span,face,z-.092),size*.612,'cut')
    for side in [-1,1]:
        u=x+side*w*.5
        k.box((u,y,z-.058),(.112,d+.111,.117),'oak')
        if not market:
            k.box((u,y,floor+.051),(.147,d,.111),'cut')
            for t in [-.222,.222]:
                k.box((u,y+t*d,floor+h*.5),(.14,.084,h),'oak')


def _pennant(k,x,y,z,w,h):
    timber(k,(x-w*.69,y,z),(x+w*.69,y,z),.033,'cut')
    for i in range(4):
        def pt(a,drop):
            t=a/4
            return (x+(t-.5)*w,y-(.03 if a%2 else 0)-drop*.051,
                    z-h*drop+abs(2*t-1)*w*.304*drop)
        k.sheet([pt(i,0),pt(i,.91),pt(i+1,.91),pt(i+1,0)],'team')
        k.sheet([pt(i,.91),pt(i,1),pt(i+1,1),pt(i+1,.91)],'honey')


def _cask(k,x,y,z,r):
    h=r*2.11
    k.drum((x,y,z),r*.853,r,h*.45,9,'cut')
    k.drum((x,y,z+h*.45),r,r*.864,h*.55,9,'oak')
    for i,t in enumerate([.119,.612]):
        k.drum((x,y,z+t*h),r*(.93+i*.061),r*(.966+i*.02),h*.106,9,'iron')


def _drying(k,x,y,z,d,count):
    # Hanging racks run down the left wall, out in the wind.
    for v in [y-d*.5,y+d*.5]:
        for sign in [-1,1]:
            timber(k,(x+sign*.116,v,.058),(x-sign*.022,v,z+.056),.047,'cut')
    timber(k,(x,y-d*.57,z),(x,y+d*.57,z),.053,'oak')
    for i in range(count):
        v=y+d*((i+.5)/count-.5)
        timber(k,(x,v,z),(x,v,z-.093),.016,'linen')
        fish(k,x,v,z-.071,(.744+.092*(i%3))*min(z*1.31,1.21),True)


def _market(k):
    _frame(k,(.074,.155,.035),2.198,1.754,1.114,market=True)
    keel(k,(.074,.155,1.115),2.646,2.077,.861,.204,beast=.956,
         courses=5,boards=12,grass=8)
    _drying(k,-1.302,.089,1.044,1.667,6)
    net(k,.812,-.857,1.028,.732,.679)
    timber(k,(.385,-.861,1.051),(1.242,-.861,1.051),.054,'oak')
    for x in [.44,1.173]:
        timber(k,(x,-.72,1.073),(x,-.914,1.051),.053,'cut')
    for i in range(7):
        k.box((.07,-.414-i*.133,.066),(.684,.127,.038),'cut' if i%3 else 'oak')
    for x,y,r in [(-.62,.39,.245),(.468,.487,.218),(.871,.216,.174),(1.256,-1.052,.168)]:
        _cask(k,x,y,.051,r)
    k.crate(-.708,-1.07,.049,.738,.462,.323)
    k.crate(-.978,-.269,.049,.317,.413,.29)
    k.crate(.638,-1.189,.049,.418,.307,.243)
    k.drum((.639,-1.196,.282),.121,.152,.125,9,'cut')
    k.dome((.639,-1.196,.407),.139,.093,8,'snow',rings=2)
    # A tray of the day's catch, laid on the plank ends.
    for i in range(5):
        x=-.956+i*.126
        first=len(k.verts)
        fish(k,x,-.888,.416,.673+.038*(i%2))
        for j in range(first,len(k.verts)):
            u,v,w=k.verts[j]
            k.verts[j]=(u,-.888+w-.416,.405-v-.888)
    k.pot(1.126,-1.321,.054,.117,.248,'sill')
    _pennant(k,-.298,-.786,.983,.249,.493)
    _pennant(k,-.937,-.782,1.015,.175,.317)
    k.box((-.533,-1.361,.117),(.219,.147,.121),'reed')


def _flue(k,x,y,z,w):
    k.box((x,y,z-.269),(w,w,.526),'quarry')
    k.box((x,y,z-.122),(w+.055,w+.055,.055),'sill')
    k.box((x,y,z-.022),(w+.03,w+.03,.028),'fossil')
    k.box((x,y,z-.003),(w*.679,w*.679,.011),'shade')


def _lean(k,x,y,z,w,run,fall,mat='tar',side=False):
    def p(a,b,c):
        return (x-b,y+a,c) if side else (x+a,y-b,c)
    for i in range(5):
        a,b=w*(i/5-.5),w*((i+1)/5-.5)
        pts=[p(a,0,z),p(a,run,z-fall),p(b,run,z-fall),p(b,0,z)]
        k.sheet(pts,'oak' if i==2 else mat)
        timber(k,pts[0],pts[1],.029,'tar')
    timber(k,p(-w*.5,run,z-fall),p(w*.5,run,z-fall),.067,'cut')
    for sign in [-1,1]:
        a=sign*w*.413
        timber(k,p(a,run*.84,.046),p(a,run*.84,z-fall*.84),.066,'oak')


def _steps(k,x,front,width,base,n=3):
    for i in range(n):
        h=(base-.034)*(1-i/n)
        k.box((x,front-.101*i,.031+h*.5),(width,.106,h),'quarry')
        k.box((x,front-.101*i,.035+h),(width+.024,.115,.019),'cut')


def _woodpile(k,x,y,z):
    for j,count in enumerate([4,3,2]):
        for i in range(count):
            a=x+.104*(i-(count-1)*.5)
            h=z+.055+.091*j
            timber(k,(a,y+.136,h),(a,y-.144,h),.103,'oak')
            k.panel([(a+u,y-.146,h+v) for u,v in
                     [(-.043,-.043),(.043,-.043),(.043,.043),(-.043,.043)]],
                    'cut' if (i+j)%3 else 'reed')


def _house(k,variant):
    # floor, wall height, ridge, swept crest, longitudinal axis.
    params={
        'tier1': (.052,.138,.037,1.657,1.306,.704,.531,.127,False,.479),
        '': (.109,.058,.053,1.691,1.396,.839,.637,.135,True,.551),
        'v2': (.057,.238,.086,1.741,1.279,.937,.612,.139,False,.513),
        'v3': (-.103,.122,.265,1.531,1.386,1.077,.637,.141,True,.590),
        'tier3': (0,.229,.295,1.676,1.293,1.183,.631,.103,False,.608),
    }
    x,y,base,length,width,eaves,rise,sweep,along,beast=params[variant]
    w,d=(width*.758,length*.846) if along else (length*.831,width*.732)
    f=y-d*.5
    if base>.05:
        k.box((x,y,.03+(base-.029)*.5),(w+.117,d+.093,base-.029),'sill')
    _frame(k,(x,y,base),w,d,eaves,1 if along else 3)
    grass=5 if variant in ['tier1','v2'] else 2
    keel(k,(x,y,eaves),length,width,rise,sweep,north=along,beast=beast,
         tail=variant!='tier1',courses=4,boards=8,grass=grass,plain=True)
    door_w=.414 if along else .366
    k.door(x,f-.061,base,door_w,min(.706,eaves-base-.118))
    if variant!='tier3':
        _pennant(k,x+door_w*.84,f-.073,eaves-.087,.196,.332)
    if variant=='tier1':
        _drying(k,-.796,.011,.694,.899,4)
        _woodpile(k,.568,-.593,.052)
        _lean(k,.483,-.316,.584,.584,.506,.173,'moss_tile')
        _flue(k,.532,.247,1.374,.18)
        k.pot(-.43,-.636,.049,.105,.188,'clay')
    elif not variant:
        _lean(k,-.346,.195,.911,1.131,.593,.337,'slate',True)
        _woodpile(k,-.683,-.188,.051)
        _cask(k,-.749,.332,.049,.141)
        _flue(k,.404,.431,1.664,.189)
        k.box((x,f-.188,.061),(.611,.229,.061),'cut')
    elif variant=='v2':
        # An offset smokehouse faces the street rather than copying the long roof.
        k.box((-.509,-.476,.41),(.534,.611,.736),'oak')
        k.roof((-.509,-.471,.748),.699,.801,.42,'coal','cut',axis='y')
        k.window(-.509,-.79,.367,.282,.252,'cut')
        _flue(k,-.491,-.466,1.395,.196)
        _cask(k,.553,-.657,.054,.167)
        _lean(k,.463,-.204,.831,.697,.518,.157,'oak')
        k.shrub(.787,-.679,.054,.149,'straw')
        _steps(k,.057,-.375,.351,base,1)
    elif variant=='v3':
        # An elevated loft with a beam-end drying cage.
        _steps(k,x,f-.088,.586,base)
        _drying(k,-.81,.106,.811,1.084,4)
        k.box((.562,.281,.493),(.516,.867,.913),'oxblood')
        k.roof((.579,.273,.935),.751,1.013,.327,'slate','tar')
        k.window(.606,-.151,.494,.232,.268,'cut')
        _cask(k,.63,-.466,.053,.164)
        _flue(k,-.389,.395,1.781,.182)
    else:
        _steps(k,0,-.692,.633,base)
        k.box((0,-.421,.171),(.826,.472,.241),'quarry')
        k.roof((0,-.458,.984),.931,.797,.402,'slate','cut',axis='y')
        for sign in [-1,1]:
            _post(k,sign*.346,-.609,base,.983,.091)
            k.window(sign*.476,f-.069,.522,.233,.303,'cut')
        _flue(k,.489,.286,1.95,.213)
        _cask(k,-.684,-.65,.052,.186)
        _woodpile(k,.671,-.649,.049)
        _pennant(k,-.346,-.675,.933,.215,.398)
        k.sheet([(-.433,-.831,.983),(.433,-.831,.983),(0,-.831,1.383)],'tar')
        shield(k,0,-.836,1.109,.127,'wine')


def _brazier(k,x,y,h):
    k.drum((x,y,.034),.164,.133,h*.41,7,'quarry')
    k.drum((x,y,h*.41),.093,.077,h*.447,7,'oak')
    k.drum((x,y,h*.846),.083,.196,h*.165,7,'iron')
    k.drum((x,y,h),.148,.082,.125,6,'amber')
    for dx in [-.068,.026]:
        k.drum((x+dx,y,h+.084),.069,0,.157+(dx+.06)*.87,5,'straw')


def _gallery(k,x,y,z,d,side,tier):
    # The public benches read as the lower hull of the great ship.
    eaves=z-.366
    v=x+side*.504
    k.box((x+side*.245,y,.177),(.61,d,.265),'sill')
    for i in range(5):
        u=y+d*(i*.217-.434)
        _post(k,v,u,.212,eaves,.121)
        if i<4:
            k.box((v,u+.109*d,.594),(.088,d*.223,.437),'oak')
            if side<0:
                shield(k,v-.037,u+.109*d,.609,.206,'oxblood' if i%2 else 'smoke',west=True)
    for j in range(2):
        lo,hi=.314*j,.314*(j+1)
        front=y-.545*d
        rear=y+.545*d
        h=z-.227*j
        a,b=x+side*lo,x+side*hi
        k.sheet([(a,front,h),(b,front,h-.227),(b,rear,h-.227),(a,rear,h)],'slate' if j else 'coal')
        timber(k,(b,front,h-.227),(b,rear,h-.227),.08,'tar')
        for i in range(7):
            t=front+(rear-front)*i/6
            timber(k,(a,t,h+.019),(b,t,h-.204),.043,'oak')
    if tier==2:
        for t in [-1,1]:
            timber(k,(v,y+t*.217*d,.866),(v,y+t*.434*d,eaves-.11),.067,'cut')


def _hall(k,variant):
    tier=['dark','feudal','castle'].index(variant)
    floor=[.201,.337,.449][tier]
    eaves=[1.286,1.737,2.101][tier]
    rise=[.948,1.121,1.338][tier]
    sweep=[.213,.24,.292][tier]
    width=[2.613,2.445,2.517][tier]
    length=[3.298,3.317,3.394][tier]
    c=.149
    w,d=width*.818,length*.829
    f=c-d*.5
    k.box((0,c,.031+(floor-.027)*.5),(w+.198,d+.159,floor-.027),'quarry')
    _frame(k,(0,c,floor),w,d,eaves)
    keel(k,(0,c,eaves),length,width,rise,sweep,north=True,beast=[.91,1.066,1.151][tier],
         courses=5,boards=11,grass=4)
    k.door(0,f-.061,floor,.609,.892 if not tier else 1.061)
    _steps(k,0,f-.158,1.024,floor,3+tier)
    shield(k,0,c-length*.446-.167,eaves+.313,.265 if not tier else .287,'oxblood')
    for side in [-1,1]:
        u=w*.5*side
        if tier:
            _gallery(k,u,c,eaves-.202,d,side,tier)
        else:
            for i in range(4):
                if side<0:
                    shield(k,u-.09,c+(i-1.5)*.597,.738,.211,'wine' if i%2 else 'smoke',True)
            k.box((u+side*.228,c,.154),(.371,d+.109,.242),'sill')
        _brazier(k,side*1.317,-1.579,.694+tier*.114)
        _pennant(k,side*.687,f-.112,eaves-.187,.368,.514+tier*.172)
    if tier:
        # A covered stepped entry cuts into the nave, beneath the oath shield.
        roof_z=1.431 if tier==1 else 1.645
        k.roof((0,-1.401,roof_z),1.221,.894,.496,'coal','cut',axis='y')
        k.sheet([(-.604,-1.819,roof_z),(.604,-1.819,roof_z),
                 (0,-1.819,roof_z+.481)],'oak')
        timber(k,(0,-1.83,roof_z-.052),(0,-1.83,roof_z+.451),.077,'cut')
        for side in [-1,1]:
            _post(k,side*.536,-1.686,.07,roof_z,.126)
            timber(k,(side*.531,-1.675,roof_z-.293),(0,-1.846,roof_z+.218),.096,'cut')
    if tier==2:
        for side in [-1,1]:
            k.box((side*1.469,.995,1.172),(.609,.668,2.299),'tar')
            k.roof((side*1.469,.988,2.301),.801,.886,.649,'slate','cut',axis='y')
            k.window(side*1.469,.661,1.954,.298,.268,'cut')


def build(k,role,variant):
    if role=='market':
        _market(k)
    elif role=='house':
        _house(k,variant)
    else:
        _hall(k,variant)
