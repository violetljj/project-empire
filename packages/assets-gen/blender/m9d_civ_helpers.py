"""Courtyard, longhouse and stepped-platform architecture for M9D settlements."""
from math import cos, pi, sin, tau
from mathutils import Vector


from building_craft import Joinery, doorway
from civ6_details import archrow, banner, face, roof as tiled_roof, stair
from gen_courts import arcade, awning, brazier, bulb, shrub, terrace_house, vase
from gen_wave5_southern import MosaicPanels, arched_light, tessera_ring
from gen_wave6_royal_ages import fountain
from royal_masonry import clipped, place, spun


def _court_frieze(g, x, y, z, w, h, ground, inlay):
    """Punched diamond and dot inlays on the face of a horizontal band."""
    g.box(x,y,z,w,.028,h,ground)
    for level in (z,z+h-.012):
        g.box(x,y-.018,level,w,.016,.012,'brass')
    count=max(3, round(w/(h*1.2)))
    for i in range(count):
        cx=x+w*((i+.5)/count-.5)
        a=min(w/count*.33,h*.39)
        g.front([(cx-a,z+h*.5),(cx,z+h*.80),(cx+a,z+h*.5),(cx,z+h*.20)],y-.020,.007,inlay)


def _court_window(g,x,y,z,w,h,yaw=0,lattice=False):
    window=Joinery()
    if lattice:
        r=w/2
        crown=[(-r,h*.68),(-r*.80,h*.82),(0,h),(r*.80,h*.82),(r,h*.68)]
        window.front([(-r,0),(r,0),*reversed(crown)],-.014,.025,'coffee')
        for side in (-1,1):
            window.box(side*(r+.010),-.02,0,.025,.035,h*.70,'sand_light')
            for start,end in zip(crown,crown[1:]):
                if side*start[0]>=0 and side*end[0]>=0:
                    window.stick((start[0],-.028,start[1]),(end[0],-.028,end[1]),.027,'sand_light')
            for j in range(3):
                window.stick((side*(-r+.012),-.036,h*(.12+j*.17)),
                             (side*(r-.012),-.036,h*(.35+j*.17)),.010,'oak')
        window.box(0,-.018,-.012,w+.058,.071,.030,'sand_light')
    else:
        arched_light(window,w,h)
        window.materials=['dusk' if k=='amber' else k for k in window.materials]
    place(g,window,x,y,z,yaw)


def _court_house_door(g,x,y,z,w,h):
    door=Joinery()
    doorway(door,0,0,0,w,h)
    for v in door.verts:
        if v.y < -.07:
            v.y=-.07+(v.y+.07)*.43
    place(g,door,x,y,z)


def _court_standard(g,x,y,z,w,h):
    banner(g,x,y,z,w,h)
    # Embroidered fan palmette, with two stems and five golden leaf-shaped stitches.
    for i in range(-2,3):
        base=(x,y-.058,z-h*.66)
        tip=(x+w*i*.127,y-.058,z-h*(.18+.085*abs(i)))
        mid=((base[0]+tip[0])*.5,y-.059,(base[2]+tip[2])*.5)
        face(g,[base,(mid[0]-.017,y-.060,mid[2]),tip,(mid[0]+.017,y-.060,mid[2])],
             'pale_gold',(0,-1,0))
    g.stick((x-w*.22,y-.054,z-h*.72),(x+w*.22,y-.054,z-h*.72),.018,'pale_gold')


def _court_pantiles(g,x,y,z,w,d,h,hip,lanes):
    """Rounded terracotta cover tiles crest the joints of the flat pantiles underneath."""
    for side in (-1,1):
        for i in range(1,lanes):
            u=i/lanes-.5
            stop=max(0,(abs(u)*2-1+hip)/hip) if hip else 0
            high=(x+side*w*.5*stop,y+u*d,z+h*(1-stop)+.065)
            low=(x+side*w*.5,y+u*d,z+.048)
            g.stick(high,low,.034,'ember' if i%3 else 'tile',.043,n=5)
        if hip:
            for i in range(-6,7):
                stop=abs(i)/7
                high=(x+w*i/14,y+side*d*.5*(1-hip*(1-stop)),z+h*(1-stop)+.059)
                low=(x+w*i/14,y+side*d*.5,z+.047)
                g.stick(high,low,.021,'tile',.036,n=5)


