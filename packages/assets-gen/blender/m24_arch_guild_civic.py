"""The forge hamlet grows from an artisan's open hearth to a clock-governed guild court."""
from math import cos, pi, sin, tau
from building_craft import Joinery, barrel, pennant
from royal_masonry import opening, place, spun
from m18_w2_civ_landmarks_ironwork import banner, dressed, shingle_field, tube, turn
from m18_w2_civ_landmarks_ironfoundry import bolt, gear
from m24_arch_guild_civic_craft import (
    PAINT, GRANITE, SAND, SLATE, anvil, arched_panel, courses, forge, frame,
    logpile, pavers, slate, stack,
)


def tools(g,x,y,z,span):
    """Tool rack, a pair of tongs and a square cross-peen hammer."""
    g.bevel_box(x,y,z,span,.044,.055,'beamlight',.006)
    for i in range(4):
        xx=x+span*(i/5-.31)
        bolt(g,(xx,y-.023,z+.023),(0,-1,0),.010)
        g.stick((xx,y-.032,z+.015),(xx+.012,y-.034,z-.144),.014,'iron_band',n=6)
        if i%2:
            g.box(xx+.012,y-.037,z-.162,.065,.042,.041,'iron_cast')
        else:
            for s in (-1,1):
                g.stick((xx+.007,y-.036,z-.043),(xx+.010+s*.022,y-.037,z-.173),.010,'iron_band',n=6)


def steps(g,x,front,z,w,n,tread,riser,colors=GRANITE):
    for row in range(n):
        y=front+(row+.5)*tread
        cnt=max(2,round(w/.27))
        for j in range(cnt):
            g.bevel_box(x+w*((j+.5)/cnt-.5),y,z,w/cnt-.003,tread+.004,
                        (row+1)*riser,colors[(row+j)%4],.007)


def lean_roof(g,x,y,z,w,d,h,copper=False):
    """A true monoslope, high edge against the workshop wall and an exposed boxed eave."""
    def at(u,t): return (x+w*(t-.5),y+d*(u-.5),z+h*(1-t))
    face=[at(0,0),at(1,0),at(1,1),at(0,1)]
    g.rings([[(a,b,c-.042) for a,b,c in face],face],'forgebeam')
    if copper:
        for i in range(4):
            for j in range(2):
                a,b=i/4,(i+1)/4
                c,e=j/2,(j+1)/2
                dressed(g,[at(a,c),at(b,c),at(b,e),at(a,e)],(h,0,w),.008,
                        'iron_copper' if (i+j)%3 else 'iron_lip',.035)
            g.stick(at(i/4,0),at(i/4,1),.018,'iron_lip',n=6)
    else:
        shingle_field(g,at,lambda u,t:(h,0,w),max(4,round(w/.07)),max(7,round(d/.10)),SLATE,.010)
    start,end=at(0,1),at(1,1)
    g.stick(start,end,.046,'iron_copper',n=12)
    for i in range(8):
        yy=y+d*(i/8-.45)
        g.stick((start[0],yy,start[2]),(start[0],yy+.013,start[2]),.051,'iron_lip',n=10)


