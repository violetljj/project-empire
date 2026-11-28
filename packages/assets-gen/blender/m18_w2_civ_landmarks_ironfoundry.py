"""Iron-strapped blast furnace, tapped hearth, boiler, brick flue and maintenance walk."""
from math import cos, pi, sin, tau
from building_craft import Joinery
from royal_masonry import clipped, place
from m18_w2_civ_landmarks_ironwork import add, banner, dressed, paving, tube, turn


def bolt(g,position,axis,r=.016):
    turn(g,position,axis,[(0,r),(.007,r),(.011,r*.71)],6,'iron_bolt',pi/6)


def gear(g,x,y,z,r):
    turn(g,(x,y,z),(0,-1,0),[(0,r*.88),(.035,r*.88),(.046,r*.82),(.047,r*.72),
        (.008,r*.72)],36,['iron_cast','hall_boss','hall_brass','hall_boss'])
    for j in range(26):
        a=tau*j/26
        g.front([(x+k*r*cos(a+t),z+k*r*sin(a+t)) for k,t in
                 ((.85,-.105),(.99,-.061),(1,.044),(.87,.096))],
                y-.034,.047,'hall_boss')
    for j in range(7):
        a=j*tau/7
        g.stick((x+.025*cos(a),y-.023,z+.025*sin(a)),
                (x+r*.79*cos(a+.16),y-.023,z+r*.79*sin(a+.16)),.036,'hall_boss',.045,n=6)
    turn(g,(x,y-.033,z),(0,-1,0),[(0,.067),(.023,.075),(.04,.062),(.076,.03),
         (.080,.01)],16,['iron_cast','hall_brass','hall_boss','iron_band'])