def _court_dates(g,x,y,h,yaw):
    """A curved ring-scarred trunk with split, folded feather leaves and hanging dates."""
    crown=(x+.13*cos(yaw),y+.13*sin(yaw),.105+h)
    rings=[]
    for j in range(10):
        for offset,flare in ((0,1.12),(.22,1),(.96,.97)):
            t=(j+offset)/10
            r=(.071-.029*t)*flare
            rings.append([(x+.13*t*t*cos(yaw)+r*cos(a),y+.13*t*t*sin(yaw)+r*sin(a),
                           .105+h*t+.009*sin(a+.55*j)) for a in [tau*i/7 for i in range(7)]])
    g.rings(rings,['oak']+[('pinewood','oak','bronze')[i%3] for i in range(len(rings)-1) for _ in range(7)]+['oak'])
    for i in range(11):
        a=yaw+2.39996*i
        f=Vector((cos(a),sin(a),0)); side=Vector((-sin(a),cos(a),0))
        length=(.45 if i>6 else .57)*(h/1.12)
        def axis(t):
            return Vector(crown)+f*length*t+Vector((0,0,.17*sin(pi*t)-(.16 if i<7 else -.03)*t*t))
        for j in range(5):
            t=j/5
            g.stick(axis(t),axis(t+.2),.019-.008*t,'leaf_lit',n=4)
            for sign in (-1,1):
                for k in (0,.10):
                    u=t+k
                    root=axis(u)
                    reach=.12*(.30+sin(pi*(.17+.72*u)))
                    tip=root+f*.105+side*sign*reach+Vector((0,0,-.066+.021*i/10))
                    mid=(root+tip)*.5+Vector((0,0,.018))
                    pts=[root,mid-f*.020,tip,mid+f*.020]
                    face(g,pts,'leaf_lit' if (i+j)%5==0 else 'leaf',(0,0,1))
    for i in range(3):
        a=yaw+i*2.1
        px,py=crown[0]+.075*cos(a),crown[1]+.075*sin(a)
        spun(g,px,py,[(crown[2]-.19,.014),(crown[2]-.135,.049),(crown[2]-.08,.024)],
             6,['honey_gold','bronze'])


def _oasis_town(g):
    # The domed diwan faces a sunken orchard court. The western riwaq is open on both sides.
    x,y=.15,.79
    clipped(g,0,-.02,.075,3.54,3.50,.101,'terrace',.082)
    clipped(g,0,-.02,.176,3.45,3.42,.040,'sand_light',.072)
    clipped(g,x,y,.216,2.07,1.52,1.21,'sand')
    for dx in (-.91,.91):
        g.box(x+dx,.035,.216,.19,.17,1.26,'adobe')
    for z,tag in ((1.36,'sand_light'),(1.44,'enamel'),(1.49,'sand_light')):
        clipped(g,x,y,z,2.14,1.60,.060,tag)
    for side in (-1,1):
        for i in range(9):
            px=x+(i-4)*.234
            g.front([(px-.057,1.54),(px-.044,1.60),(px,1.651),(px+.044,1.60),(px+.057,1.54)],
                    y+side*.75-.023,.049,'sand_light')
    spun(g,x,y,[(1.52,.74),(1.60,.76),(1.67,.70),(1.72,.74)],16,['sand_light','enamel','brass'])
    bulb(g,x,y,1.69,.86,.76)
    arcade(g,x,-.045,.216,.84,1.07,.20)
    doorway(g,x,.013,.225,.64,.94)
    _court_frieze(g,x,-.078,1.275,1.90,.105,'enamel','pale_gold')
    for s in (-1,1):
        _court_standard(g,x+s*.70,-.115,1.315,.340,.749)
        _court_window(g,x+s*.70,.014,.30,.18,.34,lattice=True)
        for py in (.48,1.0):
            _court_window(g,x+s*1.044,py,.52,.20,.42,s*pi/2,True)
    for j in range(4):
        arcade(g,-1.14,-1.08+j*.52,.216,.43,.75,.14,90)
    for i in range(5):
        _court_window(g,x+(i-2)*.383,1.559,.50,.167,.37,pi,True)
    clipped(g,x,y,.289,2.10,1.55,.102,'adobe')
    g.box(-1.55,-.29,.216,.104,2.21,.78,'adobe')
    for py in (-1.10,-.61,-.12,.37):
        _court_window(g,-1.604,py,.47,.17,.29,-pi/2,True)
    awning(g,-1.585,-.30,1.145,2.10,.455,.115,
           ['madder','ivory']*6+['madder'],east_facing=True)
    for px in (-1.59,-1.14):
        clipped(g,px,-.30,.998,.078,2.25,.074,'sand_light')
    tower_x,tower_y=1.42,1.19
    terrace_house(g,tower_x,tower_y,.216,.52,.60,1.36)
    for z in (.39,1.37,1.56):
        clipped(g,tower_x,tower_y,z,.59,.66,.068,'sand_light')
    for px in (-.16,.16):
        for py in (-.17,.17):
            g.pillar(tower_x+px,tower_y+py,1.68,.043,.034,.32,'sand_light',8)
    spun(g,tower_x,tower_y,[(1.97,.32),(2.02,.34),(2.18,.17),(2.25,.035)],8,['brass','honey_gold','brass'])
    g.pillar(tower_x,tower_y,2.25,.026,.009,.105,'brass',8)
    _court_window(g,tower_x,.884,.75,.15,.39,lattice=True)
    _court_window(g,1.688,tower_y,.79,.15,.40,pi/2,True)
    for side in (-1,1):
        g.box(side*1.39,-1.61,.217,.57,.13,.25,'sand')
        _court_frieze(g,side*1.39,-1.685,.246,.46,.16,'enamel','sand_light')
    g.box(1.653,-.30,.216,.126,2.60,.204,'sand_light')
    for px,py,hh,angle in ((-1.03,-1.10,1.13,2.1),(1.10,-.89,1.24,-.14)):
        clipped(g,px,py,.216,.40,.40,.095,'sand_light',.072)
        _court_dates(g,px,py,hh,angle)
    bowl=Joinery()
    fountain(bowl,0,0)
    bowl.verts=[v*1.23 for v in bowl.verts]
    place(g,bowl,.12,-.94,.12)
    tessera_ring(g,.12,-.94,.218,.46,.52,32,('enamel','sand_light','ocean','sand_light'))
    brazier(g,1.32,.30,.217)
    stair(g,.12,-1.84,.075,.90,3,.068,.045,'sand_light')
    return dict(rally=(.12,-1.84,.083),fire=(1.32,.30,.446))


