"""Frost coast: keel roofs of a fishing quay and an oath hall raised like a ship."""
from nordic_viking_keel import timber, keel, net, fish, shield
from nordic_lane import doorway, gable, light, lodge, pier, porch, sail, tun, wall
from nordic_lane_trades import firewood, hide, horn, skiff


def _post(k,x,y,base,z,w):
    k.box((x,y,(base+z)*.5),(w,w,z-base),'oak')
    k.drum((x,y,base),.965*w,.889*w,1.28*w,6,'quarry')
    k.box((x,y,z-w),(w*1.24,w*1.24,.65*w),'cut')


def _frame(k,at,w,d,z,bays=3):
    x,y,floor=at
    f,b=y-d*.5,y+d*.5
    h=z-floor
    left=x-w*.5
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
            if face==b and 0<i<bays:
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


def _drying(k,x,y,z,d,count):
    # Hanging racks run down the left wall, out in the wind.
    for v in [y-d*.5,y+d*.5]:
        for sign in [-1,1]:
            timber(k,(x+sign*.116,v,.032),(x-sign*.022,v,z+.056),.047,'cut')
    timber(k,(x,y-d*.57,z),(x,y+d*.57,z),.053,'oak')
    for i in range(count):
        v=y+d*((i+.5)/count-.5)
        timber(k,(x,v,z),(x,v,z-.093),.016,'linen')
        fish(k,x,v,z-.071,(.744+.092*(i%3))*min(z*1.31,1.21),True)


def _market(k):
    # Move the covered stores inland. The deep, unbroken front span takes two
    # working pitches at (.848,-.593) and (-1.25,-1.11), both at ground level.
    keel(k,(.074,.373,1.115),2.646,1.762,.861,.204,beast=.956,
         courses=4,boards=10,grass=4)
    wall(k,(1.194,1.084),(-1.034,1.084),.067,1.107,'oak')
    for x in [-1.034,1.194]:
        for y in [-.352,1.084]:
            pier(k,x,y,.107,1.112,.125)
            sign=1 if x<0 else -1
            timber(k,(x,y,.674),(x+.378*sign,y,1.058),.083,'cut')
            timber(k,(x,y,.714),(x,y+(.344 if y<0 else -.344),1.061),.081,'oak')
        timber(k,(x,-.444,1.093),(x,1.182,1.093),.142,'tar')
    for y in [-.352,1.084]:
        timber(k,(-1.148,y,1.045),(1.268,y,1.045),.134,'oak')
    pier(k,-.183,-.352,.092,1.121,.114)
    for x in [-.477,.582]:
        timber(k,(x,1.12,.084),(x,1.12,1.047),.085,'tar')
        timber(k,(x,.999,.376),(x,.766,.581),.068,'cut')
    k.box((.048,.899,.59),(1.515,.321,.057),'cut')
    for x in [-.399,-.039,.318]:
        k.crate(x,.918,.619,.329,.257,.248)
    _drying(k,-1.302,.311,1.012,1.487,5)
    # Hang the net on the end wall behind the porter, not across his hands.
    start=len(k.verts)
    net(k,0,0,1.013,1.104,.687)
    for i in range(start,len(k.verts)):
        a,b,c=k.verts[i]
        k.verts[i]=(1.211-b,.372+a,c)
    for i in range(7):
        k.box((.067,-.453-i*.134,.055),(.376,.127,.033),'cut' if i%3 else 'oak')
    for x,y,r in [(-.661,.442,.224),(.533,.631,.197),(.907,.534,.169)]:
        tun(k,x,y,.034,r)
    k.crate(-.614,.034,.034,.471,.332,.298)
    sail(k,-.606,-.368,.867,.978,1.033,.20,'madder')
    skiff(k,-.583,-1.053,.864)
    _pennant(k,-.186,-1.352,.805,.196,.281)
    timber(k,(1.194,-.372,1.028),(1.194,-.541,1.028),.045,'cut')
    _pennant(k,1.194,-.507,1.028,.241,.364)
    # The salt merchant's open bench leaves the right pitch facing the road.
    for x in [.39,1.19]:
        for y in [-1.253,-1.043]:
            timber(k,(x,y,.041),(x,y,.271),.058,'tar')
    k.box((.792,-1.144,.285),(.953,.367,.063),'cut')
    for x in [.537,.874]:
        k.drum((x,-1.146,.318),.112,.16,.119,8,'oak')
        k.dome((x,-1.146,.437),.153,.109,8,'snow',rings=2)
    tun(k,1.297,-.893,.034,.173)
    k.pot(1.152,-1.138,.317,.101,.223,'sill')


