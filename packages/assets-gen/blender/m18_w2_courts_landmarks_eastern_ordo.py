"""Felt, silk appliqué and gilt pierced crown of the khan's audience court."""

from math import cos, pi, sin, tau
from mathutils import Vector

from building_craft import Joinery
from m10_ordo_craft import pendant, piping, skin
from royal_masonry import clipped, place, spun


PAINT={'ivory_felt':('e5d5b3','cloth'),'wool_shadow':('bfac92','cloth'),
       'burgundy':('934239','silk'),'indigo':('29475a','silk'),
       'enamel':('307f88','glazed_tile'),'crown_gold':('cf9a47','gilt_bronze'),
       'burnished':('a4763c','bronze'),'peacock':('386478','silk'),
       'sunthread':('e0b367','silk'),'trim_oak':('845335','wood'),
       'silkgold':('d0a256','silk'),'goldwarm':('d8a454','silk')}


def terrace(g):
    clipped(g,0,.08,0,3.83,3.58,.065,'ash',.080)
    clipped(g,0,.22,.06,3.77,3.16,.261,'ash',.04)
    clipped(g,0,.22,.313,3.81,3.20,.054,'buffstone',.048)
    # Rubble is laid in offset ashlar courses; the shallow front paving remains visible.
    for side in range(4):
        wall=Joinery(); width=3.69 if side%2==0 else 3.06
        for row in range(3):
            joints=[-width*.5]+[width*(-.5+(i+.5*(row%2))/13)
                                for i in range(1,13)]+[width*.5]
            for j,(a,b) in enumerate(zip(joints,joints[1:])):
                wall.bevel_box((a+b)*.5,-.002,.066+row*.082,b-a-.009,.048,.079,
                               ('buffstone','ash','buffstone','marble')[(row*3+j)%4],.007)
        for i in range(9):
            x=(i-4)*width/8
            if side==0 and abs(x)<.53: continue
            spun(wall,x,.030,[(.362,.043),(.386,.054),(.544,.036),(.562,.055),
                               (.587,.048),(.602,.016)],8,
                 ['oldgold','trim_oak','crown_gold','oldgold','crown_gold'])
        for z in (.408,.529):
            spans=((-width/2,-.59),(.59,width/2)) if side==0 else ((-width/2,width/2),)
            for a,b in spans: wall.stick((a,0,z),(b,0,z),.034,'trim_oak',n=6)
        ang=side*pi/2
        place(g,wall,1.881*sin(ang),.22-1.578*cos(ang),yaw=ang)
    for j in range(7):
        g.bevel_box(0,-1.796+.078*j,.024,.94,.096,.046*(j+1),'buffstone',.008)
    for i in range(12):
        for j in range(2):
            g.bevel_box((i-5.5)*.289,-1.273+j*.155,.363,.282,.148,.017,
                        'buffstone' if (i+2*j)%4 else 'marble',.004)


def canopy(g,x,y,z,r,royal):
    sectors=20 if royal else 12
    eave=z+r*(.775 if royal else .98)
    rise=r*(.64 if royal else .68)
    def wall(a,h,extra=0):
        radius=r*(.986-.026*h+.014*cos(sectors*a)*sin(pi*h))+extra
        return (x+radius*cos(a),y+radius*sin(a),z+(eave-z)*h)
    def hood(a,t,extra=0):
        radius=r*(.972-.316*t-.354*t*t)
        billow=r*.017*(.5-.5*cos(sectors*a))*sin(pi*t)
        return (x+(radius+billow+extra*.62)*cos(a),y+(radius+billow+extra*.62)*sin(a),
                eave+rise*(1.21*t-.21*t*t)+billow+extra*.77)
    for k in range(sectors):
        across=8 if royal else 5
        def band(func,levels,tone):
            skin(g,[[func((k+j/across)*tau/sectors,h) for j in range(across+1)]
                    for h in levels],tone)
        band(wall,[0,.13,.35,.57,.79,.82],'ivory_felt' if k%4 else 'wool_shadow')
        band(wall,[.82,.86],'indigo')
        band(wall,[.86,.97],'burgundy')
        band(wall,[.97,1],'sunthread')
        band(hood,[0,.12,.25,.38,.5,.65,.78,.9,1],'ivory_felt')
        a=k*tau/sectors
        piping(g,[wall(a,j/7,.010) for j in range(8)],.009*r,'strap',5)
        piping(g,[hood(a,j/8,.009*r) for j in range(9)],.008*r,'strap',5)
        # Leather anchorage and a short splayed pair of ties at each meridional seam.
        for side in (-1,1):
            piping(g,[wall(a+side*j*.008,.81-j*.014,.016*r) for j in range(4)],
                   .006*r,'strap',4)
        if royal:
            for flip in (-1,1):
                center=(k+.5)*tau/sectors
                # Opposed horn scrolls run through the burgundy woven fascia.
                scroll=[]
                for j in range(12):
                    t=j/11
                    u=.37*(1-t*.76)*cos(1.45*tau*t)
                    v=.045*(1-t*.76)*sin(1.45*tau*t)
                    scroll.append(wall(center+flip*(.30+u)*tau/sectors,.915+v,.022))
                piping(g,scroll,.008,'sunthread',5)
    if not royal:
        top=eave+rise
        spun(g,x,y,[(top-.007,r*.31),(top+.025,r*.30),(top+.081,r*.113),
                    (top+.113,r*.064),(top+.145,r*.013)],12,
             ['burnished','crown_gold','oldgold','crown_gold'])
        return
    # Each appliqué flower conforms to the curved tent in both directions.
    # Inward-set blue petals and a raised couched gold border read in grazing light.
    for flower in range(8):
        center=(flower+.5)*tau/8
        def patch(u,v,height):
            return hood(center+.270*u,.437+.235*v,height)
        for petal in range(10):
            angle=tau*petal/10
            def p(rad,wd,extra):
                return patch(rad*cos(angle)-wd*sin(angle),rad*sin(angle)+wd*cos(angle),extra)
            outline=[(.16,0),(.43,-.090),(.81,-.137),(.953,-.071),
                     (.995,0),(.950,.076),(.81,.137),(.43,.09),(.16,0)]
            pts=[p(t,w,.011) for t,w in outline[:-1]]
            hub=Vector(p(.61,0,.026))
            start=len(g.verts);g.verts.extend([hub]+[Vector(pos) for pos in pts])
            for i in range(len(pts)):
                g.faces.append((start,start+i+1,start+(i+1)%len(pts)+1))
                g.materials.append('peacock' if i<4 else 'enamel')
            piping(g,[p(t,w,.017) for t,w in outline],.0084,'crown_gold',4)
        for radius,height,mat in ((.21,.028,'crown_gold'),(.136,.040,'enamel')):
            ring=[patch(radius*cos(tau*j/20),radius*sin(tau*j/20),height) for j in range(21)]
            piping(g,ring,.012,mat,6)
    crown(g,x,y,eave+rise,r)