def steam_foundry(g):
    x,y=-.54,.04
    paving(g,0,0,2.80,2.58,10,8)
    z0, cap=.07,1.94
    # Ground the heavy masonry across the slight height changes between setts.
    clipped(g,x,y,.025,1.606,1.506,.068,'iron_ash',.013)
    def width(z): return 1.60-.61*((z-z0)/(cap-z0))
    def depth(z): return 1.50-.55*((z-z0)/(cap-z0))
    def at(side,u,z,lip=0):
        a,b=width(z)/2,depth(z)/2
        return ((x+u*a,y-b-lip,z),(x+a+lip,y+u*b,z),(x-u*a,y+b+lip,z),(x-a-lip,y-u*b,z))[side]
    bounds=[[(x+sx*width(z)/2,y+sy*depth(z)/2,z) for sx,sy in
             ((-1,-1),(1,-1),(1,1),(-1,1))] for z in (z0,cap)]
    g.rings(bounds,'iron_clinker')
    normals=((0,-1,.16),(1,0,.16),(0,1,.16),(-1,0,.16))
    # Bonded tapering masonry continues around all four faces below the iron cage.
    for side,n in enumerate(normals):
        for row in range(20):
            lo=z0+row*(cap-z0)/20+.002
            hi=lo+(cap-z0)/20-.004
            count=9 if row<11 else 8
            cuts=[-1]+[-1+(k+.5*(row%2))*2/count for k in range(count) if k or row%2]+[1]
            for j,(a,b) in enumerate(zip(cuts,cuts[1:])):
                mid=(a+b)/2
                if side==0 and abs(mid)<.35 and lo < .28+.33*(1-(mid/.41)**2)**.5: continue
                l,r=a+.004,b-.004
                points=[at(side,l+.012,lo),at(side,r-.013,lo),at(side,r,lo+.009),
                        at(side,r,hi-.004),at(side,r-.009,hi),at(side,l,hi)]
                if row<2:
                    mat=('ashlar','iron_ash','stone')[(row+j+side)%3]
                else:
                    mat=('iron_brick','iron_firebrick','iron_brick','iron_clinker')[(row*7+j*3+side)%4]
                dressed(g,points,n,.012+.004*cos(j*2+row),mat,.068)
        for level in (.30,.91,1.53,1.905):
            g.solid([at(side,u,z,lip) for lip in (.018,.055) for z in (level,level+.06)
                     for u in (-1.025,1.025)],[(0,4,5,1),(2,3,7,6),(4,6,7,5),
                     (0,2,6,4),(1,5,7,3)],'iron_band')
            for t in (-.93,-.50,0,.50,.93):
                bolt(g,at(side,t,level+.03,.055),n)
        for u in (-.912,.912):
            g.stick(at(side,u,.16,.04),at(side,u,1.98,.04),.059,'iron_cast',.053)
    # Recessed arched front throat, ashlar keys, incandescent back wall and iron tapping lip.
    face_y=-.789
    for i in range(15):
        a=(i+.035)*pi/15; b=(i+.965)*pi/15
        pts=[(x+r*cos(t),.338+r*sin(t)) for r,t in
             ((.235,a),(.235,b),(.351,b),(.351,a))]
        g.front(pts,face_y,.138,'ashlar' if i%4 else 'iron_ash')
    for side in (-1,1):
        for j in range(3):
            clipped(g,x+side*.294,face_y+.064,.068+j*.09,.122,.15,.09,'ashlar',.012)
    arch=[(x-.233,.071),(x+.233,.071)]+[(x+.233*cos(i*pi/16),.338+.233*sin(i*pi/16)) for i in range(17)]
    g.front(arch,face_y+.006,.031,'iron_coal')
    inner=[(x-.169,.083),(x+.169,.083)]+[(x+.170*cos(i*pi/14),.232+.169*sin(i*pi/14)) for i in range(15)]
    g.front(inner,face_y+.002,.015,'iron_brick')
    for j in range(21):
        px=x+(j%7-3)*.040
        zz=.089+(j//7)*.043
        h=.020+.043*(1+sin(j*5.06))*(1-abs(px-x)/.20)
        g.front([(px-.021,zz),(px+.016,zz),(px+.023,zz+h*.47),(px+.011,zz+h),
                 (px-.012,zz+h*.73)],face_y-.006-j%3*.006,.018,'iron_ember' if j%4 else 'iron_clinker')
    for side in (-1,1):
        g.stick((x+side*.063,face_y,.181),(x+side*.10,-1.115,.112),.037,'iron_cast')
    g.box(x,-.967,.088,.13,.31,.019,'iron_brick')
    banner(g,x,face_y+.138,1.50,.26,.44)
    # A vented rain hood exposes the central valve and its screw from every side.
    for k in range(8):
        a=(k+.5)*tau/8
        xx,yy=x+.535*cos(a),y+.535*sin(a)
        g.stick((xx,yy,1.963),(xx,yy,2.26),.055,'iron_cast')
    turn(g,(x,y,0),(0,0,1),[(1.944,.541),(1.985,.574),(2.007,.566),
         (2.009,.469)],16,['iron_cast','iron_band','iron_lip'])
    turn(g,(x,y,0),(0,0,1),[(1.99,.19),(2.04,.19),(2.045,.07),(2.17,.07),
         (2.17,.16),(2.19,.16),(2.2,.02)],20,'iron_cast')
    turn(g,(x,y,0),(0,0,1),[(2.240,.59),(2.271,.59),(2.284,.558),(2.344,.423),
         (2.431,.232),(2.485,.10),(2.502,.068),(2.545,.055),(2.586,.012)],
         32,['iron_cast','iron_lip','iron_copper','iron_copper','iron_copper','iron_lip','hall_boss','iron_lip'])
    for i in range(12):
        a=i*tau/12
        pts=[(x+r*cos(a),y+r*sin(a),h) for r,h in ((.567,2.282),(.424,2.351),(.231,2.437),(.10,2.488))]
        tube(g,pts,.009,'iron_lip',6)
    # The flue is distinct from the furnace hood: a tall taper, ringed throat and open black bore.
    fx,fy=.88,.78
    def radius(z): return .235-.06*(z-.1)/2.4
    turn(g,(fx,fy,0),(0,0,1),[(.029,.274),(.23,.271),(.28,.235),(2.53,radius(2.53))],
         16,['ashlar','iron_cast','iron_clinker'])
    for row in range(20):
        lo=.28+row*.109
        hi=lo+.105
        for j in range(12):
            a,b=(j+.5*(row%2)+.016)*tau/12,(j+.5*(row%2)+.983)*tau/12
            def pp(t,h): return (fx+radius(h)*cos(t),fy+radius(h)*sin(t),h)
            dressed(g,[pp(a,lo),pp(b,lo),pp(b,hi),pp(a,hi)],(cos((a+b)/2),sin((a+b)/2),.02),
                    .010,('iron_brick','iron_clinker','iron_firebrick')[(j+3*row+row//3)%3])
    for z in (.34,1.17,1.91,2.48):
        r=radius(z)+.023
        turn(g,(fx,fy,0),(0,0,1),[(z,r-.014),(z+.008,r),(z+.061,r),(z+.073,r-.013)],16,'iron_band')
        for j in range(8):
            a=j*tau/8
            bolt(g,(fx+r*cos(a),fy+r*sin(a),z+.038),(cos(a),sin(a),0),.012)
    turn(g,(fx,fy,0),(0,0,1),[(2.46,.183),(2.54,.205),(2.62,.246),(2.66,.25),
         (2.67,.197),(2.731,.197),(2.748,.221),(2.77,.22),(2.77,.15),(2.62,.15)],
         16,['iron_cast','iron_band','iron_cast','iron_lip','iron_cast','iron_band','iron_cast','iron_bolt','iron_coal'])
    # Boiler shell made of shallow elliptical pressed caps, complete with rivet bands and feet.
    bx,by,bz=.83,-.32,.462
    for yy in (-.51,.56):
        clipped(g,bx,yy-.20,.029,.57,.165,.302,'iron_cast',.043)
    section=[(-.63,.012),(-.623,.17),(-.58,.282),(-.515,.334),(-.43,.351),
             (.39,.351),(.49,.335),(.55,.286),(.589,.171),(.598,.015)]
    turn(g,(bx,by,bz),(0,1,0),section,40,'iron_copper')
    for yy in (-.47,-.15,.18,.43):
        turn(g,(bx,by+yy,bz),(0,1,0),[(-.021,.347),(-.016,.361),(.016,.361),(.021,.347)],
             36,['iron_lip','iron_copper','iron_lip'])
        for j in range(18):
            a=(j+.5)*tau/18
            bolt(g,(bx+.361*cos(a),by+yy,bz+.361*sin(a)),(cos(a),0,sin(a)),.011)
    gear(g,bx,by-.63,bz,.228)
    # Steam trunk with quarter-round elbows, bolt flanges and connecting riser.
    def pipe(pts,r):
        tube(g,pts,r,'iron_copper',16)
        for k in (0,len(pts)-2):
            a,b=pts[k],pts[k+1]
            direction=tuple(q-p for p,q in zip(a,b))
            turn(g,a,direction,[(-.023,r*1.15),(-.015,r*1.35),(.017,r*1.35),(.027,r*1.10)],
                 16,'iron_band')
    tube_x=.463
    arc=[(.32+.14*sin(i*pi/12),.11,1.78-.14*(1-cos(i*pi/12))) for i in range(7)]
    elbow=[(tube_x+.118*(1-cos(i*pi/12)),.11,1.056-.118*sin(i*pi/12)) for i in range(7)]
    pipe([(.008,.11,1.78)]+arc+[(tube_x,.11,1.09)]+elbow+[(.67,.11,.938),
        (.76,.11,.91),(.815,.11,.854),(.828,.11,.798)],.068)
    pipe([(.12,-.31,.969),(.36,-.31,.969),(.42,-.31,.953),(.46,-.31,.919),
          (.48,-.31,.864),(.48,-.31,.625),(.5,-.31,.586),(.566,-.31,.551)],.049)
    # L-shaped inspection deck with open rail, toe boards and iron brackets.
    for k in range(13):
        g.bevel_box(.766,-.43+k*.101,1.11,.83,.097,.037,'iron_ash',.006)
    for xx in (.38,1.15):
        for yy in (-.41,.03,.43,.754):
            if xx<.5 and yy>.4: continue
            g.stick((xx,yy,1.135),(xx,yy,1.405),.019,'iron_band',n=8)
        for zz in (1.255,1.396):
            g.stick((xx,-.43,zz),(xx,.763,zz),.017,'hall_boss',n=8)
        for yy in (-.29,.61):
            g.stick((xx-.21,yy,.856),(xx,yy,1.103),.046,'iron_cast')
    for zz in (1.255,1.396):
        g.stick((.38,.765,zz),(1.15,.765,zz),.017,'hall_boss',n=8)
    for xx in (.484,.676):
        g.stick((xx,-.67,.068),(xx,-.475,1.402),.025,'iron_lip',n=8)
    for k in range(11):
        yy=-.658+.017*k
        g.stick((.483,yy,.158+.113*k),(.677,yy,.158+.113*k),.021,'iron_band',n=8)
    side=Joinery()
    banner(side,0,0,0,.18,.28)
    place(g,side,1.17,.53,1.40,pi/2)
