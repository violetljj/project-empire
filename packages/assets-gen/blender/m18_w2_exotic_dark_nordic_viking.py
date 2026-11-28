"""Fjord assembly hall and a coastal croft, both seen from the south gable."""
from math import cos, pi, sin, tau

from building_craft import Joinery
from civ6_details import face
from common_utils import add_socket
from gen_courts import tube
from royal_masonry import place


PAINT = {
    'pinewood': ('835f43','wood'), 'oak': ('af855b','wood'), 'carving': ('ca9c68','wood'),
    'tar': ('51473f','wood'), 'boards': ('977656','wood'), 'end': ('c09365','endgrain'),
    'withe': ('a98a61','wood'), 'reed': ('967758','wood'), 'daub': ('c5ad87','plaster'),
    'shale': ('5a5a53','shingle'), 'shake': ('6a665e','shingle'),
    'weathered': ('787369','shingle'), 'mortar': ('6a6358','masonry'),
    'boulder': ('9c9480','granite'), 'gneiss': ('aea38c','granite'),
    'rift': ('847c6e','stone'), 'dirt': ('8c795b','earth'), 'moss': ('83804e','earth'),
    'sward': ('8d8952','thatch'), 'lichen': ('9e985e','earth'), 'peat': ('746947','thatch'),
    'stalk': ('b5a677','thatch'), 'iron': ('645e54','cast_iron'),
    'bronze': ('b59260','bronze'), 'brass': ('ba9a68','bronze'),
    'wool': ('dbbd91','cloth'), 'team': ('ffffff','team'),
}


def apron(g,rx,ry):
    """An eroded rectilinear turf verge. The four extremities stay on axis."""
    for h,scale,mat in [(0,.982,'dirt'),(.018,1,'dirt'),(.046,.986,'moss')]:
        loop=[]
        for i in range(40):
            a=i*tau/40
            def corner(t):
                return (-1 if t < 0 else 1)*abs(t)**.49
            r=1 if i%10==0 else .979+.018*sin(i*4.3)
            loop.append((rx*corner(cos(a))*r*scale,ry*corner(sin(a))*r*scale,h))
        if h:
            g.rings([prev,loop],mat)
        prev=loop


def rubble(g,x,y,w,d,rows,h):
    """Lay individual rounded erratics with alternating joints around the sill."""
    g.box(x,y,.038,w-.015,d-.015,rows*h,'mortar')
    for side in range(4):
        length,thick=(w,d) if side%2==0 else (d,w)
        for row in range(rows):
            count=max(3,round(length/(1.82*h)))
            cuts=[0]+[(j+.5*(row%2))/count for j in range(count+1)
                      if 0<j+.5*(row%2)<count]+[1]
            for i,(a,b) in enumerate(zip(cuts,cuts[1:])):
                center=length*((a+b)/2-.5)
                reach=thick*.5+.008*sin(i+row)
                wx,wy=(center,reach*(1 if side==2 else -1)) if not side%2 else (
                    reach*(1 if side==1 else -1),center)
                size=(b-a)*length*.975
                bw,bd=(size,h*1.16) if not side%2 else (h*1.16,size)
                g.bevel_box(x+wx,y+wy,.042+row*h,bw,bd,h*(1+.075*sin(i*3+side)),
                            ('boulder','gneiss','rift','boulder')[(i+row*3+side)%4],h*.31)