def _oasis_dwelling(g):
    terrace_house(g,-.10,.32,.08,1.16,.86,.86)
    terrace_house(g,.52,.00,.08,.57,1.37,.56)
    terrace_house(g,.15,-.41,.08,.50,.62,.60)
    terrace_house(g,-.12,.35,.94,.88,.73,.405)
    _court_frieze(g,-.12,-.033,1.269,.82,.073,'enamel','sand_light')
    for px in (-.34,.095):
        g.box(px,-.043,1.075,.174,.060,.190,'adobe')
        _court_window(g,px,-.065,1.076,.17,.202,lattice=True)
    _court_window(g,.332,.38,1.017,.14,.21,pi/2,True)
    for py in (-.37,.12,.48):
        _court_window(g,.815,py,.258,.14,.21,pi/2,True)
    _court_window(g,.54,-.696,.239,.16,.24,lattice=True)
    _court_house_door(g,.15,-.725,.098,.28,.43)
    _court_frieze(g,.15,-.736,.573,.47,.085,'enamel','sand_light')
    spun(g,-.590,-.118,[(.637,.153),(.837,.190),(1.119,.178),(1.165,.209)],10,
         ['sand_light','sand','enamel'])
    for angle in (-pi/2,-.46,2.89):
        _court_window(g,-.590+.183*sin(angle),-.118-.183*cos(angle),.933,.077,.154,angle,True)
    bulb(g,-.590,-.118,1.165,.225,.252,False)
    awning(g,-.424,-.064,.911,.72,.56,.184,['team','ivory','team','ivory','team','ivory','team'])
    g.box(-.515,-.708,.08,.51,.095,.25,'sand')
    _court_frieze(g,-.516,-.764,.16,.47,.13,'enamel','pale_gold')
    for px in (-.786,-.260):
        clipped(g,px,-.71,.077,.112,.13,.33,'sand_light')
    for px,py,rr in ((-.172,-.718,.081),(-.26,-.54,.063),(.74,-.60,.056)):
        vase(g,px,py,.08,rr,rr*1.69,'tile' if rr<.065 else 'enamel')
    return {}


def _roman_cap(g,x,y,z,r,h,patinated):
    # Paired gold/copper roof seams follow each meridian to a solid crown boss.
    n,rows=(24,7) if patinated else (16,5)
    def p(a,t,lift=0):
        rad=(r+lift)*cos(1.49*t)
        return (x+rad*cos(a),y+rad*sin(a),z+(h+lift)*sin(1.49*t))
    colors=('civic_patina','civic_patina','civic_copper','civic_patina') if patinated else ('tile','ember','tile','red')
    for k in range(n):
        a,b=tau*k/n,tau*(k+1)/n
        for j in range(rows):
            lo,hi=j/rows,(j+1)/rows
            pts=[p(a,lo),p(b,lo),p(b,hi),p(a,hi)]
            face(g,pts,colors[(k+int(j==2 and k%3==0))%4],(cos(a),sin(a),.8))
            if k%2==0:
                g.stick(p(a,lo,.004),p(a,hi,.004),r*(.021 if patinated else .019),
                        'brass' if patinated else 'red',n=4)
    spun(g,x,y,[(z-.035,r*.987),(z-.009,r*1.025),(z+.026,r*1.013)],n,
         ['brass','pale_gold'] if patinated else ['tile','lightstone'])
    g.pillar(x,y,z+h*.98,r*.104,r*.059,h*.068,'brass' if patinated else 'tile',12)


def _roman_wall(g,x,y,z,w,d,h):
    clipped(g,x,y,z,w,d,h,'brick')
    for f in (.06,.21,.44,.69,.90):
        g.box(x,y,z+f*h,w+.022,d+.022,.048,'limestone')