def _flue(k,x,y,z,w):
    k.box((x,y,z-.269),(w,w,.526),'quarry')
    k.box((x,y,z-.122),(w+.055,w+.055,.055),'sill')
    k.box((x,y,z-.022),(w+.03,w+.03,.028),'fossil')
    k.box((x,y,z-.003),(w*.679,w*.679,.011),'shade')


def _steps(k,x,front,width,base,n=3):
    for i in range(n):
        h=(base-.034)*(1-i/n)
        k.box((x,front-.101*i,.031+h*.5),(width,.106,h),'quarry')
        k.box((x,front-.101*i,.035+h),(width+.024,.115,.019),'cut')


def _croft(k):
    # Low turf croft. A windbreak of split billets screens the lee of the door.
    lodge(k,-.619,.729,-.278,.608,.077,.704)
    doorway(k,.052,-.336,.037,.351,.554)
    timber(k,(-.191,-.298,.609),(-.191,-.422,.609),.041,'tar')
    _pennant(k,-.191,-.403,.609,.171,.315)
    _drying(k,-.836,.066,.683,.811,4)
    light(k,-.433,-.322,.221,.184,.218)
    firewood(k,.583,-.582,.027)
    for x in [.328,.842]:
        pier(k,x,-.705,.078,.516,.059)
        timber(k,(x,-.705,.367),(x,-.424,.592),.043,'cut')
    for i in range(7):
        x=.249+i*.098
        timber(k,(x,-.281,.671),(x,-.823,.499),.094,'moss_tile' if i%3 else 'tar')
    timber(k,(.19,-.804,.484),(.905,-.804,.484),.061,'cut')
    _flue(k,.532,.247,1.374,.18)
    k.pot(-.354,-.752,.034,.122,.238,'clay')
    k.box((.052,-.543,.062),(.418,.333,.054),'oak')


def _brew(k):
    # Shorten the heated room. A deep end porch meets the open mash house
    # beneath the long, low extension of the west slope.
    lodge(k,-.343,.607,-.304,.717,.101,.839)
    doorway(k,.109,-.362,.053,.399,.637)
    porch(k,.109,-.319,-.711,.959,.083,.841)
    _pennant(k,.582,-.756,.792,.233,.392)
    light(k,-.387,.219,.323,.295,.265,True)
    for y in [-.483,.595]:
        pier(k,-.853,y,.082,.692,.08)
        timber(k,(-.853,y,.446),(-.633,y,.768),.059,'cut')
    timber(k,(-.87,-.568,.667),(-.87,.698,.667),.083,'oak')
    for i in range(9):
        y=-.565+.143*i
        for row in range(2):
            x=-.367-row*.289
            z=.987-.147*row
            k.sheet([(x,y,z),(x-.297,y,z-.129),(x-.297,y+.14,z-.129),(x,y+.14,z)],
                    'slate' if (i+row)%4 else 'moss_tile')
        if not i%2:
            timber(k,(-.372,y,.951),(-.955,y,.642),.049,'tar')
    timber(k,(-.938,-.595,.674),(-.938,.736,.674),.066,'cut')
    tun(k,-.602,-.631,.034,.215,True)
    tun(k,-.648,.398,.034,.165)
    k.pot(-.674,-.117,.034,.118,.257,'clay')
    _flue(k,.404,.431,1.664,.189)


def _smoke(k):
    # A gabled fish kiln projects a full bay. Its chimney rises directly out
    # of the smoking chamber; the opposite stall is just sailcloth and salt.
    lodge(k,-.654,.744,-.183,.687,.087,.937)
    doorway(k,.057,-.238,.086,.346,.69)
    _steps(k,.057,-.389,.383,.105,2)
    gable(k,-.491,-.819,-.041,.394,.703,.394,'moss_tile')
    for x in [-.79,-.208]:
        pier(k,x,-.714,.143,.755,.077)
        front,back=(-.19,-.703) if x<-.491 else (-.703,-.19)
        wall(k,(x,front),(x,back),.131,.704,'oxblood')
    k.box((-.491,-.462,.169),(.655,.579,.261),'sill')
    k.box((-.491,-.482,.486),(.539,.254,.408),'shade')
    for i in range(3):
        x=-.645+i*.15
        fish(k,x,-.673,.682,.635+.036*i)
        timber(k,(x,-.673,.658),(x,-.673,.761),.018,'linen')
    timber(k,(-.754,-.673,.739),(-.222,-.673,.739),.045,'tar')
    for z in [.222,.315]:
        timber(k,(-.834,-.762,z),(-.164,-.762,z),.055,'oak')
    _flue(k,-.491,-.466,1.395,.196)
    _pennant(k,-.196,-.859,.685,.163,.302)
    sail(k,.616,-.238,.605,.589,.865,.184,'reed')
    tun(k,.57,-.553,.034,.188)
    k.pot(.777,-.357,.034,.102,.176,'clay')


