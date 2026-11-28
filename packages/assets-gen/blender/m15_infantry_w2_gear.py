"""Weapon, shield, and ceremonial gear builders for the seven M15 W2 infantry."""
from math import cos, pi, sin, tau
from mathutils import Vector
from hero_figures import OPEN
from m15_humanoid_craft import bead, piping


def shield_board(b, origin, back):
    # A convex stave-built board, used flat across the back or turned out at the wrist.
    side = Vector((1,0,0)) if back else Vector((.78,.625,0))
    face = Vector((0,1,0)) if back else Vector((.625,-.78,0))
    up = Vector((0,0,1))
    profile = ((-.265,.095),(-.25,.128),(.204,.144),(.242,.140),(.265,.104),(.278,.060)) if back else (
        (-.285,.002),(-.253,.022),(-.145,.073),(.056,.104),(.194,.105),(.216,.086),(.245,.046),(.256,.012))
    width = max(w for _,w in profile)
    def at(x,z,d=0):
        return origin+side*x+up*z+face*(d+.024*(1-(x/width)**2))
    for (z0,w0),(z1,w1) in zip(profile,profile[1:]):
        for j in range(8):
            a,c = (j-4)/4,(j-3)/4
            points = [at(w0*a,z0),at(w0*c,z0),at(w1*c,z1),at(w1*a,z1)]
            b.plate(points,.009*face,'ochre' if back else 'team')
    edge = [at(-w,z,.004) for z,w in profile]+[at(w,z,.004) for z,w in reversed(profile)]
    piping(b,edge+[edge[0]],.0055,'darkleather' if back else 'brass',8)
    for s in (-1,1):
        for j,(z,w) in enumerate(profile[1:-1]):
            bead(b,at(s*(w-.008),z,.007),(.0028,.0028,.0028),'iron' if back else 'gold',6)
    if back:
        # Vermilion chevrons meet beneath a blackened central spine.
        for s in (-1,1):
            rows = []
            for stave in range(9):
                t = stave/8
                rows.append([at(s*.136*t,z-.087*t,.009) for z in (.186,.132)])
            for left,right in zip(rows,rows[1:]):
                b.plate([left[0],right[0],right[1],left[1]],.0018*face,'team')
        b.plate([at(x,z,.009) for x,z in [(-.016,-.258),(.016,-.258),(.016,.272),(-.016,.272)]],.005*face,'iron')
        for z in (-.235,.012,.251):
            bead(b,at(0,z,.014),(.003,.003,.003),'brass',8)
    else:
        # The field is player-coloured; the rising sun and wavering rays are inlaid ivory.
        horizon=.019
        arc=[at(.034*cos(i*pi/18),horizon+.034*sin(i*pi/18),.007) for i in range(19)]
        b.plate(arc,.0018*face,'linen')
        for j in range(9):
            a=(j+.32)*pi/8.64
            direction=Vector((cos(a),sin(a)))
            normal=Vector((-direction.y,direction.x))
            length=.057 if j%2 else .084
            samples=[]
            for t in (0,.22,.48,.73,1):
                mid=direction*(.037+length*t)+normal*(.004*sin(2*pi*t))
                half=.006*(1-t)+.00035
                samples.append([at(v.x,horizon+v.y,.007) for v in (mid-normal*half,mid+normal*half)])
            for a,c in zip(samples,samples[1:]):
                b.plate(a+c[::-1],.0014*face,'linen')


def field_blade(b, origin, axis, flats, lengths, tag='steel'):
    # A ridged, light-catching blade section in the artist's chosen plane.
    forward=Vector(axis).normalized()
    transverse=Vector(flats)
    transverse=(transverse-forward*transverse.dot(forward)).normalized()
    relief=forward.cross(transverse)
    rows=[[origin+forward*t+transverse*x+relief*y for x,y in ((-w,0),(0,d),(w,0),(0,-d))]
          for t,w,d in lengths]
    b.sections(rows,tag)