def house(g):
    x,y=-.175,.013
    w,d=1.17,1.41
    floor,eave,rise=.252,.955,.76
    pavers(g,x+.15,y,0,1.71,1.63,11,12,GRANITE)
    courses(g,x,y,.034,w,d,.218,3,.144)
    frame(g,x,y,floor,w,d,eave,rise)
    fy=y-d/2
    slate(g,x,y,eave,w+.12,d+.13,rise,12,15)
    gx=x-.245
    g.bevel_box(gx,fy-.047,.052,.355,.094,.82,'forgebeam',.014)
    for k in range(7):
        g.box(gx+.040*(k-3),fy-.098,.084,.038,.023,.736,
              'oakdoor' if k%3 else 'beamlight')
    for z in (.177,.712):
        g.box(gx,fy-.116,z,.295,.021,.023,'iron_cast')
        for xx in (-.113,.110): bolt(g,(gx+xx,fy-.129,z+.012),(0,-1,0),.013)
    turn(g,(gx+.096,fy-.135,.405),(0,-1,0),[(0,.029),(.021,.031),(.026,.016)],12,'iron_band')
    steps(g,gx,fy-.170,.046,.40,2,.059,.025)
    arched_panel(g,x+.235,fy-.064,.32,.393,.445)
    # The cottage's oxidised rectangular copper flue and belled rain cap.
    cx,cy=x-.325,y+.37
    g.bevel_box(cx,cy,.80,.163,.175,.926,'iron_copper',.014)
    for level in (.98,1.35,1.698):
        g.bevel_box(cx,cy,level,.184,.194,.029,'iron_lip',.006)
        for xx in (-.058,.058):
            bolt(g,(cx+xx,cy-.100,level+.014),(0,-1,0),.009)
    g.box(cx,cy,1.731,.137,.146,.033,'soot')
    spun(g,cx,cy,[(1.764,.118),(1.776,.126),(1.804,.109),(1.83,.081),(1.847,.028)],
         20,['iron_lip','iron_copper','iron_copper','iron_lip'])
    porch=x+w*.5+.19
    lean_roof(g,porch,y,.786,.53,1.38,.168)
    for yy in (y-.622,y+.575):
        g.bevel_box(porch+.194,yy,.043,.096,.096,.131,'block1',.009)
        g.box(porch+.194,yy,.171,.064,.068,.61,'forgebeam')
        g.stick((porch+.19,yy,.649),(porch+.035,yy,.827),.042,'forgebeam')
    tools_on_side=Joinery(); tools(tools_on_side,0,0,.63,.44)
    place(g,tools_on_side,x+w/2+.036,y-.04,0,pi/2)
    layers=Joinery(); logpile(layers,0,0,.052)
    place(g,layers,porch-.06,y+.26,0,pi/2)
    tube(g,[(porch+.263,y-.61,.79),(porch+.266,y-.63,.74),(porch+.24,y-.63,.69),
            (porch+.24,y-.63,.096),(porch+.288,y-.63,.07)],.016,'iron_copper')
    g.stick((porch+.18,y-.62,.69),(porch+.37,y-.62,.69),.019,'iron_band',n=8)
    banner(g,porch+.30,y-.62,.679,.128,.201)


def town_dark(g):
    x,y=-.07,.14
    w,d,eave,rise=2.11,2.43,1.37,.94
    floor=.36
    pavers(g,0,0,0,3.43,3.33,17,17,GRANITE)
    courses(g,x,y,.045,w+.104,d+.115,floor-.045,4,.20)
    frame(g,x,y,floor,w,d,eave,rise,open_front=True)
    fy=y-d/2
    slate(g,x,y,eave,w+.22,d+.19,rise,14,20,straps=True)
    for s in (-1,1):
        xx=x+s*w*.46
        g.bevel_box(xx,fy,floor-.018,.179,.174,.137,'iron_band',.013)
        for zz in (floor+.05,eave-.044):
            bolt(g,(xx,fy-.095,zz),(0,-1,0),.021)
        face=Joinery()
        for wpos in (-.55,.18,.86):
            arched_panel(face,wpos,0,.68,.279,.401)
        place(g,face,x+s*(w/2+.048),y,0,s*pi/2)
    steps(g,x,fy-.455,.049,1.55,5,.088,.060)
    for s in (-1,1):
        for j in range(5):
            g.bevel_box(x+s*.839,fy-.421+j*.089,.05,.130,.091,.095+j*.060,'block1',.014)
    # A dark cut-steel anvil silhouette, bolted to the ochre gable.
    poly=[(-.24,.091),(.24,.091),(.22,.056),(.08,.019),(.068,-.045),
          (.142,-.090),(-.112,-.090),(-.069,-.043),(-.082,.012),(-.177,.037)]
    g.front([(x+xx,eave+.222+zz) for xx,zz in poly],fy-.060,.034,'iron_cast')
    anvil(g,x,fy+.13,floor,1.44)
    bench=fy+.60
    g.box(x,bench+.372,floor,w-.108,.064,eave-floor-.035,'forgebeam')
    for i in range(21):
        g.box(x+(i-10)*.094,bench+.334,floor+.025,.091,.025,eave-floor-.085,
              'beamlight' if i%4==0 else 'oakdoor')
    for side in (-1,1):
        arched_panel(g,x+side*.74,bench+.312,floor+.324,.306,.406)
    for s in (-1,1):
        for yy in (bench,bench+.28):
            g.box(x+s*.515,yy,floor,.074,.081,.332,'forgebeam')
    g.bevel_box(x,bench+.143,floor+.308,1.20,.393,.064,'beamlight',.011)
    tools(g,x,bench+.323,floor+.855,.835)
    for wx in (-.66,.64): barrel(g,x+wx,bench+.25,floor,.104,.281)
    stack(g,-1.232,.988,.047,2.49,.218,cap=True)
    bayx,bayy=1.294,-.335
    forge(g,bayx,bayy,.055,.69)
    lean_roof(g,bayx,bayy,.845,.814,1.205,.274,True)
    for yy in (bayy-.54,bayy+.54):
        g.box(bayx+.356,yy,.05,.086,.085,.795,'beamlight')
    for j in range(2): logpile(g,1.26,.51+j*.25,.05,3)
    pennant(g,x+.75,fy-.04,eave+.285,.466,.303)


