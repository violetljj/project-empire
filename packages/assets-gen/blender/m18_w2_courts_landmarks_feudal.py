"""The guild balances and iron standards of the two Feudal Age courts."""

from math import cos, pi, sin, sqrt, tau

from building_craft import Joinery, barrel, doorway
from gen_wave4_workshops import PAINT as WORKSHOP, pitched_roof, wall_course
from royal_masonry import clipped, opening, place, spun

ROOF_TAGS = ('fired', 'oxide', 'clay', 'slate1', 'slate2', 'slate3', 'truss', 'honey')
PAINT = {tag: WORKSHOP[tag] for tag in ROOF_TAGS} | {
    'buff': ('c3aa89', 'stone'), 'paleash': ('dac2a0', 'stone'),
    'honeyash': ('cab18a', 'masonry'), 'sandash': ('c5ab94', 'stone'),
    'coolash': ('aaa99e', 'granite'), 'grayash': ('aca292', 'stone'),
    'doveash': ('bbb6a7', 'stone'), 'tinash': ('acaea6', 'stone'),
    'vaultgold': ('edb852', 'gilt_bronze'), 'burnished': ('e9c878', 'gold'),
    'pan': ('c48651', 'bronze'), 'steeltrim': ('b3b1aa','steel'), 'forged': ('66656b', 'cast_iron'),
}
LIME = ('buff', 'paleash', 'honeyash', 'sandash')
GREY = ('coolash', 'grayash', 'doveash', 'tinash')


def faced_walls(g, x, y, z, w, d, h, rows, colors, unit=.235, front=True):
    """A continuous mortar core carries four individually laid external beds."""
    g.box(x,y,z,w,d,h,'mortar')
    for row in range(rows):
        bottom=z+row*h/rows
        for face,(px,py,span,yaw) in enumerate(((x,y-d/2,w,0),(x+w/2,y,d,pi/2),
                                               (x,y+d/2,w,pi),(x-w/2,y,d,-pi/2))):
            if front or face:
                wall_course(g,px,py,bottom,span,h/rows,row,max(2,round(span/unit)),
                            colors,yaw,row+face*7)


def arc_trim(g,x,y,spring,r,rise,width,depth,tone,segments=12):
    for i in range(segments):
        a=(i+.027)*pi/segments
        b=(i+.973)*pi/segments
        loops=[]
        for yy,thick in ((y+.020,width*.88),(y,width),(y-depth,width*.88)):
            loops.append([(x+(r+bump)*cos(t),yy,spring+(rise+bump)*sin(t))
                          for t,bump in ((a,0),(b,0),(b,thick),(a,thick))])
        g.rings(loops,tone if i%5 else 'creamstone')


def aperture(g,x,y,z,w,h,yaw=0):
    win=Joinery()
    r=w*.5
    sh=h-r*1.12
    contour=[(-r,0),(r,0)]+[(r*cos(j*pi/12),sh+1.12*r*sin(j*pi/12)) for j in range(13)]
    win.front(contour,-.032,.014,'glasshoney')
    for side in (-1,1):
        win.bevel_box(side*(r+.014),-.032,0,.037,.045,sh,'carved',.005)
    arc_trim(win,0,-.047,sh,r,1.12*r,.029,.014,'carved',10)
    # Cut diagonal lead cames to the rounded head of the amber lights.
    def height(xx):
        return sh+1.12*sqrt(max(0,r*r-xx*xx))
    for sign in (-1,1):
        for j in range(-1,7):
            ends=[]
            c=j*.079
            for k in range(37):
                xx=-r+k*w/36
                zz=c+sign*xx*1.5
                if .005<zz<height(xx)-.004:
                    ends.append((xx,-.049,zz))
            if len(ends)>1:
                win.stick(ends[0],ends[-1],.005,'bronze')
    win.bevel_box(0,-.023,-.026,w+.085,.095,.030,'creamstone',.006)
    place(g,win,x,y,z,yaw=yaw)


def finial(g,x,y,z,scale=1):
    profile=[(0,.034),(.025,.049),(.044,.038),(.072,.020),(.096,.035),
             (.127,.039),(.155,.018),(.199,.003)]
    spun(g,x,y,[(z+a*scale,b*scale) for a,b in profile],12,
         ['vaultgold','burnished','vaultgold','vaultgold','burnished','vaultgold','burnished'])


def gable(g,x,y,eave,span,length,rise,rows,cols,clay,yaw=0):
    part=Joinery()
    part.front([(-span*.46,eave),(span*.46,eave),(0,eave+rise-.032)],
               -length*.475,length*.95,'buff' if clay else 'grayash')
    pitched_roof(part,0,0,eave,span,length,rise,rows,cols,clay=clay)
    for side in (-1,1):
        for edge in (-1,1):
            part.stick((0,edge*length*.5,eave+rise+.018),
                       (side*span*.505,edge*length*.5,eave+.017),
                       .048,'oratory' if clay else 'grayash',n=6)
    place(g,part,x,y,yaw=yaw)


