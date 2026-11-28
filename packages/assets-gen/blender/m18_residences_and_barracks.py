"""Imperial hôtel particulier and royal guard court, in logical tiles."""
from math import cos, pi, sin, tau

from building_craft import Joinery
from gen_buildings import weapon_rack
from m9c_fort_helpers import escutcheon, oak_portal, relief
from royal_masonry import clipped, crest_banner, lancet, opening, place, spun


PAINT = {
    'bourg_ochre': ('c29670', 'masonry'), 'bourg_buff': ('c9a781', 'masonry'),
    'bourg_honey': ('d7b691', 'stone'), 'bourg_rose': ('b88b6a', 'stone'),
    'bourg_linen': ('ded1ad', 'stone'), 'roof_ink': ('374552', 'shingle'),
    'roof_dove': ('627486', 'shingle'), 'roof_denim': ('4b637b', 'shingle'),
    'roof_lead': ('707c88', 'steel'), 'light_pane': ('d8a556', 'glazed_tile'),
    'haze_pane': ('947745', 'glazed_tile'), 'court_grit': ('ad9a7d', 'earth'),
    'ashlar': ('bab19d','masonry'), 'creamstone': ('dbd0b5','stone'),
    'shell': ('ccc3af','stone'), 'mortar': ('8b8276','masonry'),
    'mossstone': ('a49f8e','granite'), 'adze': ('9a7951','wood'),
    'wrought': ('44474a','cast_iron'), 'gilt': ('d0a75f','gilt_bronze'),
    'dusk': ('3c3833','stone'), 'glass': ('ad9362','glazed_tile'),
    'slateblue': ('516579','shingle'),
}


def ashlar_skin(g, x, y, z, w, d, h, rows, warm=False):
    g.box(x,y,z,w,d,h,'mortar')
    warm_stone = {'stone':'bourg_ochre','ashlar':'bourg_buff','shell':'bourg_honey','mossstone':'bourg_rose'}
    for side in range(4):
        length,offset = (w,d/2) if side%2==0 else (d,w/2)
        face = Joinery()
        relief(face,0,0,0,length,h,rows,max(2,round(length/.136)),seed=side+rows,bonded=True)
        if warm:
            face.materials = [warm_stone[k] for k in face.materials]
        a=side*pi/2
        place(g,face,x+sin(a)*offset,y-cos(a)*offset,z,a)


