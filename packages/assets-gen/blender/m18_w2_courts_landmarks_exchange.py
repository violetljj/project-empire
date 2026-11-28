"""Florentine portico, galleries and drum of the imperial exchange."""

from math import cos, pi, sin, tau

from building_craft import Joinery
from royal_masonry import clipped, place, spun


def florentine_light(g,x,y,z,w,h,yaw):
    """Round-headed amber glass, recessed behind the projecting archivolt and sill."""
    from gen_guilds import panel
    f=Joinery()
    r=w/2
    spring=h-r
    def inset(radius,bottom,depth,tag):
        outline=[(-radius,bottom),(radius,bottom)]+[(radius*cos(j*pi/6),spring+radius*sin(j*pi/6)) for j in range(7)]
        panel(f,[(u,depth,v) for u,v in outline],(0,-1,0),tag)
    def strip(l,b,rr,t,tag):
        panel(f,[(l,-.023,b),(rr,-.023,b),(rr,-.023,t),(l,-.023,t)],(0,-1,0),tag)
    inset(r+.025,-.016,-.003,'carved')
    inset(r,.006,-.011,'dark')
    inset(r*.81,.023,-.016,'glasshoney')
    strip(-.006,.021,.006,h-.037,'bronze')
    for level in (.48*spring,spring):
        strip(-w*.40,level,w*.40,level+.012,'bronze')
    if w>.14:
        f.box(0,-.012,-.031,w+.071,.066,.031,'creamstone')
    place(g,f,x,y,z,yaw)