def field_halberd(b,h):
    axis=Vector((-.034,.016,1)).normalized()
    x=Vector((1,0,.034)).normalized()
    depth=axis.cross(x)
    p=lambda s,t,d=0:h+s*x+t*axis+d*depth
    b.rod(p(0,-.679),p(0,.340),.008,.007,'wood',16)
    for z in (-.668,-.465,-.094,.089,.235,.270,.313):
        b.rod(p(0,z-.006),p(0,z+.006),.010,.010,'brass',14)
    field_blade(b,p(0,.314),axis,x,[(0,.009,.006),(.054,.009,.004),(.171,.0006,.0005)])
    # The scalloped gilt cheek and silver cutting lip share an asymmetric moon profile.
    outer=[(-.033,.169),(-.076,.198),(-.098,.250),(-.101,.291),(-.089,.337),(-.056,.386)]
    inner=[(-.020,.198),(-.034,.220),(-.053,.253),(-.059,.291),(-.055,.324),(-.056,.386)]
    for i in range(len(outer)-1):
        a,c=outer[i:i+2]; d,e=inner[i:i+2]
        mid=lambda v,w:tuple(v[n]*.69+w[n]*.31 for n in (0,1))
        b.plate([p(*v) for v in (a,c,mid(c,e),mid(a,d))],depth*.003,'silver')
        b.plate([p(*v) for v in (mid(a,d),mid(c,e),e,d)],depth*.007,'brass')
    for s,t,rx in ((-.022,.256,.03),(-.047,.270,.018)):
        b.plate([p(s-rx,t-.009),p(s+rx,t-.012),p(s+rx,t+.011),p(s-rx,t+.013)],depth*.008,'brass')
    b.plate([p(.004,.278),p(.032,.268),p(.063,.239),p(.045,.246),p(.027,.253),p(.004,.248)],depth*.008,'steel')
    for i in range(4):
        bead(b,p(-.061-.009*sin(i),.234+i*.023,-.005),(.003,.002,.003),'gold',7)
    for z in (-.665,-.462,.233):
        for j in range(6):
            a=2*pi*j/6
            bead(b,p(.010*cos(a),z,.010*sin(a)),(.0018,.0018,.0023),'gold',5)
    for sign in (-1,1):
        piping(b,[p(s+.002,t,.006*sign) for s,t in inner[1:-1]],.0017,'gold',6)


def field_javelin(b,grip,axis,bottom,top):
    axis=Vector(axis).normalized()
    b.rod(grip+bottom*axis,grip+top*axis,.0038,.0033,'wood',10)
    b.rod(grip+(top-.018)*axis,grip+(top+.008)*axis,.005,.0052,'iron',10)
    field_blade(b,grip+top*axis,axis,(1,0,0),[(0,.0038,.002),(.024,.009,.0027),(.084,.0003,.00035)])
    for t in (-.010,.010) if bottom < 0 else ():
        b.rod(grip+(t-.002)*axis,grip+(t+.002)*axis,.0047,.0047,'darkleather',8)


def wicker_roundel(b,h):
    side=Vector((.72,.694,0))
    face=Vector((.694,-.72,0))
    c=h+face*.024+Vector((0,0,.020))
    def at(r,a,d=0):
        return c+side*(r*cos(a))+Vector((0,0,r*sin(a)))+face*(.020*(1-(r/.131)**2)+d)
    angles=[2*pi*i/24 for i in range(24)]
    b.sections([[at(r,a) for a in angles] for r in (.007,.050,.094,.131)],'wicker')
    for r in (.040,.057,.074,.090,.107,.123):
        piping(b,[at(r,a,.0018+(.0008 if i%2 else 0)) for i,a in enumerate(angles+[angles[0]])],.00165,'wicker',4)
    for j in range(24):
        a=2*pi*j/24
        b.rod(at(.021,a,.0015),at(.123,a,.0015),.0018,.0012,'wood',5)
    piping(b,[at(.131,a,.002) for a in angles+[angles[0]]],.007,'team',8)
    for j in range(16):
        a=2*pi*j/16
        b.rod(at(.124,a-.010,.004),at(.134,a+.013,.004),.0014,.0014,'brass',5)
    b.sections([[at(r,a,d) for a in angles] for r,d in ((.026,.003),(.023,.010),(.014,.018),(.003,.024))],'iron')