def column(g,x,y,z,h):
    profile=[(0,.097),(.043,.097),(.069,.080),(.080,.086),(.109,.073),
             (.145,.055),(.80,.049),(.83,.058),(.86,.054),(.92,.076),(.96,.091),(1,.091)]
    spun(g,x,y,[(z+p*h,r) for p,r in profile],12,
         ['creamstone','carved','paleash','carved','creamstone','paleash','carved',
          'creamstone','paleash','carved','creamstone'])
    for k in range(7):
        a=tau*k/7
        g.stick((x+.051*cos(a),y+.051*sin(a),z+.85*h),
                (x+.083*cos(a+.19),y+.083*sin(a+.19),z+.95*h),.019,'carved',.035,n=5)


def gold_cupola(g,x,y,z,r,h):
    # Concentric belts of convex repoussé plates change gauge towards the finial.
    spun(g,x,y,[(z-.050,r*.96),(z-.028,r*1.04),(z+.015,r*1.045),(z+.045,r)],
         36,['burnished','vaultgold','burnished'])
    for row in range(7):
        n=max(8,round(32*cos((row+.4)*pi/15)))
        for j in range(n):
            ang=(j+.5*(row%2))*tau/n
            def point(t,u,lift):
                phi=(row+t)*pi/14
                rr=r*cos(phi)+lift*cos(phi)
                return (x+rr*cos(ang+tau*u/n),y+rr*sin(ang+tau*u/n),z+h*sin(phi)+lift*sin(phi))
            perimeter=[point(t,u,.003) for t,u in
                       ((.009,.16),(.009,.84),(.13,.995),(.83,.995),
                        (.995,.85),(.995,.15),(.84,.005),(.14,.005))]
            verts=perimeter+[point(.50,.50,.012+(j%3)*.0007)]
            g.solid(verts,[(k,(k+1)%8,8) for k in range(8)],'vaultgold' if (j+row)%4 else 'burnished')
    finial(g,x,y,z+h-.018,1.27)


def treasury_tower(g,x,y):
    r=.367
    spun(g,x,y,[(.083,r+.042),(.175,r+.042),(.220,r),(.289,r),(2.045,r),
                (2.086,r+.031),(2.127,r+.047)],32,
         ['buff','creamstone','paleash','honeyash','carved','creamstone'])
    # Tapered edge cuts follow the round wall instead of intersecting box-shaped courses.
    for row in range(13):
        n=16
        z=.25+row*.134
        for j in range(n):
            a=(j+.5*(row%2))*tau/n
            b=a+tau/n
            angles=(a+.008,(a+b)/2,b-.008)
            loops=[[(x+rr*cos(t),y+rr*sin(t),zz) for t,rr in
                    [(v,outer) for v in angles]+[(v,r-.006) for v in reversed(angles)]]
                   for zz,outer in ((z,r+.004),(z+.016,r+.014),(z+.126,r+.009))]
            g.rings(loops,LIME[(3*j+row)%4])
    for angle in (0,pi/2,pi,-pi/2):
        for z in (.38,1.59):
            aperture(g,x+r*sin(angle),y-r*cos(angle),z,.121,.279,angle)
    for k in range(18):
        a=tau*k/18
        g.stick((x+.366*cos(a),y+.366*sin(a),2.012),
                (x+.395*cos(a),y+.395*sin(a),2.087),.045,'creamstone',.068,n=6)
    gold_cupola(g,x,y,2.121,.411,.334)
    from gen_m10a_age_landmarks import treasury_banner
    treasury_banner(g,x,y-r-.032,1.51)


def balance(g,x,y,z):
    spun(g,x,y,[(z,.133),(z+.042,.129),(z+.069,.096),(z+.10,.058),
                (z+.14,.036),(z+.63,.027),(z+.67,.051)],16,
         ['vaultgold','burnished','vaultgold','burnished','vaultgold','burnished'])
    finial(g,x,y,z+.65,.51)
    for side in (-1,1):
        a=x+side*.239
        g.stick((x,y,z+.574),(a,y,z+.550),.027,'burnished',.018,n=8)
        g.stick((a,y,z+.550),(a,y,z+.523),.021,'vaultgold',n=8)
        for k in range(3):
            t=tau*k/3
            g.stick((a,y,z+.526),(a+.129*cos(t),y+.129*sin(t),z+.235),.008,'burnished',n=5)
        spun(g,a,y,[(z+.157,.028),(z+.174,.073),(z+.198,.107),
                    (z+.234,.137),(z+.247,.137),(z+.216,.106),(z+.182,.047)],
             20,['pan','pan','pan','burnished','pan','pan'])