def rotary_clock(g,x,y,z,r,yaw):
    face=Joinery()
    face.stick((0,.014,0),(0,-.024,0),2*r,'soot',n=48)
    turn(face,(0,-.029,0),(0,-1,0),[(0,r),(.014,r*1.015),(.031,r*.968),(.020,r*.927)],48,'hall_brass')
    gear(face,0,-.034,0,r*.78)
    for j in range(12):
        a=tau*j/12
        face.stick((.83*r*cos(a),-.070,.83*r*sin(a)),(.92*r*cos(a),-.070,.92*r*sin(a)),
                   .014,'hall_brass',n=4)
    for a,length in ((2.23,.76),(.46,.58)):
        face.stick((0,-.120,0),(r*length*cos(a),-.120,r*length*sin(a)),.024,'iron_lip',.012)
    place(g,face,x,y,z,yaw)


def copper_spire(g,x,y,z,w,h):
    square=[(-1,-1),(1,-1),(1,1),(-1,1)]
    levels=[(0,.51),(.11,.42),(.35,.27),(.69,.105),(1,.017)]
    loops=[[(x+sx*w*r,y+sy*w*r,z+h*t) for sx,sy in square] for t,r in levels]
    g.rings(loops,'iron_copper')
    for j in range(4):
        for k in range(3):
            u=k/3
            pts=[]
            for loop in loops:
                a,b=loop[j],loop[(j+1)%4]
                pts.append(tuple(left*(1-u)+right*u for left,right in zip(a,b)))
            tube(g,pts,.009,'iron_lip',6)
    for sx,sy in square:
        spun(g,x+sx*w*.483,y+sy*w*.483,[(z-.01,.029),(z+.072,.027),(z+.098,.039),
                 (z+.133,.019),(z+.183,.003)],8,['sand0','hall_brass','hall_brass','hall_brass'])
    pennant(g,x,y,z+h,.195,.258)


def wing(g,x):
    depth=1.84; mid=-.105; span=.49
    g.box(x,mid,.125,span,.085,.70,'towerstone')
    for s in (-1,1):
        arc=Joinery()
        for i in range(3):
            opening(arc,(i-1)*.588,0,.134,.228,.367,.218,.065,.082)
        place(g,arc,x+s*span/2,mid,0,s*pi/2)
    for yy in (mid-depth/2,mid+depth/2):
        opening(g,x,yy,.131,.158,.367,.184,.067,.094)
    g.bevel_box(x,mid,.753,span+.159,depth+.137,.093,'sand1',.012)
    slate(g,x,mid,.838,.70,depth+.176,.255,4,13,.270)


def waterwheel(g,x,y,z,r):
    for offset in (-.090,.090):
        xx=x+offset
        turn(g,(xx,y,z),(1,0,0),[(0,r*.74),(0,r*.96),(.026,r),(.054,r*.97),(.054,r*.76)],
             32,['forgebeam','beamlight','iron_band','beamlight'])
        for k in range(10):
            a=tau*k/10
            g.stick((xx,y+.052*cos(a),z+.052*sin(a)),(xx,y+r*.87*cos(a),z+r*.87*sin(a)),
                    .030,'beamlight')
    for i in range(15):
        a=tau*i/15
        b=a+.19
        blade=[(x+dx,y+r*.94*cos(t),z+r*.94*sin(t)) for dx,t in
               ((-.092,a),(.134,a),(.134,b),(-.092,b))]
        dressed(g,blade,(0,cos(a),sin(a)),.015,'oakdoor')
    g.stick((x-.152,y,z),(x+.174,y,z),.114,'iron_cast',n=16)