def shake_roof(g,x,y,eave,radius,depth,rise,rows,cols):
    """Cloven timber shakes. Each overlapping toe has a split crown and uneven lip."""
    for sign in (-1,1):
        def roofpoint(t,u,h):
            bend=1-(2*u-1)**2
            return (x+sign*radius*t*(1+.022*bend),y+(u-.5)*depth,
                    eave+rise*(1-t)+.037*(1-bend)+h)
        # The eaves bow between gables. Facet the roof deck to follow that bow.
        for j in range(5):
            base=[roofpoint(t,u,-.011) for t,u in
                  ((0,j/5),(1,j/5),(1,(j+1)/5),(0,(j+1)/5))]
            g.rings([base,[(a,b,c-.045) for a,b,c in base]],'tar')
        for row in range(rows):
            cuts=[0]+[(j+.5*(row%2))/cols for j in range(cols+1)
                      if 0<j+.5*(row%2)<cols]+[1]
            for i,(a,b) in enumerate(zip(cuts,cuts[1:])):
                top=row/rows
                toe=(row+1)/rows
                mid=(a+b)*.5
                bump=.021+.003*((i*3+row)%4)
                gap=.001*min(1,1/depth)
                shape=[(top,a+gap,.007),(top,mid,.012),(top,b-gap,.007),
                       (toe,b-gap,bump),(toe+.010,mid+.13*(a-b),bump+.006),
                       (toe+.004*(i%2),a+gap,bump)]
                color=('shake','weathered','shake','shale','shake','weathered','shale')[
                    (i*11+row*5+sign)%7]
                g.rings([[roofpoint(t,u,h-.016) for t,u,h in shape],
                         [roofpoint(t,u,h) for t,u,h in shape]],color)
        for u in (0,1):
            g.stick(roofpoint(1,u,-.015),roofpoint(0,u,.023),.071,'oak',n=6)
    g.stick((x,y-depth/2-.026,eave+rise+.054),(x,y+depth/2+.026,eave+rise+.054),
            .078,'oak',n=8)


def serpent(g,y,level,mirror):
    """Two carved beast-headed windboards cross where the gable meets the ridge."""
    for s in (-1,1):
        profile=[(-.32,-.39),(-.252,-.40),(.069,.026),(.146,.194),(.202,.240),
                 (.274,.244),(.306,.218),(.269,.222),(.283,.191),(.345,.207),
                 (.348,.263),(.287,.300),(.198,.307),(.122,.259),(.066,.150)]
        g.front([(s*x,level+z) for x,z in profile],y-.039,.078,'carving')
        front=y+mirror*.045
        g.stick((s*.282,front,level+.266),(s*.282,front+mirror*.009,level+.266),
                .022,'iron',n=8)
        tube(g,[(s*x,front,level+z) for x,z in [(-.24,-.32),(-.05,-.09),
             (.059,.075),(.132,.22),(.214,.272),(.252,.275)]],.009,'tar',5)


def cloth(g,x,y,top,w,h):
    """A loom-width hanging with a folded shoulder, woven lozenges and tassels."""
    n=20
    def p(u,t):
        return (x+(u-.5)*w,y-.018*cos(u*4*pi)-.037*sin(pi*t)-.009*t,
                top-t*h-.012*sin(pi*u))
    for i in range(n):
        a,b=i/n,(i+1)/n
        for low,high,mat in [(0,.085,'team'),(.085,.12,'wool'),(.12,.86,'team'),
                             (.86,.89,'wool'),(.89,1,'team')]:
            q=[p(a,low),p(b,low),p(b,high),p(a,high)]
            g.rings([q,[(xx,yy+.01,zz) for xx,yy,zz in q]],mat)
        tail=p((a+b)/2,1)
        g.stick(tail,(tail[0]+.003,tail[1],tail[2]-.037-.008*sin(i)),.009,
                'wool' if i%3==1 else 'team',.006,n=4)
    for i in range(3):
        u=(i+.5)/3
        coords=[p(a,t) for a,t in [(u-.14,.44),(u,.26),(u+.14,.44),(u,.62),(u-.14,.44)]]
        tube(g,[(xx,yy-.009,zz) for xx,yy,zz in coords],.006,'wool',4)


def wicker(g,width,height,rows,stakes):
    """Hazel withies weave alternately fore and aft around planted uprights."""
    for i in range(stakes):
        x=width*((i+.5)/stakes-.5)
        g.stick((x,0,0),(x,0,height+.009),.018,'pinewood',.013,n=6)
    for j in range(rows):
        z=height*(j+.42)/rows
        coords=[(width*(i/(stakes*2)-.5),.012*cos((i+.1)*pi/2+j*pi),
                 z+.0025*sin(i*1.3+j*.57)) for i in range(stakes*2+1)]
        tube(g,coords,min(.012,height/rows*.49),'withe' if j%4 else 'reed',5)