def build_eco(g):
    from gen_m10a_age_landmarks import feudal_steps
    clipped(g,.03,0,.074,2.64,2.28,.123,'buff',.050)
    feudal_steps(g,.30,-1.30,.073,1.94,3,.085,.04)
    faced_walls(g,.13,.46,.191,2.15,1.24,.765,5,LIME,.255)
    faced_walls(g,.13,.095,.949,2.15,1.97,.791,5,LIME,.255)
    for xx in (-.37,.30,.97):
        opening(g,xx,-.916,.202,.264,.420,.279,.044,.206)
        column(g,xx-.306,-.925,.200,.437)
        for offset in (-.103,.103):
            aperture(g,xx+offset,-.907,1.123,.116,.376)
    column(g,1.272,-.925,.200,.437)
    for yy in (-.53,.12,.78):
        aperture(g,1.211,yy,1.121,.193,.377,pi/2)
        if yy>0:
            aperture(g,1.211,yy,.356,.158,.324,pi/2)
    for xx in (-.65,.11,.87):
        aperture(g,xx,1.085,1.112,.187,.404,pi)
        aperture(g,xx,1.085,.384,.157,.365,pi)
    for z in (.979,1.687):
        g.bevel_box(.13,.095,z,2.223,2.012,.056,'creamstone',.011)
    gable(g,.13,.095,1.744,2.12,2.36,.654,9,18,True,pi/2)
    # The reading-room dormer projects through the tiled pitch.
    dorm=Joinery()
    dorm.front([(-.237,1.85),(.237,1.85),(.237,2.12),(0,2.36),(-.237,2.12)],
               -.742,.47,'buff')
    for side in (-1,1):
        aperture(dorm,side*.092,-.746,1.885,.117,.205)
        dorm.stick((side*.265,-.760,2.106),(0,-.760,2.385),.039,'creamstone',n=6)
    pitched_roof(dorm,0,-.517,2.11,.51,.52,.251,3,5,clay=True)
    place(g,dorm,.29,0)
    clipped(g,.91,.57,2.03,.159,.155,.442,'honeyash',.015)
    clipped(g,.91,.57,2.443,.183,.181,.068,'carved',.013)
    treasury_tower(g,-.978,-.648)
    balance(g,.354,-.939,.226)
    for x in (-.314,1.008):
        g.bevel_box(x,-.519,.208,.30,.257,.202,'oak',.019)
        for dx in (-.081,.081):
            g.bevel_box(x+dx,-.519,.217,.024,.267,.193,'iron',.005)
        g.bevel_box(x,-.658,.265,.053,.020,.063,'burnished',.007)
    for x,y in ((1.193,-1.074),(-.635,-1.083)):
        barrel(g,x,y,.173,.101,.199)


def merlon_walk(g,x,y,base,w,d):
    g.bevel_box(x,y,base,w+.087,d+.087,.080,'grayash',.012)
    for axis,width,depth in ((0,w,d),(1,d,w)):
        for side in (-1,1):
            part=Joinery()
            part.bevel_box(0,0,.072,width+.018,.084,.109,'doveash',.008)
            count=max(3,round(width/.165))
            for k in range(count):
                xx=(k+.5)*width/count-width/2
                part.bevel_box(xx,0,.168,width/count*.59,.091,.114,'coolash',.011)
                part.bevel_box(xx,0,.269,width/count*.64,.102,.027,'doveash',.005)
            place(g,part,x+(side*depth/2 if axis else 0),y+(0 if axis else side*depth/2),
                  base,yaw=pi/2 if axis else 0)


def tower_standard(g,x,y,z):
    g.stick((x,y,z),(x,y,z+.529),.029,'oak',n=8)
    finial(g,x,y,z+.511,.39)
    rings=[]
    for k in range(8):
        t=k/7
        at=x+.37*t
        yy=y+.042*sin(t*tau-.21)
        zz=z+.474-.049*t+.018*sin(t*tau)
        rings.append([(at,yy,zz),(at,yy,zz-.157+.025*t),
                      (at,yy+.009,zz-.157+.025*t),(at,yy+.009,zz)])
    g.rings(rings,'team')
    for k in range(7):
        g.stick(rings[k][0],rings[k+1][0],.011,'vaultgold',n=5)


