"""A battered octagonal sea fort, striped arched galleries and corner watch lantern."""
from math import cos, pi, sin, sqrt, tan, tau

from building_craft import Joinery, pennant
from royal_masonry import clipped, place, spun
from m18_w2_frontier_wildlife_harbor_craft import STONES, dressed_front, iron_eye


def ring(g, x, y, profile, shades):
    """Distances are measured to the flats of the octagon, which face the waterfront."""
    spun(g,x,y,[(z,r/cos(pi/8)) for z,r in profile],8,shades,pi/8)


def at_face(g, part, face, apothem, z=0):
    angle=face*pi/4
    place(g,part,apothem*sin(angle),-apothem*cos(angle),z,angle)


def revetment(g):
    levels=[(0,.900),(.052,.902),(.116,.886),(.178,.868),(.243,.846),
            (.308,.828),(.338,.829),(.354,.854),(.371,.854),(.379,.829)]
    ring(g,0,0,levels,['wetsill','tide','tide','seaash','tide','sandblock','hammered','marl','marl'])
    for face in range(8):
        for j,((z,r0),(z1,r1)) in enumerate(zip(levels[:5],levels[1:6])):
            f=Joinery()
            half=r0*tan(pi/8)
            cuts=[-half]+[(-1+2*(i+.5*(j%2))/6)*half for i in range(6) if 0<i+.5*(j%2)<6]+[half]
            for k,(a,b) in enumerate(zip(cuts,cuts[1:])):
                ink=(('wrack','wetsill','saltrock') if j<2 else ('saltrock','seaash','salt','tide'))
                dressed_front(f,(a+b)/2,-.008,z+.002,b-a-.0035,z1-z-.004,
                              max(r0-r1+.021,.023),ink[(k*3+face+j)%len(ink)])
            # Tilt each stone's profile to follow the continuous seawall batter.
            for v in f.verts:
                v.y+=(r0-r1)*(v.z-z)/(z1-z)
            at_face(g,f,face,r0)
    ring(g,0,0,[(.373,.820),(.426,.820),(.455,.840),(.475,.840),(.484,.817)],
         ['sandblock','marl','chalkstone','ocher'])
    for face in range(8):
        f=Joinery()
        for j in range(7):
            dressed_front(f,(j-3)*.096,-.006,.379,.092,.061,.017,STONES[(j+face)%5],.007)
        at_face(g,f,face,.820)


def arch(g, x, y, z, r, rise, jamb, band, count, colors, depth):
    for j in range(count):
        a,b=pi*(j+.012)/count,pi*(j+.988)/count
        def pts(t,radius,height):
            return x+radius*cos(t), z+jamb+height*sin(t)
        outline=[pts(a,r,rise),pts(b,r,rise),pts(b,r+band,rise+band),pts(a,r+band,rise+band)]
        g.solid([(px,yy,pz) for yy in (y,y+depth) for px,pz in outline],
                [(0,1,2,3),(0,4,5,1),(1,5,6,2),(3,7,4,0)],colors[j%len(colors)])


def doorway(g):
    f=Joinery()
    for side in (-1,1):
        for row in range(3):
            dressed_front(f,side*.139,-.024,row*.063,.064,.061,.061,STONES[(row*2)%5])
        for z,w,h in ((.002,.100,.034),(.167,.091,.024),(.189,.096,.021)):
            f.bevel_box(side*.142,-.008,z,w,.086,h,'marl',.005)
    r=.110
    for i in range(8):
        x=(i-3.5)*.026
        h=.183+.105*sqrt(max(0,1-(x/r)**2))
        f.box(x,-.005,0,.025,.035,h,'wood' if i%3 else 'fir')
    arch(f,0,-.040,0,.105,.106,.178,.041,13,('marl','sandblock','chalkstone'),.069)
    for x in (-.039,.039):
        iron_eye(f,x,-.028,.100,.012,.0028,'hammered',True,12)
    for j in range(2):
        rr=.178-j*.012
        f.front([(-rr,.327+j*.009),(rr,.327+j*.009),(0,.393+j*.006)],-.053+j*.009,.056,'marl' if not j else 'sandblock')
    # Stone steps return around the jambs, leaving a clear threshold.
    for i in range(5):
        reach=.208-i*.035
        f.bevel_box(0,-reach*.5-.025,-.096+.019*i,.304,reach,.022,'marl',.004)
    for s in (-1,1):
        f.bevel_box(s*.164,-.101,-.096,.035,.199,.056,'sandblock',.005)
        spun(f,s*.162,-.189,[(-.096,.023),(-.015,.021),(.001,.030),(.024,.016)],8,
             ['sandblock','chalkstone','hammered'])
    place(g,f,0,-.879,.101)