def _byzantine_town(g):
    y=.30
    clipped(g,0,y,.075,3.05,2.17,.18,'lightstone',.10)
    _roman_wall(g,0,y,.249,2.24,1.91,1.38)
    for px,py,angle in ((-1.15,y,-pi/2),(1.15,y,pi/2),(0,1.25,pi)):
        r=.54
        spun(g,px,py,[(.095,r*.97),(.24,r),(.31,r),(.94,r),(.995,r*1.03),(1.045,r)],16,
             ['lightstone','limestone','brick','porphyry','brass'])
        for level in (.47,.69,.87):
            g.pillar(px,py,level,r*1.009,r*1.009,.047,'limestone',16)
        _roman_cap(g,px,py,1.046,r,.387,False)
        for offset in (-.64,.0,.64):
            a=angle+offset
            _court_window(g,px+r*sin(a),py-r*cos(a),.477,.145,.32,a)
    tile_art=MosaicPanels(g)
    tiled_roof(g,tile_art,0,y,1.60,2.42,2.02,.32,'tile',3,9,hip=.64)
    spun(g,0,y,[(1.70,.91),(1.77,.99),(2.16,.96),(2.22,1.006)],24,['limestone','brick','lightstone'])
    for j in range(16):
        a=tau*j/16
        _court_window(g,.965*sin(a),y-.965*cos(a),1.82,.126,.256,a)
    _roman_cap(g,0,y,2.23,1.04,.592,True)
    spun(g,0,y,[(2.815,.082),(2.86,.114),(2.91,.065),(2.94,.038),(2.985,.009)],10,
         ['brass','pale_gold','honey_gold','brass'])
    clipped(g,0,-.965,.075,2.06,1.00,.30,'lightstone',.06)
    archrow(g,0,-1.248,.374,3,.593,.645,.165)
    for px in (-.89,.89):
        archrow(g,px,-.969,.374,1,.562,.645,.146,side=True)
        _court_standard(g,px,-1.394,1.375,.367,.742)
    clipped(g,0,-.977,1.356,2.05,.807,.12,'limestone')
    # Triangular mosaic tympanum faces the approach stairs.
    tiled_roof(g,tile_art,0,-.995,1.465,2.13,.865,.302,'tile',4,5)
    _court_pantiles(g,0,-.995,1.465,2.13,.865,.302,0,12)
    g.front([(-.918,1.48),(.918,1.48),(0,1.735)],-1.456,.025,'porphyry')
    for i in range(-4,5):
        w=.042*(1-.10*abs(i)); xx=i*.13
        g.front([(xx-w,1.521),(xx,1.558+2*w),(xx+w,1.521),(xx,1.507)],-1.463,.008,'brass')
    _court_frieze(g,0,-1.429,1.333,2.04,.134,'porphyry','pale_gold')
    stair(g,0,-1.865,.075,1.76,6,.074,.050)
    doorway(g,0,-.670,.38,.493,.83)
    return dict(rally=(0,-1.84,.08))


def _byzantine_dwelling(g):
    x=-.15
    _roman_wall(g,x,.015,.08,1.08,1.31,.61)
    clipped(g,x,.20,.685,1.11,.94,.55,'ivory')
    clipped(g,x,-.498,.672,1.18,.49,.089,'lightstone')
    archrow(g,x,-.681,.758,3,.343,.257,.083)
    for s in (-1,1):
        archrow(g,x+s*.513,-.466,.758,1,.347,.257,.075,side=True)
    g.box(x,-.68,.846,1.06,.046,.052,'limestone')
    tiled_roof(g,MosaicPanels(g),x,.018,1.254,1.36,1.56,.357,'tile',5,11,hip=.72)
    _court_pantiles(g,x,.018,1.254,1.36,1.56,.357,.72,19)
    _court_frieze(g,x,-.766,1.197,1.20,.059,'porphyry','pale_gold')
    _court_standard(g,x+.087,-.757,.959,.363,.466)
    _court_house_door(g,x,-.655,.095,.295,.422)
    for px in (-.52,.195):
        _court_window(g,px,-.65,.229,.131,.227)
    _court_window(g,-.706,.313,.836,.188,.28,-pi/2)
    _court_window(g,.414,.284,.86,.159,.28,pi/2)
    stair(g,.562,-.736,.081,.316,9,.121,.076)
    for j in range(9):
        g.box(.738,-.68+j*.121,.081,.075,.125,.17+j*.076,'brick')
    g.stick((.738,-.744,.24),(.738,.349,.92),.087,'lightstone')
    clipped(g,.578,.50,.08,.414,.44,.68,'brick')
    for px in (.46,.73):
        g.pillar(px,.297,.768,.039,.034,.308,'lightstone',6)
    tiled_roof(g,MosaicPanels(g),.57,.49,1.09,.54,.58,.143,'tile',3,5,hip=.56)
    clipped(g,.231,.48,1.367,.133,.145,.30,'brick',.012)
    clipped(g,.231,.48,1.658,.166,.180,.052,'limestone',.013)
    g.box(.231,.48,1.705,.086,.094,.009,'dusk')
    vase(g,-.665,-.733,.08,.081,.182,'tile')
    shrub(g,-.665,-.733,.199,.108,'flower')
    return dict(fire=(.231,.48,1.722))