def _trapper(k):
    # Projecting sleeping loft. Its lower floor is carried on brackets rather
    # than extending the wall to grade; logs are stored in the dry below.
    lodge(k,-.566,.389,-.219,.746,.265,1.077,'oxblood')
    doorway(k,-.103,-.279,.265,.41,.696)
    porch(k,-.103,-.233,-.568,.941,.265,1.076)
    _steps(k,-.103,-.626,.556,.265)
    _pennant(k,.367,-.616,1.005,.216,.391)
    horn(k,-.103,-.623,1.059)
    for y in [-.262,.48]:
        timber(k,(-.552,y,.164),(-.819,y,.453),.085,'oak')
        timber(k,(-.557,y,.427),(-.921,y,.427),.081,'cut')
        timber(k,(-.868,y,.424),(-.868,y,.937),.066,'tar')
    wall(k,(-.846,.486),(-.846,-.271),.453,.907,'oak')
    wall(k,(-.849,-.271),(-.493,-.271),.453,.907,'oak')
    wall(k,(-.497,.486),(-.846,.486),.453,.907,'oak')
    light(k,-.889,.108,.511,.307,.262,True)
    start=len(k.verts)
    gable(k,0,-.937,-.372,.459,.903,.385,'umber_tile')
    for i in range(start,len(k.verts)):
        a,b,c=k.verts[i]
        k.verts[i]=(b,.108-a,c)
    firewood(k,-.773,-.137,.027)
    hide(k,.686,-.464,.148,.43,.668)
    tun(k,.691,.405,.034,.182)
    _flue(k,-.389,.395,1.781,.182)


def _freeholder(k):
    # A taller hall with a balustraded winter gallery and a shielded entrance.
    lodge(k,-.693,.693,-.125,.712,.295,1.183,'oxblood')
    doorway(k,0,-.183,.295,.384,.715)
    porch(k,0,-.122,-.607,.729,.295,1.089)
    _steps(k,0,-.689,.537,.295)
    gable(k,0,-.816,.087,.489,1.067,.473,'slate')
    shield(k,0,-.854,1.228,.14,'wine')
    for side in [-1,1]:
        x=side*.603
        light(k,side*.479,-.166,.543,.23,.314)
        pier(k,side*.811,-.507,.26,1.191,.077)
        k.box((x,-.339,.257),(.519,.504,.079),'oak')
        timber(k,(side*.819,-.59,1.135),(side*.819,.113,1.135),.083,'tar')
        timber(k,(side*.759,-.513,1.132),(side*.375,-.513,1.132),.084,'cut')
        timber(k,(side*.423,-.621,1.163),(side*.889,-.621,1.163),.062,'cut')
        for i in range(5):
            u=side*(.482+.089*i)
            k.beam((u,-.263,1.269),(u,-.638,1.192),.087,.041,'slate' if i==2 else 'coal')
        timber(k,(side*.806,-.529,.876),(side*.639,-.253,1.148),.082,'cut')
        for i in range(4):
            u=side*(.447+.108*i)
            timber(k,(u,-.559,.264),(u,-.559,.495),.041,'oak')
        timber(k,(side*.391,-.56,.499),(side*.865,-.56,.499),.067,'cut')
    _flue(k,.489,.286,1.95,.213)
    tun(k,-.673,-.757,.034,.154)
    k.pot(.641,-.735,.034,.143,.254,'celadon')
    _pennant(k,-.364,-.686,.967,.216,.417)
    light(k,-.741,.272,.509,.341,.324,True)


def _house(k,variant):
    # Preserve the door axis, height envelope and the five live smoke sockets.
    fit,x,y,eaves,length,width,rise,sweep,along,beast={
        'tier1': (_croft,.052,.138,.704,1.657,1.306,.531,.127,False,.479),
        '': (_brew,.109,.058,.839,1.691,1.396,.637,.135,True,.551),
        'v2': (_smoke,.057,.238,.937,1.741,1.279,.612,.139,False,.513),
        'v3': (_trapper,-.103,.122,1.077,1.531,1.386,.637,.141,True,.590),
        'tier3': (_freeholder,0,.229,1.183,1.676,1.293,.631,.103,False,.608),
    }[variant]
    start=len(k.mats)
    keel(k,(x,y,eaves),length,width,rise,sweep,north=along,beast=beast,
         tail=variant!='tier1',courses=4,boards=8,grass=5 if variant in ['tier1','v2'] else 2,plain=True)
    if variant=='tier1':
        # Low crofts still use turf; reserve slate for the upper repairs.
        for i in range(start,len(k.mats)):
            if k.mats[i]=='coal':
                k.mats[i]='moss_tile'
    fit(k)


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