def gallery(g,face):
    f=Joinery()
    # The back and soffit are separated so light reaches the inside of each arcade.
    f.box(0,.165,0,.656,.031,.309,'dusk')
    for idx,x in enumerate((-.169,.169)):
        arch(f,x,-.001,0,.122,.135,.136,.040,11,('brick','chalkstone'),.129)
        arch(f,x,-.009,0,.162,.175,.136,.010,13,('marl','salt'),.021)
        for i in range(7):
            a,b=i*pi/7,(i+1)*pi/7
            ax,bx=x+.173*cos(a),x+.173*cos(b)
            za,zb=.136+.186*sin(a),.136+.186*sin(b)
            f.front([(ax,za),(bx,zb),(bx,.338),(ax,.338)],.003,.095,'sandblock')
        # A dark socket and cast-bronze mouldings read at the elevated game camera.
        for y0,y1,d0,d1,ink in ((.093,.055,.069,.065,'hammered'),(.055,-.023,.065,.052,'copper'),
                                 (-.023,-.035,.058,.061,'hammered'),(-.035,-.044,.061,.056,'copper')):
            f.stick((x,y0,.065),(x,y1,.065),d0,ink,d1,n=16)
        f.stick((x,-.0431,.065),(x,-.0443,.065),.041,'sootmetal',n=16)
        f.box(x,.066,.007,.082,.106,.030,'wetbeam')
    for x in (-.333,0,.333):
        for z,w,d,h in ((.001,.109,.142,.023),(.024,.080,.097,.092),(.116,.091,.112,.021),(.136,.106,.128,.019)):
            clipped(f,x,.035,z,w,d,h,'chalkstone' if z!=.024 else 'sandblock',.005)
        dressed_front(f,x,-.019,.039,.056,.058,.019,'marl',.005)
    at_face(g,f,face,.809,.475)


def cornice(g):
    ring(g,0,0,[(.800,.790),(.810,.822),(.831,.833),(.837,.841),
                (.859,.839),(.869,.828),(.905,.852),(.920,.876),(.945,.875),(.959,.861)],
         ['marl','hammered','copper','hammered','copper','sandblock','chalkstone','marl','chalkstone'])
    for face in range(8):
        f=Joinery()
        for k in range(9):
            x=(k-4)*.074
            # Paired cut corbels and bosses, with a continuous gilded salt-worn frieze above.
            f.rings([[(x+s*w,dy,z) for s,dy in ((-1,-d),(1,-d),(1,.024),(-1,.024))]
                      for z,w,d in ((.850,.012,.002),(.866,.018,.010),(.903,.022,.033),(.916,.026,.041))],'sandblock')
            if k%2==0:
                f.stick((x,-.013,.826),(x,-.025,.826),.021,'hammered',n=8)
        at_face(g,f,face,.832)


def parapet(g):
    for face in range(8):
        p=Joinery()
        p.box(0,0,.943,.695,.061,.077,'sandblock')
        for k in range(6):
            x=(k-2.5)*.114
            dressed_front(p,x,-.039,.952,.111,.061,.023,STONES[(k+face)%5],.005)
        for k in (-1,0,1):
            x=k*.257
            clipped(p,x,0,1.016,.127,.077,.068,'marl',.007)
            clipped(p,x,-.002,1.082,.139,.090,.020,'chalkstone',.005)
            p.box(x,0,1.101,.119,.079,.013,'sandblock')
        at_face(g,p,face,.832)
        # Middle of each corner merlon is carried outside the gallery by a corbelled bracket.
        yaw=(face+.5)*pi/4
        q=Joinery()
        for z,w,d,h,ink in ((.885,.099,.089,.031,'sandblock'),(.915,.131,.115,.030,'marl'),
                              (.943,.143,.133,.072,'salt'),(1.014,.145,.134,.070,'marl'),
                              (1.082,.160,.149,.027,'chalkstone')):
            clipped(q,0,0,z,w,d,h,ink,.007)
        place(g,q,.892*sin(yaw),-.892*cos(yaw),0,yaw)