def courtyard_settlement(g,style,house):
    if style=='desert_oasis':
        return _oasis_dwelling(g) if house else _oasis_town(g)
    return _byzantine_dwelling(g) if house else _byzantine_town(g)


# NORDIC AND SOLAR SETTLEMENT RECIPES
from civ6_details import face as painted_face, front_disc
from gen_courts import tube
from gen_new_civs import batter_blocks, dragon, roundshield, square_rings, stave_wall
from gen_wave3_houses import casement, log_stack
from gen_wave5_highlands import fire, fret, northern_roof, shield


def dragon_gable(g, y, z, w, rise, facing, scale):
    """Paired verge boards, interlaced relief and a dragon prow at the ridge."""
    g.front([(-w*.5,z),(w*.5,z),(0,z+rise)], y-.025,.05,'pinewood')
    depth = y + facing*.047
    for s in (-1,1):
        g.stick((s*w*.51,depth,z),(-s*.038,depth,z+rise+.05),.078*scale,'carving')
        path = [(s*w*(.44-t*.40),depth+facing*.023,
                 z+rise*(.10+t*.78)+.040*scale*sin(t*tau*2))
                for t in (0,.1,.2,.3,.4,.5,.6,.7,.8,.9,1)]
        tube(g,path,.014*scale,'brass',4)
    dragon(g,0,y+facing*.04,z+rise+.09,scale,facing)


def northern_assembly(g):
    clipped(g,0,.04,.075,3.34,3.34,.158,'slate',.19)
    clipped(g,0,.04,.217,3.23,3.23,.083,'stone',.14)
    stave_wall(g,0,.17,.291,2.56,2.65,.85)
    # Distinct raised nave and crown leave a visible strip of windows between roofs.
    for y,eave,w,d,rise,rows,cols,scale in (
            (.17,1.05,3.22,2.89,.79,5,12,.85),
            (.24,1.79,2.03,2.31,.64,4,10,.89),
            (.28,2.36,1.05,1.59,.50,4,8,1.04)):
        g.box(0,y,eave-.24,w*.71,d*.88,.37,'tar')
        for end in (-1,1):
            dragon_gable(g,y+end*d*.5,eave+.037,w*.95,rise,end,scale)
        northern_roof(g,y,eave,w,d,rise,rows,cols)
        for s in (-1,1):
            for j in range(5):
                yy=y+(j-2)*d*.153
                g.box(s*w*.361,yy,eave-.224,.032,d*.09,.135,'dark')
                g.box(s*w*.369,yy,eave-.225,.024,.023,.145,'carving')
    # Deep porch shelters the house-door. The shield rails run the length of both aisles.
    doorway(g,0,-1.17,.302,.83,.89)
    for s in (-1,1):
        g.pillar(s*.63,-1.49,.292,.083,.071,1.04,'pinewood',8)
        g.stick((s*.63,-1.49,.91),(s*.35,-1.49,1.30),.079,'carving')
        for y in (-1.08,-.55,0,.55,1.11,1.41):
            g.pillar(s*1.40,y,.30,.060,.057,.81,'oak',7)
            g.stick((s*1.40,y,.83),(s*1.57,y,1.071),.061,'carving')
        g.stick((s*1.42,-1.14,.59),(s*1.42,1.42,.59),.083,'pinewood')
        for j in range(7):
            shield(g,s*1.43,-1.06+j*.387,.623,.183,s,('team','oxblood','team','sea')[j%4])
        banner(g,s*.87,-1.298,1.24,.36,.65)
        banner(g,s*.63,-1.55,1.166,.225,.475)
        fire(g,s*1.12,-1.47,.30,.176)
    northern_roof(g,-1.19,1.21,1.60,.74,.69,4,5)
    dragon_gable(g,-1.575,1.23,1.54,.68,-1,.68)
    front_disc(g,0,-1.638,1.45,.146,'tar',16)
    for j in range(4):
        a=j*pi/4
        g.stick((.118*cos(a),-1.644,1.45+.118*sin(a)),(-.118*cos(a),-1.644,1.45-.118*sin(a)),
                .021,'carving')
    stair(g,0,-1.88,.075,1.31,4,.128,.055)
    return dict(rally=(0,-1.87,.079),fire=(-1.12,-1.47,.69))