def gilt_cupola(g,y,z,r,h):
    """A meridian rib stands proud of each hand-seamed, slightly cambered copper gore."""
    count,rows=16,7
    def pt(level,azimuth,relief=0):
        a=(pi/2-.102)*level/rows
        width=r*cos(a)+relief*cos(a)
        return (width*cos(azimuth),y+width*sin(azimuth),z+h*sin(a)+relief*sin(a))
    for i in range(count):
        a=tau*i/count
        b=tau*(i+1)/count
        for j in range(rows):
            pts=[pt(j,a),pt(j,(a+b)/2,.011),pt(j,b),pt(j+1,b),
                 pt(j+1,(a+b)/2,.011),pt(j+1,a)]
            # The transverse lap at the bottom catches light without a separate hoop.
            pts.extend((x,y0,zz-.009) for x,y0,zz in pts[:3])
            pigment=('gilt','gilt','giltlit','gilt','giltshade','gilt')[(i*7+j//2)%6]
            g.solid(pts,[(0,1,4,5),(1,2,3,4),(0,6,7,1),(1,7,8,2)],pigment)
        # A raised triangular seam only needs its two exposed slopes.
        rib=[pt(j,a+da,delta) for j in range(rows+1) for da,delta in
             ((-.013,.012),(0,.025),(.013,.012))]
        g.solid(rib,[(3*j+k,3*j+k+1,3*j+k+4,3*j+k+3) for j in range(rows) for k in (0,1)],
                ['giltlit','giltshade']*rows)
    top=z+h
    spun(g,0,y,[(top-.016,.126),(top+.012,.146),(top+.037,.122),
                (top+.174,.104),(top+.184,.135),(top+.230,.108),
                (top+.275,.053),(top+.292,.019)],12,
         ['giltshade','giltlit','dusk','creamstone','gilt','giltlit','gilt'])
    for j in range(8):
        a=tau*j/8
        g.pillar(.110*cos(a),y+.110*sin(a),top+.031,.013,.012,.146,'shell',6)
    spun(g,0,y,[(top+.285,.015),(top+.320,.031),(top+.342,.013),(top+.362,.005)],8,
         ['bronze','gilt','giltlit'])


def exchange_hip(g,w,d,z,rise):
    """Short strips of curved terracotta above the arcades, with splayed hip ends."""
    hw,hd=w/2,d/2
    ends=hw-hd*.72
    corners=[(-hw,-hd,z),(hw,-hd,z),(hw,hd,z),(-hw,hd,z)]
    g.solid(corners+[(-ends,0,z+rise),(ends,0,z+rise)],
            [(0,1,5,4),(1,2,5),(2,3,4,5),(3,0,4),(3,2,1,0)],'claydark')
    for s in (-1,1):
        for row in range(3):
            def point(f,u,lip):
                return (u*(ends+f*(hw-ends)),s*(f*hd+.004),z+rise*(1-f)+lip)
            cuts=[-1]+[-1+(k+.5*(row%2))/5 for k in range(11) if 0<k+.5*(row%2)<10]+[1]
            for k,(u,v) in enumerate(zip(cuts,cuts[1:])):
                t,edge=row/3,(row+1)/3
                pts=[point(t,u,.010),point(t,v,.010),point(edge,v,.017),point(edge,u,.017),
                     point(edge,u,.005),point(edge,v,.005)]
                g.solid(pts,[(0,1,2,3),(3,2,5,4)],'claylit' if (k+2*row)%5==0 else 'clay')
    g.stick((-ends,0,z+rise+.018),(ends,0,z+rise+.018),.045,'claylit',n=6)


def exchange_column(g,x,y,z,h):
    """Engaged Ionic scrolls, shadowed neck and shallow fluting on a continuous shaft."""
    from gen_guilds import panel
    levels=[(0,.094),(.05,.093),(.079,.077),(.105,.068),(.38,.073),
            (.834,.059),(.857,.071),(.888,.065),(.937,.096)]
    spun(g,x,y,[(z+t*h,r) for t,r in levels],10,['ashlar','creamstone','carved','creamstone',
         'creamstone','carved','creamstone','ashlar'],pi/10)
    g.box(x,y,z+h*.931,.197,.183,.073,'creamstone')
    for s in (-1,1):
        xx=x+s*.073
        disc=[(xx+.027*cos(a*pi/4),y-.090,z+.915*h+.027*sin(a*pi/4)) for a in range(8)]
        panel(g,disc,(0,-1,0),'carved')


def exchange_gallery(g,sign):
    from m18_w2_courts_landmarks_arcades import street_arch
    from royal_masonry import crest_banner
    x,y=1.52*sign,-.60
    local=Joinery()
    for i in range(5):
        xx=(i-2)*.46
        street_arch(local,xx,-.182,.142,.46,.364,.602,.169,.212,.939,('shell','creamstone','ashlar'))
    local.box(0,0,.926,2.326,.414,.076,'carved')
    local.box(0,0,1.00,2.375,.453,.038,'creamstone')
    exchange_hip(local,2.405,.493,1.029,.138)
    place(g,local,x,y,yaw=pi/2)
    crest_banner(g,x,y-1.181,.966,.205,.525)
    # The end bay faces the plaza entrance and frames its guild standard.
    for d in (-1,1):
        xx=x+d*.17
        g.box(xx,y-1.145,.146,.07,.102,.758,'carved')
        g.box(xx,y-1.147,.142,.102,.126,.059,'ashlar')


def imperial_exchange(g):
    from m18_w2_courts_landmarks_arcades import painted_courses
    from gen_guilds import panel
    from royal_masonry import crest_banner
    clipped(g,0,0,.066,3.72,3.66,.077,'ashlar',.069)
    # The flush cartouches in the travertine pavement leave the approach to the portico open.
    for row in range(4):
        for col in range(5):
            x,y=(col-2)*.49,-1.57+row*.323
            def cartouche(w,d,z,color):
                a,b=w/2,d/2
                points=[(x+u,y+v,z) for u,v in ((-a+.023,-b),(a-.023,-b),(a,-b+.023),
                        (a,b-.023),(a-.023,b),(-a+.023,b),(-a,b-.023),(-a,-b+.023))]
                panel(g,points,(0,0,1),color)
            cartouche(.464,.298,.146,'claydark')
            cartouche(.409,.245,.148,'creamstone')
            cartouche(.380,.216,.150,'ashlar' if (col+row)%2 else 'chalk')
            panel(g,[(x-.058,y,.152),(x,y-.055,.152),(x+.058,y,.152),(x,y+.055,.152)],(0,0,1),'carved')
    cy=.72
    clipped(g,0,cy,.139,3.14,1.99,.134,'ashlar')
    g.box(0,cy,.260,1.93,1.90,1.382,'shell')
    for sign in (-1,1):
        x=sign*1.218
        g.box(x,cy,.251,.655,1.84,1.106,'shell')
        roof=Joinery()
        exchange_hip(roof,1.961,.744,1.369,.197)
        place(g,roof,x,cy,yaw=pi/2)
        for side in (-1,1):
            y=cy+side*.928
            florentine_light(g,x,y,.476,.209,.498,pi if side==1 else 0)
            for k in (-1,1):
                florentine_light(g,x+k*.139,y,1.073,.096,.149,pi if side==1 else 0)
        outer=x+sign*.332
        for k in range(4):
            florentine_light(g,outer,cy+(k-1.5)*.425,.491,.199,.492,sign*pi/2)
            florentine_light(g,outer,cy+(k-1.5)*.425,1.078,.126,.156,sign*pi/2)
        for z,h in ((.28,.043),(1.014,.046),(1.300,.070)):
            g.box(x,cy,z,.695,1.888,h,'creamstone')
    for i in range(5):
        clipped(g,0,-.764+i*.083,.145,2.13-i*.041,.113,.032+i*.042,'creamstone',.013)
    clipped(g,0,-.390,.217,1.992,.499,.130,'carved',.026)
    for xx in (-.81,-.49,-.165,.165,.49,.81):
        exchange_column(g,xx,-.544,.338,1.115)
    for y,yaw in ((-.237,0),(1.679,pi)):
        facade=Joinery()
        painted_courses(facade,0,0,.267,1.930,1.346,('carved','shell','creamstone'),8)
        place(g,facade,0,y,yaw=yaw)
        for i in (-1,0,1):
            florentine_light(g,i*.553,y-.004*cos(yaw),.392,.282,.712,yaw)
        for i in range(5):
            florentine_light(g,(i-2)*.329,y-.004*cos(yaw),1.219,.145,.233,yaw)
    for z,w,d,h in ((1.577,2.0,1.945,.067),(1.639,2.028,1.972,.066)):
        clipped(g,0,cy,z,w,d,h,'creamstone',.026)
    g.box(0,-.392,1.446,2.092,.429,.115,'carved')
    g.box(0,-.402,1.551,2.158,.453,.043,'creamstone')
    for i in range(20):
        g.box((i-9.5)*.102,-.626,1.515,.039,.042,.043,'creamstone')
    g.front([(-1.102,1.588),(1.102,1.588),(0,1.934)],-.637,.443,'ashlar')
    g.front([(-.934,1.625),(.934,1.625),(0,1.875)],-.644,.022,'carved')
    # Tiles run down either slope; the pediment shelters a gilded coin and laurel fronds.
    for side in (-1,1):
        for j in range(3):
            y=-.628+j*.142
            for k in range(5):
                x0,x1=side*.217*k,side*.217*(k+1)
                def roof_z(x): return 1.945-abs(x)*.314
                panel(g,[(x0,y,roof_z(x0)),(x1,y,roof_z(x1)+.010),
                         (x1,y+.139,roof_z(x1)+.010),(x0,y+.139,roof_z(x0))],
                      (side*.314,0,1),'claylit' if (k+2*j)%5==0 else 'clay')
        for j in range(4):
            x=side*(.085+.067*j)
            z=1.646+.013*j
            panel(g,[(x,-.650,z),(x+side*.078,-.650,z+.041),
                     (x+side*.040,-.650,z+.046)],(0,-1,0),'gilt')
    for radius,y,tag in ((.081,-.652,'giltshade'),(.063,-.654,'giltlit')):
        panel(g,[(radius*cos(i*tau/12),y,1.724+radius*sin(i*tau/12)) for i in range(12)],(0,-1,0),tag)
    for s in (-1,1):
        g.stick((0,-.650,1.939),(s*1.103,-.650,1.586),.052,'creamstone')
    crest_banner(g,0,-.652,1.519,.267,.592)
    # A distinct shadow line separates the dome's fenestrated drum from the wings.
    drum_y=.725
    spun(g,0,drum_y,[(1.69,.862),(1.728,.883),(1.774,.833),(2.106,.825),
                      (2.127,.877),(2.163,.881),(2.186,.841)],16,
         ['carved','creamstone','shell','carved','creamstone','giltshade'],pi/16)
    for i in range(16):
        a=tau*i/16
        florentine_light(g,.816*sin(a),drum_y-.816*cos(a),1.795,.162,.269,a)
        b=a+pi/16
        g.pillar(.837*sin(b),drum_y-.837*cos(b),1.764,.021,.018,.337,'creamstone',6)
    gilt_cupola(g,drum_y,2.179,.851,.856)
    for sign in (-1,1):
        exchange_gallery(g,sign)