def anvil(g,x,y,z):
    # Cross-sections of the waist, horn and heel in dark wrought steel.
    clipped(g,x,y,z,.610,.321,.076,'vaultgold',.048)
    clipped(g,x,y,z+.055,.562,.303,.115,'grayash',.054)
    clipped(g,x,y,z+.154,.483,.275,.049,'burnished',.036)
    for s in (-1,1):
        for xx in (-.191,-.095,0,.095,.191):
            g.stick((x+xx,y+s*.147,z+.175),(x+xx,y+s*.158,z+.175),.016,'iron',n=6)
    silhouette=[(-.196,0),(.181,0),(.174,.045),(.084,.079),(.072,.135),(.118,.187),
                (.185,.194),(.185,.238),(-.182,.238),(-.182,.183),(-.100,.163),
                (-.077,.111),(-.111,.061),(-.183,.038)]
    g.front([(x+u,z+.205+v) for u,v in silhouette],y-.085,.170,'forged')
    g.bevel_box(x,y,z+.437,.394,.184,.024,'steeltrim',.006)
    g.stick((x-.157,y,z+.399),(x-.336,y,z+.411),.122,'forged',.015,n=12)
    g.stick((x+.155,y,z+.397),(x+.265,y,z+.416),.093,'forged',.060)


def build_mil(g):
    from gen_m10a_age_landmarks import feudal_steps, yard_fire
    clipped(g,0,.102,.073,2.61,2.12,.151,'coursedbase',.041)
    faced_walls(g,0,.321,.209,2.38,1.721,1.085,7,GREY,.278)
    gable(g,0,.321,1.293,1.901,2.491,.683,10,20,False,pi/2)
    for side in (-1,1):
        x=side*1.002
        faced_walls(g,x,-.489,.217,.509,.536,1.326,8,GREY,.236)
        clipped(g,x,-.489,.210,.560,.583,.109,'grayash',.030)
        clipped(g,x,-.489,.311,.537,.56,.048,'doveash',.017)
        for a in range(4):
            for k in (-1,0,1):
                part=Joinery()
                offset=k*.146
                part.stick((offset,-.253,1.365),(offset,-.305,1.536),.060,'doveash',.089,n=5)
                part.stick((offset,-.273,1.439),(offset,-.317,1.538),.065,'coolash',.076,n=4)
                place(g,part,x,-.489,yaw=a*pi/2)
        merlon_walk(g,x,-.489,1.523,.553,.561)
        aperture(g,x,-.774,1.124,.085,.177)
        from royal_masonry import crest_banner
        crest_banner(g,x,-.8,1.034,.265,.613)
        tower_standard(g,x-.121,-.490,1.625)
        for yy in (-.035,.415,.915):
            aperture(g,side*1.20,yy,.572,.151,.349,side*pi/2)
            clipped(g,side*1.19,yy+.175,.204,.143,.127,.789,'grayash',.014)
    g.box(0,-.571,.204,1.592,.379,.962,'grayash')
    doorway(g,0,-.765,.279,.793,.795)
    arc_trim(g,0,-.836,.669,.406,.393,.089,.037,'grayash',14)
    for sign in (-1,1):
        g.bevel_box(sign*.45,-.803,.233,.086,.115,.441,'doveash',.011)
        for j in range(2):
            for k in range(5):
                xx=sign*(.077+.058*k)
                g.stick((xx,-.822,.443+j*.215),(xx,-.841,.443+j*.215),.020,'bronze',n=7)
    g.bevel_box(0,-.61,1.146,1.629,.426,.073,'grayash',.014)
    for k in range(9):
        g.bevel_box((k-4)*.181,-.776,1.205,.106,.119,.125,'coolash',.011)
    # The muster clerk reads the drill from the three small roof gables.
    for xx in (-.45,0,.45):
        dorm=Joinery()
        dorm.front([(-.112,1.355),(.112,1.355),(.112,1.516),(0,1.645),(-.112,1.516)],
                   -.553,.242,'grayash')
        aperture(dorm,0,-.559,1.373,.103,.175)
        pitched_roof(dorm,0,-.439,1.520,.260,.272,.137,3,4)
        for side in (-1,1):
            dorm.stick((side*.141,-.583,1.514),(0,-.583,1.669),.026,'carved',n=5)
        place(g,dorm,xx,0)
    feudal_steps(g,0,-1.020,.106,1.38,3,.083,.049)
    for row in range(2):
        for k in range(12):
            g.bevel_box((k-5.5)*.218,-1.296+row*.155,.077,.211,.147,.033,'grayash' if (row+k)%3 else 'doveash',.009)
    anvil(g,0,-1.216,.115)
    for x in (-.847,.847):
        brazier=Joinery()
        yard_fire(brazier,0,0,0)
        for v in brazier.verts:
            v.x*=.70; v.y*=.70; v.z*=.67
        place(g,brazier,x,-1.197,.113)
    for x in (-1.05,1.05):
        finial(g,x,.321,1.991,.67)