def windlass_model(b,h,l):
    along=(l-h).normalized()
    across=along.cross(Vector((0,0,1))).normalized()
    up=across.cross(along).normalized()
    p=lambda t,s,z:h+t*along+s*across+z*up
    stock=[(-.080,.022,.024),(-.056,.020,.025),(.044,.012,.014),(.199,.016,.017),(.291,.015,.013),(.309,.010,.009)]
    b.sections([[p(t,w*a,.011+hh*c) for a,c in ((-.82,-1),(.82,-1),(1,-.6),(1,.66),(.72,1),(-.72,1),(-1,.66),(-1,-.6))]
                for t,w,hh in stock],'wood')
    for t in (-.053,.085,.270):
        b.rod(p(t,0,.009),p(t+.007,0,.009),.023 if t<0 else .019,.023 if t<0 else .019,'iron',14)
    for s in (-1,1):
        points=[p(t,s*w,.018+z) for t,w,z in ((.283,0,0),(.281,.048,.003),(.271,.090,.006),(.252,.131,.006),(.223,.169,.001),(.208,.178,.002))]
        b.sections([[q+along*(x*r)+up*(y*.005) for x,y in ((-1,-.5),(-.72,-1),(.72,-1),(1,-.5),(1,.5),(.72,1),(-.72,1),(-1,.5))]
                    for q,r in zip(points,(.014,.013,.011,.009,.006,.004))],'steel')
        piping(b,[points[-1],p(.074,s*.004,.032)],.0016,'linen',6)
        piping(b,[p(.299,s*.010,.013),p(.332,s*.031,.012),p(.351,s*.029,.016),p(.359,0,.016)],.004,'iron',8)
    b.rod(p(.027,-.025,.034),p(.027,.025,.034),.016,.016,'brass',18)
    for s in (-1,1):
        b.rod(p(.027,s*.020,.034),p(.027,s*.026,.034),.020,.020,'iron',18)
        piping(b,[p(.027,s*.027,.035),p(.043,s*.039,.048),p(.064,s*.039,.048)],.003,'brass',6)


def field_gear(m,k,grips_by_kind):
    grips=grips_by_kind[k]
    h,l=Vector(grips['R']),Vector(grips['L'])
    right,left,chest=(m.brush(n) for n in ('Hand.R','Hand.L','Chest'))
    if k=='shield_swordsman':
        shield_board(left,l+Vector((.006,-.027,-.018)),False)
        axis=Vector((-.085,-.074,-1)).normalized()
        right.rod(h-axis*.045,h+axis*.034,.008,.008,'darkleather',14)
        for t in (-.039,-.028,-.017,-.006,.005,.016,.027):
            right.rod(h+axis*t,h+axis*(t+.002),.0086,.0086,'brass',12)
        bead(right,h-axis*.054,(.012,.009,.014),'brass',12)
        g=h+axis*.040
        piping(right,[g+Vector((i*.048,-.006*abs(i),-.009*i*i)) for i in (-1,-.66,0,.66,1)],.0055,'brass',10)
        field_blade(right,g,axis,(1,0,0),[(0,.016,.005),(.023,.018,.0048),(.266,.012,.003),(.322,.0004,.0005)])
    elif k=='halberdier':
        field_halberd(right,h)
    elif k=='skirmisher':
        wicker_roundel(left,l)
        field_javelin(right,h,(-.025,-.015,1),-.564,.338)
        axis=Vector((-.235,.045,1)).normalized()
        base=Vector((.041,.104,.457))
        chest.rod(base,base+axis*.320,.028,.035,'wicker',18)
        for t in (.013,.055,.213,.293,.319):
            chest.rod(base+axis*(t-.005),base+axis*(t+.005),.030+.018*t,.030+.018*t,'darkleather',18)
        for i in (-1,0,1):
            grip=base+axis*.198+Vector((.013*i,.009*(i%2),0))
            field_javelin(chest,grip,axis+Vector((.045*i,.023*i,0)),.004,.280+.014*i)
    elif k=='heavy_crossbowman':
        shield_board(chest,Vector((0,.107,.568)),True)
        windlass_model(right,h,l)


def gear_turn(b, a, d, rings, tag, sides=12, caps=(True,True)):
    """Turn a decorative fitting about its long axis. The two radii allow flattened forms."""
    a,d = Vector(a),Vector(d).normalized()
    side = d.cross(Vector((0,0,1)))
    if side.length < .05:
        side = d.cross(Vector((0,1,0)))
    side.normalize()
    top = d.cross(side).normalized()
    b.sections([[a+d*t + side*(w*cos(j*tau/sides))+top*(h*sin(j*tau/sides))
                 for j in range(sides)] for t,w,h in rings],tag,caps)