def town_castle(g):
    pavers(g,0,0,0,3.78,3.48,19,17,SAND)
    pavers(g,0,-.39,.043,3.53,2.40,16,12,SAND)
    x,y=.052,.869; deck=.253
    courses(g,x,y,.047,2.26,1.215,deck-.047,3,.172,SAND)
    courses(g,x,y,deck,2.24,1.181,1.23,13,.196,SAND)
    fy=.038
    for k in (-1,0,1):
        xx=x+k*.726
        opening(g,xx,fy,deck,.279,.443,.257,.077,.194)
        arched_panel(g,xx,.255,deck+.018,.525,.629,True)
        arched_panel(g,xx,.232,1.098,.317,.306)
    g.bevel_box(x,.132,1.003,2.34,.28,.096,'sand1',.012)
    g.bevel_box(x,.100,1.076,2.38,.316,.044,'towerstone',.014)
    for s in (-1,1):
        wing(g,s*1.486)
        banner(g,x+s*1.032,-.003,1.082,.208,.534)
    steps(g,x,-.329,.094,2.08,5,.070,.031,SAND)
    roof=Joinery()
    slate(roof,0,0,1.478,1.448,2.446,.491,8,20,.346)
    place(g,roof,x,y,0,pi/2)
    for xx in (-.67,.05,.77):
        dorm=Joinery()
        dorm.front([(-.095,0),(.095,0),(.095,.135),(0,.225),(-.095,.135)],0,.174,'sand0')
        arched_panel(dorm,0,-.017,.019,.121,.143)
        slate(dorm,0,.086,.14,.226,.219,.111,2,3)
        place(g,dorm,xx,.389,1.578)
    # The four-faced gear clock, its corner piers carrying the separate copper roof.
    tx,ty=-1.267,1.037
    courses(g,tx,ty,.045,.636,.656,2.153,18,.137,SAND)
    for zz in (.82,1.34,1.582,2.151):
        g.bevel_box(tx,ty,zz,.707,.728,.057,'sand1',.007)
    for sx,sy in ((-1,-1),(1,-1),(1,1),(-1,1)):
        g.box(tx+sx*.295,ty+sy*.305,.129,.073,.073,2.074,'sand1')
    for dx,dy,yaw in ((0,-.344,0),(.334,0,pi/2),(0,.345,pi),(-.334,0,-pi/2)):
        rotary_clock(g,tx+dx,ty+dy,1.881,.250,yaw)
        panel=Joinery()
        for sx in (-1,1): arched_panel(panel,sx*.103,0,1.376,.112,.177)
        place(g,panel,tx+dx,ty+dy,0,yaw)
    copper_spire(g,tx,ty,2.214,.767,.535)
    for i in range(2): stack(g,1.258+i*.296,1.32-i*.030,.049,2.059-i*.135,.111)
    waterwheel(g,-1.691,-.26,.521,.39)
    forge(g,1.076,-.712,.094,.527)
    lean_roof(g,1.10,-.707,.585,.60,.533,.157,True)
    for yy in (-.932,-.482): g.box(1.361,yy,.09,.044,.044,.501,'forgebeam')
    for s in (-1,1):
        courses(g,s*1.245,-1.628,.036,.891,.133,.243,3,.174,SAND)
        g.bevel_box(s*1.245,-1.628,.270,.925,.158,.049,'sand1',.010)
        g.bevel_box(s*.756,-1.623,.040,.170,.205,.34,'towerstone',.015)
        banner(g,s*.756,-1.742,.361,.119,.190)
    steps(g,0,-1.728,.045,1.287,3,.079,.016,SAND)
    barrel(g,-1.04,-.56,.096,.095,.224)
    barrel(g,-1.20,-.72,.097,.081,.194)