def crown(g,x,y,z,r):
    spun(g,x,y,[(z-.153*r,.445*r),(z-.115*r,.447*r),(z-.095*r,.437*r),
                (z+.008*r,.357*r),(z+.035*r,.345*r),(z+.057*r,.35*r)],
         64,['burnished','crown_gold','silkgold','goldwarm','crown_gold'])
    for k in range(24):
        a=k*tau/24
        piping(g,[(x+size*r*cos(a),y+size*r*sin(a),z+h*r) for size,h in
                  ((.448,-.145),(.444,-.105),(.425,-.074),(.383,-.022),(.350,.048))],
               .007*r,'crown_gold',5)
    spun(g,x,y,[(z+.050*r,.326*r),(z+.19*r,.26*r),(z+.222*r,.267*r),
                (z+.238*r,.273*r)],32,['indigo','oldgold','crown_gold'])
    for k in range(16):
        a=k*tau/16
        g.stick((x+.328*r*cos(a),y+.328*r*sin(a),z+.056*r),
                (x+.264*r*cos(a),y+.264*r*sin(a),z+.186*r),.025*r,'oldgold',n=6)
        for sign in (-1,1):
            pts=[]
            for j in range(9):
                t=j/8; aa=a+sign*.081*sin(t*pi)
                rr=r*(.271+.025*sin(t*pi))
                pts.append((x+rr*cos(aa),y+rr*sin(aa),z+r*(.232+t*(.11+.035*(k%2)))))
            piping(g,pts,.009*r,'crown_gold',5)


def audience_portal(g):
    for side in (-1,1):
        x=side*.47
        spun(g,x,-1.230,[(.370,.066),(.440,.069),(.477,.047),(1.156,.048),
                         (1.195,.071),(1.252,.073)],12,
             ['oldgold','crown_gold','trim_oak','oldgold','crown_gold'])
        pendant(g,side*.56,-1.251,1.228,.247,.643,fork=.048)
        # Pleated inner doors gather at the waist and fall open over the threshold.
        def fold(u,v):
            px=side*(.040+.182*u+.075*sin(pi*v)+.12*v)
            return (px,-.997-.026*cos(3*tau*u)-.012*sin(pi*v),1.210-.784*v)
        skin(g,[[fold(i/12,j/8) for i in range(13)] for j in range(9)],'burgundy',side>0)
        for i in range(4):
            piping(g,[fold(i/3,j/8) for j in range(9)],.004,'sunthread',5)
    g.bevel_box(0,-1.223,1.215,1.19,.106,.119,'trim_oak',.015)
    g.bevel_box(0,-1.285,1.236,1.057,.031,.071,'indigo',.009)
    skin(g,[[(-.60,y,z),(.60,y,z)] for y,z in
            ((-1.29,1.336),(-1.16,1.348),(-.98,1.392),(-.78,1.477))],'indigo')
    for side in (-1,1):
        piping(g,[(side*.603,y,z) for y,z in ((-1.31,1.333),(-1.16,1.349),
               (-.98,1.392),(-.78,1.479))],.023,'crown_gold',6)
    piping(g,[(-.51+i*.51/24,-1.304,1.270+.017*sin(i*pi/6)) for i in range(49)],
           .008,'crown_gold',5)


def horsehair_standard(g,x,y):
    spun(g,x,y,[(.368,.077),(.422,.075),(.463,.036),(1.426,.030),(1.493,.060),
                (1.537,.027),(1.601,.020)],12,
         ['ash','oldgold','trim_oak','oldgold','crown_gold','burnished'])
    for j in range(12):
        angle=j*tau/12
        rows=[]
        for t in (0,.16,.52,.77,1):
            rad=.022+.070*sin(pi*t)**.74
            rows.append([(x+.032*t*t+rad*cos(angle+v),y+rad*sin(angle+v),
                          1.435-t*(.465+.080*sin(4.32*j))) for v in (-.27,0,.27)])
        skin(g,rows,'ivory_felt' if j%3 else 'wool_shadow',True)
    for side in (-1,1):
        piping(g,[(x+side*.060*sin(pi*j/9),y,1.58+j*.014) for j in range(10)],.011,'crown_gold',6)


def khan_court(g):
    terrace(g)
    canopy(g,0,.25,.373,1.240,True)
    for side in (-1,1):
        canopy(g,side*1.418,.87,.373,.435,False)
        horsehair_standard(g,side*1.238,-1.042)
        pendant(g,side*1.15,-1.393,.505,.315,.396,fork=.035)
    audience_portal(g)