def sod_roof(g):
    """Carve the moss into a single rolling roof with a deep exposed soil edge."""
    def sod(side,t,u):
        y=-.72+u*1.53
        undulation=.009*sin(u*19+t*7)+.007*cos(13*t-9*u)
        return (side*(.762*t+.010*sin(u*23)*t),y,.816+.57*(1-t*t*.36-t*.64)+undulation)
    for side in (-1,1):
        for row in range(6):
            for col in range(12):
                a,b=row/6,(row+1)/6
                lo,hi=col/12,(col+1)/12
                corners=[sod(side,t,u) for t,u in ((a,lo),(a,hi),(b,hi),(b,lo))]
                painted_face(g,corners,'sod_moss',(side*.45,0,1))
                if row==5:
                    p,q=corners[2:]
                    painted_face(g,[p,q,(q[0],q[1],q[2]-.103),(p[0],p[1],p[2]-.103)],'soil',(side,0,0))
        # Seed wild hummocks independently of the roof mesh to avoid visible tiling.
        for i in range(93):
            t=(.033+i*.4142135624)%1
            u=(.077+i*.7548776662)%1
            x,y,z=sod(side,t,u)
            for k in range(4):
                a=i*2.4+k*1.63
                dx,dy=.017*cos(a),.021*sin(a)
                h=.021+.016*(.5+.5*cos(1.1*i+k))
                painted_face(g,[(x+dx-.006,y+dy,z-.004),(x+dx+.009,y+dy,z-.004),
                                (x+dx*1.9,y+dy*1.75,z+h)],'sod_sage' if (i+k)%3 else 'sod_moss',
                             (side,-1,1))
        for u,sgn in ((0,-1),(1,1)):
            border=[sod(side,i/6,u) for i in range(7)]
            for p,q in zip(border,border[1:]):
                painted_face(g,[p,q,(q[0],q[1],q[2]-.103),(p[0],p[1],p[2]-.103)],'soil',(0,sgn,0))
            tube(g,[(x,y,z-.074) for x,y,z in border],.030,'carving',6)


def northern_croft(g):
    clipped(g,0,.075,.075,1.42,1.36,.126,'stone',.075)
    for j in range(5):
        z=.245+j*.116
        for s in (-1,1):
            g.stick((s*.582,-.660,z),(s*.582,.762,z),.149,'oak' if j%3 else 'pinewood',n=8)
            g.stick((-.677,.054+s*.60,z+.042),(.677,.054+s*.60,z+.042),.147,'pinewood',n=8)
    for y,s in ((-.631,-1),(.749,1)):
        dragon_gable(g,y,.741,1.31,.518,s,.45)
    sod_roof(g)
    doorway(g,0,-.630,.200,.37,.548)
    casement(g,-.418,-.598,.429,.225,.249)
    roundshield(g,.409,-.648,.578,.134)
    roundshield(g,-.448,-.659,.331,.091)
    banner(g,.332,-.674,.708,.112,.204)
    side_window=Joinery()
    casement(side_window,0,0,0,.208,.194,True)
    place(g,side_window,.657,-.234,.437,pi/2)
    stair(g,0,-.899,.075,.476,3,.087,.044)
    log_stack(g,.734,.23)
    for k in range(5):
        clipped(g,-.30,.47,1.13+k*.077,.191+.015*(k%2),.21,.077,'stone' if k%2 else 'slate',.025)
    clipped(g,-.30,.47,1.508,.231,.247,.063,'slate',.025)
    g.box(-.30,.47,1.565,.117,.129,.008,'dark')
    return dict(fire=(-.30,.47,1.576))


def feathered_stair_snake(g,x,side):
    """The open maxilla and separate jaw remain legible from above the stairs."""
    g.stick((x,-1.61,.31),(x,-.58,1.55),.270,'limestone',.239)
    # Feather tiles sit on the upper plane of the pitched rail. Offset in its
    # surface normal, otherwise the stair pitch buries them in the limestone.
    def dorsal(t,u,lift=0):
        return (x+u,-1.61+1.03*t-.151-lift*.77,.31+1.24*t+.135+lift*.64)
    g.rings([[dorsal(t,u,h) for u,h in ((-.138,-.102),(.138,-.102),(.123,.024),(-.123,.024))]
             for t in (.012,1.004)],'jade')
    for j in range(12):
        t=.044+j*.080
        for wing in (-1,1):
            root=dorsal(t+.079,wing*.020,.029)
            tip=dorsal(t-.035,wing*.129,.027)
            leaf=[root,dorsal(t+.072,wing*.114,.022),dorsal(t+.031,wing*.137,.038),
                  tip,dorsal(t+.009,wing*.056,.042)]
            painted_face(g,leaf,'jade' if (j+wing)%3 else 'feather_lit',(0,-1,1))
            g.stick(root,tip,.014,'gilt_enamel',.005,n=3)
    clipped(g,x,-1.61,.091,.292,.370,.105,'jade',.065)
    clipped(g,x,-1.624,.192,.238,.286,.043,'oxblood',.065)
    clipped(g,x,-1.58,.34,.321,.415,.133,'jade',.071)
    clipped(g,x,-1.751,.402,.278,.176,.09,'feather',.056)
    for s in (-1,1):
        g.pillar(x+s*.098,-1.696,.22,.006,.038,.130,'limestone',5)
        g.pillar(x+s*.119,-1.63,.466,.050,.051,.045,'gilt_enamel',8)
        g.pillar(x+s*.119,-1.63,.509,.021,.024,.013,'basalt',6)
        g.stick((x+s*.12,-1.45,.372),(x+s*.211,-1.37,.59),.102,'feather_lit',.013,n=5)