def doors(g,x,fy,z,w,h):
    g.box(x,fy,z,w,.08,h,'tar')
    for j in range(8):
        g.box(x+w*((j+.5)/8-.5),fy-.043,z+.016,w/8-.003,.023,h-.033,
              'boards' if j%3 else 'pinewood')
    for side in (-1,1):
        g.box(x+side*(w/2+.015),fy-.047,z,.05,.06,h+.04,'oak')
    g.box(x,fy-.048,z+h-.02,w+.095,.085,.062,'oak')
    for f in (.24,.75):
        g.box(x+.09*w,fy-.063,z+h*f,.45*w,.017,.024,'iron')


def town(g):
    apron(g,1.92,1.94)
    rubble(g,0,.13,1.90,2.86,2,.135)
    g.box(0,.13,.304,1.87,2.83,.84,'pinewood')
    for side in (-1,1):
        yy=.13+side*1.415
        g.front([(-.945,1.09),(.945,1.09),(0,2.12)],yy-.025,.05,'tar')
        for j in range(24):
            xx=((j+.5)/24-.5)*1.86
            h=1.80-1.035*abs(xx)/.945
            g.box(xx,yy+side*.032,.313,.073,.037,h,'boards' if j%4 else 'oak')
        # The windboards frame a shallow relief of interwoven rope on the gable.
        for wing in (-1,1):
            for strand in (-1,1):
                pts=[]
                for j in range(17):
                    t=j/16
                    pts.append((wing*(.051+.51*t),yy+side*(.060+.005*cos(t*tau)),
                                1.906-.48*t+strand*.046*sin(t*tau)))
                tube(g,pts,.012,'oak' if strand==1 else 'carving',5)
        for j in range(38):
            py=.13+2.81*((j+.5)/38-.5)
            g.box(side*.942,py,.31,.04,.070,.85,'pinewood' if j%3==1 else 'boards')
        for j in range(8):
            py=-1.253+j*.39
            g.pillar(side*.964,py,.30,.055,.044,.855,'oak',10)
            for z in (.35,.97):
                g.pillar(side*.965,py,z,.054,.054,.023,'tar',10)
        g.box(side*.973,.13,.974,.055,2.86,.065,'carving')
        g.box(side*.973,.13,1.087,.063,2.86,.073,'oak')
        # Quartered ship shields on the Thing wall, riveted to a peg at the boss.
        from gen_wave5_highlands import shield
        for j in range(6):
            shield(g,side*.986,-.87+j*.42,.712,.141,side,'team' if j%2 else 'pinewood')
        serpent(g,yy+side*.151,2.245,side)
    shake_roof(g,0,.13,1.08,1.12,3.11,1.10,13,28)
    # Ridge smoke louver, capped with a separate pitched cowl.
    g.box(0,.27,2.148,.24,.46,.16,'tar')
    for side in (-1,1):
        for j in range(5):
            g.box(side*.119,.056+j*.106,2.22,.026,.033,.143,'oak')
        g.box(side*.12,.27,2.318,.049,.53,.045,'oak')
    shake_roof(g,0,.27,2.335,.174,.565,.097,2,6)
    # Pedimented public porch, ring-cut posts and a broad suspended meeting cloth.
    doors(g,0,-1.316,.315,.71,.79)
    g.box(0,-1.475,.20,1.21,.46,.11,'rift')
    for side in (-1,1):
        px=side*.466
        g.pillar(px,-1.62,.30,.091,.076,.81,'oak',12)
        for z,r in ((.3,.106),(.38,.083),(.95,.085),(1.028,.093),(1.085,.104)):
            g.pillar(px,-1.62,z,r,r,.034,'carving',12)
        g.stick((px,-1.62,.915),(px*.56,-1.62,1.14),.057,'boards')
        g.stick((side*.58,-1.67,1.065),(0,-1.67,1.445),.068,'carving')
        g.stick((side*.80,-1.595,.14),(side*.80,-1.595,1.33),.042,'oak',n=8)
        g.pillar(side*.8,-1.595,1.30,.034,.002,.097,'bronze',7)
        cloth(g,side*.8,-1.61,1.23,.255,.54)
    g.stick((-.53,-1.63,1.123),(.53,-1.63,1.123),.075,'oak',n=8)
    cloth(g,0,-1.65,1.103,.71,.32)
    shake_roof(g,0,-1.465,1.111,.61,.51,.34,4,6)
    for j in range(3):
        for i in range(5):
            g.bevel_box((i-2)*.197,-1.839+j*.105,.049+j*.061,.193,.14,.061,'gneiss',.019)
    # An attached open lean-to for storing trade bales, with a woven lower screen.
    for xx in (.95,1.52):
        for py in (-1.17,-.48):
            g.pillar(xx,py,.045,.04,.034,.67 if xx>1 else .98,'oak',8)
    for j in range(13):
        yy=-1.22+j*.067
        g.stick((.92,yy,1.022),(1.62,yy,.696),.073,
                ('oak','pinewood','boards')[j%3],n=4,squash=.48)
    panel=Joinery()
    wicker(panel,.68,.325,12,5)
    place(g,panel,1.511,-.83,.065,pi/2)
    # Mooring timbers and a splitting stump on the assembly hall's working side.
    for i in range(5):
        py=.67+.105*(i%3)
        z=.105+.085*(i//3)
        g.stick((1.18,py,z),(1.57+.03*sin(i),py,z+.004),.116,'tar',.102,n=10)
        g.stick((1.581+.03*sin(i),py,z+.004),(1.571+.03*sin(i),py,z+.004),
                .093,'end',n=10)
    g.pillar(1.38,.27,.04,.129,.104,.142,'pinewood',11)
    g.pillar(1.38,.27,.174,.105,.102,.016,'end',11)
    add_socket('SOCKET_RALLY',(0,-1.82,.13))


def turf_roof(g,x):
    """A continuous pitched sod blanket, eroded at the drip edge and sprouting sedge."""
    nx,ny=19,33
    for side in (-1,1):
        def pt(t,u,h=0):
            yy=(u-.5)*1.57
            ripple=(.012*sin(u*22+t*9)+.007*cos(u*35-t*17))*(.26+.74*t)
            dip=.017*sin(yy*14)*t
            return (x+side*(.716*t+dip*t),yy,.55+.438*(1-t)+.054*sin(t*pi)+ripple+h)
        for i in range(nx):
            for j in range(ny):
                a,b=i/nx,(i+1)/nx
                c,d=j/ny,(j+1)/ny
                shade=sin(i*.31+j*.41+side)+.53*cos(j*.32-i*.62)
                col='lichen' if shade>.87 else 'moss' if shade<-.67 else 'sward'
                face(g,[pt(a,c),pt(a,d),pt(b,d),pt(b,c)],col,(side,0,1))
        for j in range(ny):
            a,b=j/ny,(j+1)/ny
            low=-.056+.008*sin(j*1.74)
            face(g,[pt(1,a),pt(1,b),pt(1,b,low),pt(1,a,low)],'peat',(side,0,0))
        for u in (0,1):
            for i in range(nx):
                a,b=i/nx,(i+1)/nx
                face(g,[pt(a,u),pt(b,u),pt(b,u,-.057),pt(a,u,-.057)],
                     'peat',(0,2*u-1,0))
            g.stick(pt(1,u,-.071),pt(0,u,-.062),.052,'boards',n=6)
        # Sedge grows in scattered clumps, leans downslope and breaks the skyline.
        for k in range(182):
            t=.02+.97*((k*.61803399+.21)%1)
            u=.012+.976*((k*.41421356+.17)%1)
            if cos(t*16+u*11)+sin(u*38)<-.9:
                continue
            px,py,pz=pt(t,u,-.002)
            for q in range(3):
                a=k*2.4+q*1.6
                ox,oy=.019*cos(a),.014*sin(a)
                width=.0044
                base=(px+ox*.3,py+oy*.3,pz)
                tip=(px+ox+side*.007,py+oy,pz+.020+.014*(.5+.5*sin(a)))
                g.solid([base,(base[0]-width,base[1]+width,base[2]),
                         (base[0]+width,base[1]+width,base[2]+.002),tip],
                        [(0,1,2),(0,1,3),(1,2,3),(2,0,3)],'stalk' if q==0 else 'sward')


def house(g):
    apron(g,.965,.971)
    x=-.105
    rubble(g,x,0,1.16,1.36,2,.066)
    g.box(x,0,.171,1.12,1.33,.409,'daub')
    for side in (-1,1):
        y=side*.668
        g.front([(x-.576,.536),(x+.576,.536),(x,.94)],y-.019,.038,'daub')
        # The gable stays light between dark rafters, woven panel and door.
        g.stick((x-.557,y+side*.03,.536),(x,y+side*.03,.94),.052,'oak')
        g.stick((x+.557,y+side*.03,.536),(x,y+side*.03,.94),.052,'oak')
        for j in range(5):
            xx=x+(j-2)*.279
            ztop=.938-.70*abs(xx-x)
            g.stick((xx,y+side*.024,.156),(xx,y+side*.023,ztop),.052,'boards',n=6)
        for j in range(5):
            yy=(j-2)*.328
            g.stick((x+side*.565,yy,.163),(x+side*.586,yy,.572),.049,'boards',n=6)
        g.stick((x+side*.581,-.70,.555),(x+side*.581,.70,.555),.057,'oak',n=8)
        for j in range(4):
            yy=(j-1.5)*.329
            p=Joinery()
            wicker(p,.280,.205 if j%2 else .278,8 if j%2 else 11,4)
            place(g,p,x+side*.567,yy,.275 if j%2 else .243,side*pi/2)
        for j in (-1,1):
            panel=Joinery()
            wicker(panel,.207,.206,8,3)
            place(g,panel,x+j*.389,y+side*.022,.302,0 if side<0 else pi)
        g.stick((x-.584,y+side*.019,.529),(x+.584,y+side*.019,.529),.046,'oak',n=6)
    doors(g,x,-.697,.139,.314,.437)
    g.box(x-.374,-.701,.302,.166,.027,.139,'tar')
    for j in (-1,0,1):
        g.box(x-.374+j*.043,-.722,.306,.014,.019,.127,'oak')
    turf_roof(g,x)
    # Flue is open to the sky. Offset courses and a four-stone cap leave a true throat.
    cx,cy=x+.165,.345
    for k in range(4):
        for s in (-1,1):
            z=.834+k*.057
            g.bevel_box(cx,cy+s*.078,z,.216,.060,.060,'rift' if k%2 else 'boulder',.015)
            g.bevel_box(cx+s*.077,cy,z,.062,.115,.061,'gneiss',.015)
    g.box(cx,cy,.950,.09,.10,.012,'tar')
    for s in (-1,1):
        g.bevel_box(cx,cy+s*.081,1.056,.231,.067,.051,'boulder',.014)
        g.bevel_box(cx+s*.084,cy,1.056,.067,.113,.050,'gneiss',.014)
    # Split hardwood under a small shake-covered lean-to at the warm end.
    for j in range(11):
        yy=-.68+j*.071
        g.stick((x+.543,yy,.533),(x+1.028,yy,.327),.075,
                ('boards','oak','pinewood')[j%3],n=4,squash=.52)
    for yy in (-.681,.056):
        g.pillar(x+.979,yy,.047,.026,.025,.278,'boards',7)
        g.stick((x+.98,yy,.228),(x+.853,yy,.387),.033,'boards')
    for i in range(6):
        for j in range(4 if i not in (0,5) else 3):
            xx=x+.596+.067*i
            z=.073+j*.060+.009*sin(i*2.1)
            length=.384+.04*cos(i+j)
            g.stick((xx,-.635,z),(xx,-.635+length,z+.01*sin(j)),.071,'pinewood',
                    .065,n=9)
            g.stick((xx,-.637,z),(xx,-.649,z),.065,'end',n=9)
    # Red wool drying beside the hearth door reads from the standard game camera.
    for px in (x+.183,x+.538):
        g.stick((px,-.80,.051),(px+.013,-.755,.445),.024,'boards',n=7)
    g.stick((x+.154,-.761,.423),(x+.57,-.761,.423),.029,'oak',n=8)
    cloth(g,x+.357,-.771,.419,.304,.233)