def pavement(g):
    g.pillar(0,0,.914,.848,.848,.036,'seaash',8,pi/8)
    for face in range(8):
        # Concentric fans of paving blocks meet a straight octagonal kerb.
        ang=(face+.5)*pi/4
        v0=(cos(ang),sin(ang))
        v1=(cos(ang+pi/4),sin(ang+pi/4))
        for row in range(5):
            r0,r1=.115+.152*row,.114+.152*(row+1)
            count=2+row
            for i in range(count):
                def pt(r,t):
                    return (r*((1-t)*v0[0]+t*v1[0]),r*((1-t)*v0[1]+t*v1[1]))
                a,b=(i+.008)/count,(i+.992)/count
                q=[pt(r0,a),pt(r0,b),pt(r1,b),pt(r1,a)]
                g.horizontal(q,.960,.012,STONES[(i+row*3+face)%5])


def glazed_cap(g,x,y,z,r,h):
    profile=[(z,r*.93),(z+.015,r*1.04),(z+.047*h,r*1.03),
             (z+.30*h,r*.72),(z+.73*h,r*.31),(z+h,r*.075)]
    spun(g,x,y,profile,8,['hammered','hammered','patina','oldcopper','patina'],pi/8)
    for i in range(8):
        a=pi/8+i*pi/4
        for (za,ra),(zb,rb) in zip(profile[2:],profile[3:]):
            g.stick((x+ra*cos(a),y+ra*sin(a),za),(x+rb*cos(a),y+rb*sin(a),zb),.009,'hammered',n=5)
    for frac,rad in ((.30,.72),(.73,.31)):
        spun(g,x,y,[(z+h*frac-.004,r*rad+.005),(z+h*frac+.004,r*rad+.005)],8,['hammered'],pi/8)


def watch_turret(g):
    x,y=.46,.335
    ring(g,x,y,[(.952,.177),(.978,.183),(1.008,.164),(1.236,.155),(1.243,.172),
                (1.267,.177),(1.285,.163),(1.502,.155),(1.514,.180)],['marl','salt',
                'sandblock','chalkstone','sandblock','marl','salt','hammered'])
    for j in range(8):
        f=Joinery()
        for i in range(3):
            for k in range(2):
                dressed_front(f,(k-.5)*.064,-.004,1.025+i*.064,.062,.061,.016,STONES[(j+k+i)%5],.003)
        f.front([(-.033,0),(.033,0),(.033,.112),(0,.134),(-.033,.112)],-.011,.018,'dusk')
        for s in (-1,1):
            f.box(s*.039,-.008,.002,.012,.030,.105,'marl')
        arch(f,0,-.018,0,.031,.031,.106,.012,7,('marl','chalkstone'),.029)
        f.bevel_box(0,-.012,-.008,.096,.046,.018,'hammered',.004)
        # The arcades sit on the upper lookout storey.
        for v in f.verts:
            if v.z < .17: v.z+=1.308
        ang=j*pi/4
        place(g,f,x+.158*sin(ang),y-.158*cos(ang),0,ang)
    glazed_cap(g,x,y,1.508,.209,.245)
    spun(g,x,y,[(1.743,.022),(1.760,.031),(1.785,.011)],10,['hammered','hammered'])
    pennant(g,x,y,1.768,.164,.228)


def harbor_fort(g):
    revetment(g)
    doorway(g)
    ring(g,0,0,[(.470,.817),(.483,.822),(.492,.817)],['chalkstone','marl'])
    for j in range(8):
        gallery(g,j)
    cornice(g)
    pavement(g)
    parapet(g)
    watch_turret(g)
    # The center hatch ventilates the terraces below; the lookout remains the high point.
    ring(g,-.090,-.055,[(.950,.151),(.967,.157),(.980,.144),(1.058,.143),(1.074,.161)],
         ['marl','chalkstone','sandblock','hammered'])
    for i in range(8):
        f=Joinery()
        f.box(0,0,.986,.061,.013,.052,'dusk')
        f.box(0,-.007,1.033,.073,.025,.009,'marl')
        a=tau*i/8
        place(g,f,-.090+.143*sin(a),-.055-.143*cos(a),0,a)
    glazed_cap(g,-.090,-.055,1.071,.178,.098)