def enamel_sun(g,x,y,z,r,face_detail=True):
    badge=Joinery()
    for i in range(16):
        a=i*tau/16
        def p(len_,offset):
            return (r*len_*cos(a+offset),r*len_*sin(a+offset))
        badge.front([p(.91,-.13),p(1.59 if i%2==0 else 1.36,0),p(.91,.13)],
                    -.006,.044,'gilt_enamel' if i%2==0 else 'wheat')
    for depth,k,tag in ((-.014,1,'gilt_enamel'),(-.032,.87,'carving'),(-.045,.77,'gilt_enamel')):
        front_disc(badge,0,depth,0,r*k,tag,24)
    if face_detail:
        for side in (-1,1):
            badge.stick((side*.13*r,-.075,.16*r),(side*.50*r,-.075,.21*r),.068*r,'oak',n=6)
            badge.stick((side*.22*r,-.076,.10*r),(side*.39*r,-.076,.102*r),.049*r,'dark',n=6)
        badge.front([(-.105*r,-.063*r),(0,.22*r),(.11*r,-.063*r)],-.080,.025,'wheat')
        badge.stick((-.23*r,-.067,-.26*r),(.23*r,-.067,-.26*r),.049*r,'oak',n=5)
    # The gold face follows the rake of the stonework and catches overhead daylight.
    angle=-.275
    for v in badge.verts:
        v.y,v.z=v.y*cos(angle)-v.z*sin(angle), v.y*sin(angle)+v.z*cos(angle)
    place(g,badge,x,y,z)


def solar_assembly(g):
    y=.26
    for i,(w,d) in enumerate(((3.48,2.93),(2.86,2.30),(2.20,1.71))):
        z=.075+i*.47
        square_rings(g,0,y,z,w,d,.35,.108,'sand')
        batter_blocks(g,0,y,z,w,d,.35,.108,i)
        band=('cinnabar','indigo','cinnabar')[i]
        clipped(g,0,y,z+.215,w-.063,d-.063,.215,band,.055)
        for side in range(4):
            span=w if side%2==0 else d
            reach=(d if side%2==0 else w)*.5-.024
            def glyph(u,h):
                return ((u,y-reach,z+h),(reach,y+u,z+h),(-u,y+reach,z+h),(-reach,y-u,z+h))[side]
            count=round((span-.26)/.37)
            pitch=(span-.26)/count
            for j in range(count):
                u=pitch*(j-count*.5)
                line=[(0,.027),(.30,.027),(.30,.077),(.64,.077),(.64,.123),(.91,.123)]
                for (a,h),(b,v) in zip(line,line[1:]):
                    g.stick(glyph(u+pitch*a,.239+h),glyph(u+pitch*b,.239+v),.040,
                            'gilt_enamel' if i==1 else 'limestone')
        clipped(g,0,y,z+.433,w-.047,d-.047,.042,'limestone',.083)
    stair(g,0,-1.86,.075,.88,18,.071,.0787)
    for s in (-1,1):
        feathered_stair_snake(g,.565*s,s)
    top=1.490
    cy=.36
    # Stepped courses of obsidian surround a deep door with red and gilded jambs.
    for j,(w,d,h) in enumerate(((1.60,1.18,.278),(1.51,1.12,.255),(1.57,1.17,.182),
                                (1.33,1.04,.181),(1.12,.86,.164),(.90,.70,.161))):
        square_rings(g,0,cy,top,w,d,h,.039,'basalt')
        batter_blocks(g,0,cy,top,w,d,h,.039,4+j,True)
        top+=h
    g.box(0,-.239,1.491,.507,.039,.463,'dark')
    for s in (-1,1):
        g.box(s*.291,-.253,1.492,.089,.068,.510,'cinnabar')
        for j in range(4):
            g.box(s*.291,-.293,1.545+j*.111,.039,.017,.030,'gilt_enamel')
        x,yy=s*.898,.26
        g.pillar(x,yy,1.49,.045,.026,1.127,'oak',9)
        g.pillar(x,yy,2.607,.068,.001,.106,'gilt_enamel',6)
        banner(g,x,yy-.018,2.50,.347,.745)
        enamel_sun(g,x,yy-.095,2.26,.074,False)
        fire(g,s*.775,-.370,1.491,.158)
    g.box(0,-.249,1.986,.644,.075,.074,'gilt_enamel')
    enamel_sun(g,0,-.316,2.251,.282)
    return dict(rally=(0,-1.87,.079),fire=(-.775,-.37,1.854))