def charge_sash(m):
    b=m.brush('Chest')
    strap=[(-.094,-.049,.555),(-.067,-.081,.598),(-.024,-.100,.662),
          (.021,-.103,.715),(.064,-.085,.754),(.096,-.049,.793),
          (.094,.015,.812),(.068,.057,.779),(.019,.082,.711),(-.051,.078,.619),(-.094,.040,.555)]
    rows=[[(x+s*.012,y+d*.002,z-s*.010) for s,d in ((-1,-1),(1,-1),(1,1),(-1,1))] for x,y,z in strap]
    b.sections(rows,'darkleather')
    for edge in (0,1):
        piping(b,[p[edge] for p in rows],.0011,'ochre',5)
    for i in range(6):
        t=i/5
        x,z=-.075+.152*t,.600+.143*t
        y=-.110+.030*abs(2*t-1)
        d=Vector((.18,-.12,-1)).normalized()
        a=Vector((x,y-.008,z))
        gear_turn(b,a,d,[(0,.006,.006),(.005,.009,.009),(.043,.008,.008),
                        (.048,.006,.006)],'wood',10)
        gear_turn(b,a,d,[(-.002,.007,.007),(0,.010,.010),(.006,.010,.010),
                        (.008,.009,.009)],'brass',10)
        gear_turn(b,a,d,[(.037,.0086,.0086),(.041,.0086,.0086)],'darkleather',10,OPEN)
        piping(b,[a,a+Vector((-.002,.002,.010)),a+Vector((.002,.008,.013))],.0018,'leather',5)