def slate(g,x,y,z,w,d,rise,rows,columns,yaw=0):
    """Continuous sheath with overlapped, staggered, point-clipped quarried slates."""
    roof=Joinery()
    roof.solid([(-w/2,-d/2,0),(w/2,-d/2,0),(w/2,d/2,0),(-w/2,d/2,0),
                (w/2,0,rise),(-w/2,0,rise)],
               [(0,1,2,3),(0,1,4,5),(2,3,5,4),(0,3,5),(1,4,2)],'roof_ink')
    colors=('roof_denim','roof_ink','roof_denim','roof_dove','roof_denim','roof_ink','roof_denim')
    for sign in (-1,1):
        for i in range(rows):
            breaks=[0]+[(j+.5*(i%2))/columns for j in range(columns) if j+.5*(i%2)>0]+[1]
            for j,(left,right) in enumerate(zip(breaks,breaks[1:])):
                xa,xb=(left-.5)*w+.001,(right-.5)*w-.001
                start,end=i/rows,(i+1)/rows
                def p(xx,t,offset):
                    return (xx,sign*d*.5*t,rise*(1-t)+offset)
                corners=[p(xa,start,.007),p(xb,start,.007),p(xb,end,.012),
                         p(xb-.006,end+.004,.012),p(xa+.005,end+.004,.012),p(xa,end,.012)]
                pts=corners+[(a,b,c-.010) for a,b,c in corners[2:]]
                roof.solid(pts,[(0,1,2,3,4,5),(2,6,7,3),(3,7,8,4),(4,8,9,5)],
                           colors[(j*3+i*5+j//4+sign)%len(colors)])
        roof.stick((-w/2,sign*d/2,0),(w/2,sign*d/2,0),.026,'roof_lead',n=8)
    for j in range(max(2,columns//2)):
        n=max(2,columns//2)
        roof.stick((w*(j/n-.5),0,rise+.017),(w*((j+1)/n-.5)-.001,0,rise+.017),.047,'roof_lead',n=8)
    place(g,roof,x,y,z,yaw)


def paving(g,w,d,yard=False):
    """A chamfered curb with individual worn pavers at each side."""
    clipped(g,0,0,0,w,d,.038,'mossstone',.068)
    clipped(g,0,0,.033,w-.052,d-.052,.030,'court_grit' if yard else 'shell',.046)
    for side in range(4):
        sidepart=Joinery()
        length,depth = (w,d) if side%2==0 else (d,w)
        n=round(length/.19)
        for i in range(n):
            x=(length-.12)*((i+.5)/n-.5)
            clipped(sidepart,x,0,.055,(length-.12)/n-.004,.086,.023,('stone','shell','ashlar')[i%3],.006)
        a=side*pi/2
        place(g,sidepart,sin(a)*(depth/2-.058),-cos(a)*(depth/2-.058),0,a)


def casement(g,x,y,z,w,h):
    g.box(x,y,z,w,.041,h,'bourg_linen')
    g.box(x,y-.023,z+.015,w-.032,.026,h-.031,'wood')
    for i in range(2):
        for j in range(2):
            hh=.28*h if j else .53*h
            zz=z+h*(.665 if j else .07)
            g.box(x+(i-.5)*w*.43,y-.039,zz,w*.36,.012,hh,
                  'light_pane' if (i+j)%2 else 'haze_pane')
    for xx in (-.45,0,.45):
        g.box(x+xx*w,y-.046,z+.011,.010 if xx else .016,.014,h-.022,'oak')
    g.box(x,y-.046,z+h*.617,w-.02,.014,.012,'oak')
    clipped(g,x,y-.021,z-.016,w+.043,.085,.027,'bourg_linen',.006)
    clipped(g,x,y-.018,z+h-.003,w+.04,.076,.024,'bourg_linen',.006)


def stone_dormer(g,x,front,z,w,h,rise,gothic):
    panel=Joinery()
    panel.front([(-w/2,0),(w/2,0),(w/2,h),(0,h+rise),(-w/2,h)],0,.32,'ashlar')
    for s in (-1,1):
        panel.front([(0,h+rise+.025),(s*w*.59,h-.006),(s*w*.59,h-.044),(0,h+rise-.010)],
                    -.023,.36,'roof_denim')
        panel.stick((s*w*.57,-.035,h-.023),(0,-.035,h+rise+.021),.026,'bourg_linen')
    if gothic:
        for s in (-1,1):
            lancet(panel,s*w*.160,-.023,.016,w*.282,h*.98,glow=False)
    else:
        casement(panel,0,-.018,.020,w*.73,h*.85)
    for s in (-1,1):
        panel.stick((0,-.038,h+.018),(s*w*.23,-.038,h+rise*.48),.012,'bourg_linen',n=6)
    spun(panel,0,-.02,[(h+rise+.014,.014),(h+rise+.035,.020),(h+rise+.074,.003)],8,
         ['bourg_linen','bourg_linen'])
    place(g,panel,x,front,z)


def iron_scroll(g,x,y,z,w,h):
    """Matched C-scrolls are the wrought balcony infill, not solid boards."""
    for s in (-1,1):
        path=[]
        for i in range(15):
            t=i/14
            angle=-pi*.50+t*1.73*pi
            radius=1-t*.68
            path.append((x+s*w*(.20+.23*radius*cos(angle)),y,z+h*(.50+.44*radius*sin(angle))))
        for a,b in zip(path,path[1:]):
            g.stick(a,b,.0055,'wrought',n=5)


def balcony(g,y,z):
    for sign in (-1,1):
        g.front([(sign*.245-.039,z-.135),(sign*.245+.039,z-.135),(sign*.245+.052,z),
                 (sign*.245-.052,z)],y-.091,.095,'bourg_linen')
        g.stick((sign*.245,y-.010,z-.139),(sign*.245,y-.15,z-.01),.060,'bourg_linen')
    clipped(g,0,y-.069,z,.707,.206,.041,'bourg_linen',.017)
    for level in (.058,.167):
        g.stick((-.328,y-.163,z+level),(.328,y-.163,z+level),.016,'wrought',n=6)
        for s in (-1,1):
            g.stick((s*.328,y-.163,z+level),(s*.328,y+.019,z+level),.015,'wrought',n=6)
    for i in range(7):
        x=(i-3)*.109
        g.stick((x,y-.163,z+.033),(x,y-.163,z+.176),.012,'wrought',n=5)
        if i<6: iron_scroll(g,x+.0545,y-.163,z+.048,.125,.107)


def stepped_end(g,x,y,z,depth,rise):
    face=Joinery()
    for sign in (-1,1):
        for i in range(5):
            u=sign*(i+.5)*depth/10
            high=(1-i/5)*rise+.037
            face.box(u,0,0,depth/10+.001,.067,high,'bourg_buff')
            clipped(face,u,0,high,depth/10+.018,.095,.027,'bourg_linen',.005)
    for i in (-1,0,1):
        xx=i*.061
        spun(face,xx,0,[(rise+.057,.024),(rise+.13,.021),(rise+.137,.028),
                        (rise+.153,.028)],8,['bourg_rose']*3)
        face.pillar(xx,0,rise+.153,.018,.018,.001,'dusk',8)
    place(g,face,x,y,z,pi/2)


def house(g):
    w,d,z,eave,rise=1.57,1.31,.064,1.63,.67
    y=.025
    paving(g,1.91,1.80)
    ashlar_skin(g,0,y,z,w,d,eave-z,14,True)
    for h,t in ((.091,.043),(.622,.035),(1.133,.036),(eave-.042,.056)):
        clipped(g,0,y,h,w+.058,d+.058,t,'bourg_linen',.018)
    for side in range(4):
        face=Joinery()
        span,offset=(w,d/2) if side%2==0 else (d,w/2)
        xs=([-.497,0,.497] if side%2==0 else [-.275,.275])
        for i,z0 in enumerate((.15,.718,1.222)):
            for x in xs:
                if side==0 and x==0 and i==0: continue
                casement(face,x,-.031,z0,.281 if x==0 else .210,.315 if i==0 else .291)
        angle=side*pi/2
        place(g,face,sin(angle)*offset,y-cos(angle)*offset,0,angle)
    fy=y-d/2
    opening(g,0,fy-.088,.076,.211,.288,.190,.048,.065)
    oak_portal(g,fy-.042,.076,.424,.481)
    for s in (-1,1):
        spun(g,s*.244,fy-.075,[(.077,.035),(.116,.047),(.135,.031),(.331,.028),(.359,.042)],
             10,['bourg_linen']*4)
    balcony(g,fy-.039,.61)
    crest_banner(g,.375,fy-.090,1.065,.124,.372)
    for s in (-1,1):
        stepped_end(g,s*w*.5,y,eave,d+.048,rise)
    slate(g,0,y,eave,w-.006,d+.090,rise,17,26)
    for x in (-.36,.36):
        stone_dormer(g,x,fy+.070,eave+.09,.253,.240,.147,False)
    # Oriel corbels taper to a pendant below the second-floor sill.
    x,oy=.746,fy+.005
    oriel=[(.675,.018),(.73,.055),(.772,.054),(.818,.109),(.838,.106),(.891,.166),
           (.915,.181),(.947,.180),(.961,.156),(1.069,.153),(1.093,.176),(1.113,.152),
           (1.539,.153),(1.562,.171),(1.589,.171)]
    spun(g,x,oy,oriel,8,['bourg_linen' if i%3 else 'ashlar' for i in range(len(oriel)-1)],pi/8)
    for j in range(8):
        a=j*pi/4
        face=Joinery()
        casement(face,0,0,1.141,.097,.347)
        place(g,face,x+sin(a)*.145,oy-cos(a)*.145,0,a)
    for i in range(7):
        r=.180*(1-i/7)+.007
        spun(g,x,oy,[(1.584+i*.044,r),(1.632+i*.044,r-.026)],8,['roof_denim' if i%2 else 'roof_ink'],pi/8)
    spun(g,x,oy,[(1.893,.016),(1.912,.023),(1.938,.004)],8,['gilt','gilt'])


def drum(g,x,y):
    rings=[(.059,.252),(.132,.251),(.31,.230),(.781,.217),(.812,.241),(.852,.247)]
    spun(g,x,y,rings,20,['mossstone','ashlar','mortar','shell','creamstone'])
    for row in range(7):
        z=.137+row*.091
        r=.231+.014*max(0,.31-z)/.18-.009*row/7
        for i in range(12):
            a=(i+row*.5)*tau/12+.011
            b=a+tau/12-.021
            quad=[(x+rr*cos(v),y+rr*sin(v),zz) for zz,rr in ((z,r),(z+.088,r-.001))
                  for v in (a,(a+b)/2,b)]
            # Exposed tower ashlar facets; bed and head joints reveal the darker stone behind.
            g.solid(quad,[(0,1,4,3),(1,2,5,4)],('stone','ashlar','shell','ashlar')[(3*i+row)%4])
    for i in range(10):
        a=i*tau/10
        pts=[(x+rr*cos(u),y+rr*sin(u)) for rr,u in
             ((.180,a-.167),(.243,a-.167),(.247,a),(.243,a+.167),(.180,a+.167))]
        g.horizontal(pts,.846,.105,'ashlar')
    for a in (0,pi/2,-pi/2):
        face=Joinery()
        face.front([(-.012,0),(.012,0),(.015,.101),(0,.119),(-.015,.101)],0,.006,'dusk')
        place(g,face,x+.233*sin(a),y-.233*cos(a),.52,a)


def wall_run(g,x,y,length,yaw):
    segment=Joinery()
    ashlar_skin(segment,0,0,.059,length,.107,.422,4)
    clipped(segment,0,0,.478,length+.012,.141,.037,'creamstone',.007)
    n=max(1,round(length/.209))
    for i in range(n):
        clipped(segment,length*((i+.5)/n-.5),0,.512,length/n*.58,.128,.103,'ashlar',.010)
    place(g,segment,x,y,0,yaw)


def gallery(g,x,side):
    # A lean timber aisle inside the low curtain provides a sheltered muster area.
    p=Joinery()
    for j in range(4):
        xx=(j-1.5)*.440
        for yy in (-.136,.136):
            p.box(xx,yy,.065,.046,.050,.451,'wood')
            for s in (-1,1):
                if (s<0 and j==0) or (s>0 and j==3): continue
                p.stick((xx,yy,.372),(xx+s*.116,yy,.496),.026,'oak')
        p.stick((xx,-.141,.515),(xx,0,.654),.040,'wood')
        p.stick((xx,.141,.515),(xx,0,.654),.040,'wood')
    for yy in (-.145,.145):
        p.box(0,yy,.484,1.54,.048,.039,'oak')
    slate(p,0,0,.515,1.58,.390,.171,4,14)
    place(g,p,x,-.183,0,side*pi/2)


def barracks(g):
    paving(g,2.91,2.90,True)
    w,d,cy,eave,rise=2.40,.81,.901,1.09,.713
    fy=cy-d/2
    # The front gallery has real unobstructed arches. Recess the armoury wall behind it.
    ashlar_skin(g,0,cy+.236,.065,w,.331,eave-.065,8)
    for s in (-1,1):
        ashlar_skin(g,s*(w/2-.060),cy,.065,.120,d,eave-.065,9)
        hall_end=Joinery()
        hall_end.front([(-d/2,0),(d/2,0),(0,rise)],-.028,.078,'ashlar')
        for side in (-1,1):
            hall_end.stick((side*d/2,-.036,.015),(0,-.036,rise+.018),.036,'creamstone')
        lancet(hall_end,0,-.050,.157,.117,.218,glow=False)
        place(g,hall_end,s*w/2,cy,eave,s*pi/2)
    span=w/5
    for j in range(5):
        xx=(j-2)*span
        opening(g,xx,fy,.065,.195,.448,.193,.044,.103)
        for k in range(8):
            left,right=k*pi/8,(k+1)*pi/8
            a,b=xx+.239*cos(left),xx+.239*cos(right)
            g.front([(a,.513+.237*sin(left)),(b,.513+.237*sin(right)),(b,.779),(a,.779)],
                    fy+.012,.083,'ashlar')
        if j%2:
            for k in (-1,1):
                sg=Joinery()
                escutcheon(sg,0,-.015,.342,.156,.236)
                sg.stick((0,.028,.067),(0,.030,.494),.034,'wood')
                place(g,sg,xx+k*.096,fy+.174)
        else:
            rack=Joinery()
            weapon_rack(rack,0,0)
            for v in rack.verts: v*=.56
            place(g,rack,xx,fy+.202,.026)
    ashlar_skin(g,0,fy+.052,.777,w,.104,eave-.777,3)
    for s in (-1,1):
        clipped(g,s*(w/2-.043),cy,eave+.524,.092,.129,.257,'creamstone',.008)
        clipped(g,s*(w/2-.043),cy,eave+.781,.119,.151,.034,'shell',.009)
        g.box(s*(w/2-.043),cy,eave+.815,.075,.100,.002,'dusk')
    slate(g,0,cy,eave,w+.071,d+.110,rise,12,22)
    for xx in (-.731,0,.731):
        stone_dormer(g,xx,fy-.035,eave+.010,.252,.206,.135,True)
    for s in (-1,1):
        wall_run(g,s*1.321,0,2.676,pi/2)
        wall_run(g,s*.953,-1.266,.802,0)
        drum(g,s*.507,-1.19)
        gallery(g,s*1.094,s)
        g.pillar(s*.507,-1.19,.849,.014,.014,.699,'wood',10)
        g.pillar(s*.507,-1.19,1.54,.029,.001,.089,'gilt',7)
        crest_banner(g,s*.507+s*.097,-1.19,1.49,.177,.377)
    opening(g,0,-1.309,.075,.296,.332,.250,.053,.193)
    oak_portal(g,-1.268,.075,.594,.584)
    for s in (-1,1):
        for z in (.236,.429):
            g.box(s*.153,-1.292,z,.252,.024,.027,'wrought')
            for i in range(4):
                g.stick((s*(.052+i*.059),-1.315,z+.013),(s*(.052+i*.059),-1.300,z+.013),.014,'metal',n=6)
    escutcheon(g,0,-1.324,.719,.161,.166)