def bound_palm_roof(g):
    """Hipped sheaves flare in three layers; long bindings follow the rounded ridge."""
    y=.16
    rings=((.872,.816,.607),(.920,.815,.610),(1.078,.687,.509),
           (1.091,.732,.542),(1.245,.580,.397),(1.258,.614,.431),(1.438,.41,.129),(1.476,.34,.058))
    def rim(z,a,b):
        cut=min(a*.19,b*.44)
        return [(u,v+y,z) for u,v in ((-a+cut,-b),(a-cut,-b),(a,-b+cut),(a,b-cut),
                                           (a-cut,b),(-a+cut,b),(-a,b-cut),(-a,-b+cut))]
    loops=[rim(*ring) for ring in rings]
    g.rings(loops,['reed_dark']+sum(([mat]*8 for mat in
            ('reed_dark','reed','reed_dark','reed_lit','reed_dark','reed','reed_lit')),[])+['reed'])
    for level in (1,3,5):
        low,high=loops[level],loops[level+1]
        for edge in range(8):
            a,b=Vector(low[edge]),Vector(low[(edge+1)%8])
            c,d=Vector(high[edge]),Vector(high[(edge+1)%8])
            normal=Vector(((a.x+b.x)/2,(a.y+b.y)/2-y,0)).normalized()
            count=max(2,int((b-a).length/.047))
            for n in range(count):
                u=(n+.5)/count
                root=c.lerp(d,u)+normal*.007
                tip=a.lerp(b,u)+normal*(.018+.004*(n%3))
                tip.z-=.012+.006*((n+edge)%4)
                g.stick(root,tip,.026,('reed','reed_lit','reed_dark','reed')[n%4],.011,n=3)
    g.stick((-.423,y,1.469),(.423,y,1.469),.090,'reed_dark',n=8)
    for x in (-.32,-.17,0,.17,.32):
        tube(g,[(x,y-.108,1.425),(x,y-.059,1.488),(x,y,1.517),(x,y+.060,1.488),
                (x,y+.110,1.423)],.014,'carving',5)


def solar_weaver(g):
    y=.156
    for i,(w,d) in enumerate(((1.62,1.24),(1.48,1.11))):
        z=.075+i*.118
        square_rings(g,0,y,z,w,d,.11,.038,'sand')
        batter_blocks(g,0,y,z,w,d,.11,.038,i)
        clipped(g,0,y,z+.089,w-.015,d-.015,.031,'limestone',.038)
    g.box(0,y,.311,1.26,.948,.57,'limestone')
    g.box(0,y,.312,1.291,.978,.119,'cinnabar')
    g.box(0,y,.315,1.302,.989,.024,'jade')
    for s in (-1,1):
        fret(g,s*.648,y,.325,.892,1 if s>0 else 3)
        fret(g,0,y+s*.491,.325,1.22,2 if s>0 else 0)
        g.box(s*.637,y+.053,.51,.035,.218,.169,'wood')
        g.box(s*.660,y+.053,.528,.018,.169,.118,'dark')
        for j in (-1,0,1):
            g.box(s*.670,y+.053+j*.046,.528,.013,.018,.120,'oak')
    fy=y-.474
    g.box(0,fy-.009,.31,.289,.033,.353,'dark')
    for s in (-1,1):
        g.box(s*.19,fy-.024,.311,.079,.080,.404,'jade')
        g.box(s*.419,fy-.018,.457,.171,.040,.142,'dark')
        for j in (-1,0,1):
            g.box(s*.419+j*.042,fy-.044,.460,.014,.021,.14,'oak')
        banner(g,s*.235,fy-.082,.714,.130,.332)
        g.box(s*.389,y+.489,.515,.181,.041,.158,'wood')
        g.box(s*.389,y+.514,.535,.132,.014,.112,'dark')
        g.box(s*.389,y+.522,.535,.018,.010,.115,'oak')
    # The green stone mask above the loom is visible beyond the straw overhang.
    g.box(0,fy-.137,.719,.530,.155,.145,'cinnabar')
    g.box(0,fy-.219,.733,.455,.018,.111,'jade')
    for s in (-1,1):
        front_disc(g,s*.087,fy-.237,.805,.035,'gilt_enamel',8)
        front_disc(g,s*.087,fy-.245,.803,.016,'dark',6)
        g.pillar(s*.088,fy-.239,.743,.005,.011,.030,'limestone',5)
    g.box(0,fy-.237,.749,.146,.02,.025,'carving')
    stair(g,0,-.891,.075,.49,4,.126,.059)
    bound_palm_roof(g)
    for xx in (.525,.808):
        g.pillar(xx,-.551,.08,.022,.018,.435,'wood',6)
    for j in range(5):
        x=.503+j*.067
        pts=[(x,-.309,.647),(x+.067,-.309,.647),(x+.067,-.580,.512),(x,-.580,.512)]
        painted_face(g,pts,'team' if j!=2 else 'jade',(0,-1,1))
    vase(g,.702,-.559,.078,.072,.132,'cinnabar')
    vase(g,-.585,-.548,.078,.098,.182,'sand')
    return {}


def northern_solar_settlement(g,style,house):
    if style=='nordic_viking':
        return northern_croft(g) if house else northern_assembly(g)
    return solar_weaver(g) if house else solar_assembly(g)