def ceremonial_gun(m,k,grips_by_kind):
    elite=k=='hand_cannoneer_guard'
    b=m.brush('Hand.R')
    r,l=(Vector(grips_by_kind[k][s]) for s in ('R','L'))
    d=(l-r).normalized()
    cross=d.cross(Vector((0,0,1))).normalized()
    up=cross.cross(d).normalized()
    z=.014 if elite else .010
    def gp(t,w=0,h=0):
        return r+d*t+cross*w+up*h
    # Walnut silhouette and contrasting metal reinforce the two horizontal hand contacts.
    stock=[(-.148,.014,.020),(-.135,.016,.025),(-.085,.015,.022),(-.035,.014,.017),
           (.019,.014,.014),(.086,.015,.015),(.169,.015,.016),(.246,.013,.012),(.263,.010,.009)]
    b.sections([[gp(t,w*cos(i*tau/12),h*sin(i*tau/12)-max(0,-t)*.23)
                 for i in range(12)] for t,w,h in stock],'wood')
    rear=gp(-.068,0,z)
    unit=1.26 if elite else .78
    contour=[(0,.018),(.011,.020),(.026,.017),(.067,.017),(.086,.015),(.209,.014),(.293,.012),
             (.338,.011),(.347,.015),(.358,.015)]
    gear_turn(b,rear,d,[(t,rad*unit,rad*unit) for t,rad in contour],'iron',20)
    for t,rad in ((.010,.021),(.061,.018),(.125,.017),(.247,.014),(.343,.016)):
        gear_turn(b,rear,d,[(t-.003,rad*unit,rad*unit),(t,rad*unit+.001,rad*unit+.001),
                            (t+.004,rad*unit,rad*unit)],'brass' if elite else 'steel',20)
    # A dark painted end medallion reads as the muzzle at strategy-camera distance.
    gear_turn(b,rear,d,[(.3584,.010*unit,.010*unit),(.359,.010*unit,.010*unit)],'black',16)
    for side in (-1,1):
        if elite:
            for arc in range(5):
                a=-.077+.052*arc
                piping(b,[gp(a+t*.035,side*(.015+.001*sin(t*pi)),.005+.007*sin(t*tau))
                          for t in (0,.17,.33,.5,.67,.83,1)],.0017,'brass',5)
        trim=[gp(t,side*w,h) for t,w,h in ((-.14,.015,-.041),(-.09,.016,-.032),(-.035,.014,-.019),(.05,.014,-.01))]
        piping(b,trim,.002,'brass' if elite else 'leather',6)
    # External sculpted silhouettes. The fittings, cord and stamp have no internal geometry.
    piping(b,[gp(-.007,.016,.012),gp(-.019,.019,.024),gp(-.014,.020,.036),gp(-.002,.017,.039)],
           .003,'brass',8)
    piping(b,[gp(-.001,.018,.040),gp(.012,.019,.038),gp(.018,.019,.033)],.0018,'linen',6)
    if not elite:
        charge_sash(m)
        return
    # Cast anthemion relief, repeated between the gilded barrel hoops.
    for band in (.033,.092,.17,.262):
        for j in range(8):
            phi=j*tau/8
            def curl(t):
                angle=phi+.24*sin(t*tau)
                radius=unit*(.0175-.013*band)+.0007
                return rear+d*(band+.026*t)+radius*(cross*cos(angle)+up*sin(angle))
            piping(b,[curl(i/7) for i in range(8)],.00135,'brass',5)
    chest=m.brush('Chest')
    # Strapped canvas roll and tall guild pennant mirror the stamped arms on the iron cuirass.
    gear_turn(chest,(-.108,.097,.769),(1,0,0),[(0,.028,.031),(.013,.032,.034),(.199,.032,.034),
               (.218,.027,.030)],'ochre',20)
    for t in (.030,.163):
        gear_turn(chest,(-.108,.097,.769),(1,0,0),[(t,.033,.035),(t+.011,.033,.035)],'darkleather',16,OPEN)
    # The red guild pennant has a load-bearing knapsack beneath its canvas roll.
    chest.loft([(0,.092,.567,.073,.032),(0,.097,.577,.083,.042),
                (0,.099,.703,.086,.044),(0,.098,.747,.078,.039)],'darkleather',14)
    for side in (-1,1):
        x=side*.052
        strap=[(x,.131,.574),(x,.141,.596),(x,.145,.682),(x,.140,.734)]
        chest.sections([[(px+dx,py+dy,pz) for dx,dy in ((-.007,0),(.007,0),(.007,.002),(-.007,.002))]
                        for px,py,pz in strap],'leather')
        for h in (.589,.635,.716):
            bead(chest,(x,.143,h),(.0038,.002,.0038),'brass',8)
        piping(chest,[(x-.009,.144,.689),(x-.009,.144,.705),(x+.009,.144,.705),
                      (x+.009,.144,.689),(x-.009,.144,.689)],.002,'brass',7)
    for j in range(7):
        a=(j-3)*.25
        origin=Vector((0,.145,.623))
        tip=origin+Vector((.042*sin(a),0,.048*cos(a)))
        chest.plate([origin+Vector((-.004,0,0)),tip+Vector((-.003,0,-.011)),tip,
                     tip+Vector((.003,0,-.011)),origin+Vector((.004,0,0))],(0,.001,0),'brass')
    chest.rod((.099,.107,.639),(.099,.107,1.016),.0039,.0031,'wood',12)
    bead(chest,(.099,.107,1.016),(.006,.006,.010),'brass',10)
    def flag(t,v):
        return Vector((.103+.115*t,.105+.011*sin(t*8-.3*v),.992-.018*t-.073*v+.008*t*v))
    rows=12
    for i in range(rows):
        p,q=i/rows,(i+1)/rows
        chest.plate([flag(p,0),flag(q,0),flag(q,1),flag(p,1)],(0,.001,0),'team')
    for v in (.04,.96):
        piping(chest,[flag(i/rows,v) for i in range(rows+1)],.0017,'brass',5)
    for reverse in (-1,1):
        coords=[(.48,.80),(.27,.39),(.39,.38),(.39,.23),(.54,.37),(.62,.17),(.75,.42)]
        chest.plate([flag(t,s)+Vector((0,reverse*.0025,0)) for t,s in coords],(0,.001,0),'gold')
    jar=m.brush('Root')
    a=Vector((.125,-.014,.401))
    gear_turn(jar,a,(.12,.07,1),[(0,.018,.018),(.009,.030,.030),(.032,.036,.036),
              (.054,.033,.033),(.076,.018,.018),(.087,.014,.014)],'brass',18)
    for t,w in ((.009,.031),(.027,.0365),(.049,.035),(.073,.021)):
        gear_turn(jar,a,(.12,.07,1),[(t,w,w),(t+.004,w,w)],'darkleather' if t==.049 else 'gold',18,OPEN)
    piping(jar,[a+Vector((0,0,.082)),(.126,-.018,.507),(.108,-.016,.527)],.005,'leather',8)


def royal_archery(m,k,grips_by_kind):
    l,r=(Vector(grips_by_kind[k][s]) for s in ('L','R'))
    b=m.brush('Hand.L')
    for sign,name in ((1,'UpperString'),(-1,'LowerString')):
        # Bow back is pale sapwood against dark polished heartwood. Tips return towards the draw hand.
        path=[l+Vector((-.083*t**1.7+.012*sin(t*pi*2),.012*t*t,sign*.476*t)) for t in [j/18 for j in range(19)]]
        rings=[]
        for j,p in enumerate(path):
            t=j/18
            w=.0085*(1-.62*t)+.002*sin(t*pi)
            rings.append([p+Vector((w*cos(i*tau/10),w*.70*sin(i*tau/10),0)) for i in range(10)])
        b.sections(rings,'wood')
        piping(b,[p+Vector((.005*(1-.6*j/18),-.002,0)) for j,p in enumerate(path)],
               .0016,'ochre',6)
        b.rod(path[-2],path[-1],.0043,.003,'brass',10)
        tip=path[-1]
        m.bone(name,tip,'Hand.L')
        m.brush(name).rod(tip,r,.00115,.00115,'linen',8)
    for i in range(8):
        b.rod(l+Vector((0,0,-.030+i*.007)),l+Vector((0,0,-.025+i*.007)),.010,.010,'darkleather',10)
    # Diagonal embroidered hip quiver, thick raised flower stamps, seven ivory fletchings.
    q=m.brush('Root')
    a=Vector((-.131,.014,.296)); d=Vector((.021,.018,.214)).normalized()
    shell=[(0,.012,.012),(.009,.018,.018),(.033,.021,.021),(.161,.032,.030),(.201,.035,.032),(.209,.035,.032)]
    gear_turn(q,a,d,shell,'darkleather',22)
    for t,rad in ((.010,.019),(.037,.023),(.157,.033),(.193,.036),(.206,.036)):
        gear_turn(q,a,d,[(t,rad,rad*.93),(t+.004,rad,rad*.93)],'brass',22,OPEN)
    for i in range(7):
        phi=i*tau/7
        rim=a+d*.209+Vector((.018*cos(phi),.013*sin(phi),0))
        top=rim+d*(.085+.002*i)+Vector((.009*cos(phi),.010*sin(phi),0))
        q.rod(rim,top,.0018,.00155,'wood',8)
        for j in range(3):
            side=Vector((cos(phi+j*tau/3),sin(phi+j*tau/3),0))
            q.plate([top-d*.051,top-d*.040+side*.004,top-d*.014+side*.006,top-d*.006],side.cross(d)*.0008,'linen')
    for h,w in ((.126,.030),(.046,.023)):
        base=a+h*d
        for shift in (0,.006):
            path=[base+Vector((w*cos(j*tau/35),w*sin(j*tau/35),shift+.002*sin(j*tau/7))) for j in range(36)]
            piping(q,path,.0016,'brass',6)
    for i in range(5):
        for j in range(7):
            theta=tau*j/7
            t=.046+.021*i
            c=a+t*d
            w=.023+.009*i/4
            po=lambda ang,h:c+Vector((w*cos(ang),w*sin(ang),h))
            piping(q,[po(theta-.19,0),po(theta,.008),po(theta+.19,0)],.0014,'ochre',5)
    # Split-leaf tooling wraps the leather case between the two broad gilt bands.
    for j in range(10):
        theta=tau*j/10
        for side in (-1,1):
            def leaf(t):
                h=.054+.096*t
                angle=theta+side*.24*sin(t*pi)
                w=.023+.009*t
                return a+h*d+Vector((w*cos(angle),w*sin(angle),0))
            piping(q,[leaf(i/9) for i in range(10)],.0015,'brass',6)
    fore=m.brush('Fore.L')
    e=m.bones['Fore.L'][0];axis=(l-e).normalized()
    a=e.lerp(l,.29)
    length=(l-e).length*.51
    gear_turn(fore,a,axis,[(0,.027,.029),(.013,.030,.031),(length*.7,.023,.024),
                          (length,.022,.022)],'leather',16)
    for t,w in ((.008,.030),(length*.57,.026),(length*.95,.023)):
        gear_turn(fore,a,axis,[(t,w,w*1.04),(t+.004,w+.001,w*1.04)],'brass',16,OPEN)
    # Stylised gilded ears of grain picked into the riding bracer, radial to its axis.
    u=axis.cross(Vector((0,0,1))).normalized()
    v=axis.cross(u).normalized()
    for j in range(8):
        def embroidery(t,ang):
            angle=j*tau/8+ang
            return a+axis*(length*t)+(.0305-.008*t)*(u*cos(angle)+v*sin(angle))
        piping(fore,[embroidery(t,.10*sin(t*pi)) for t in (.18,.32,.48,.65,.8)],.0013,'brass',5)
        for t in (.35,.53):
            for side in (-1,1):
                piping(fore,[embroidery(t,0),embroidery(t+.08,.12*side),embroidery(t+.15,.22*side)],.001,'brass',5)


def royal_gear(m,k,grips_by_kind):
    if k=='royal_longbowman':
        royal_archery(m,k,grips_by_kind)
    else:
        ceremonial_gun(m,k,grips_by_kind)
