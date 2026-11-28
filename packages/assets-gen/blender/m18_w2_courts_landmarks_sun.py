"""Limestone audience terraces with a feathered sun comb and a pair of scaled serpent rails."""
from math import cos, pi, sin, tau

from mathutils import Vector
from building_craft import Joinery
from royal_masonry import clipped, crest_banner, place, spun
from gen_m10_sun_court import (CY, SUMMIT, batter, disk, face_block, leaf,
                              offering, patch, staircase, terrace)

PAINT={
    'vermillion':('b84b32','plaster'), 'clayred':('c75d39','plaster'),
    'jadegrey':('5e9189','marble'), 'jadelit':('73b1a0','marble'),
    'jadedark':('29726b','marble'), 'jadegreen':('33937f','marble'),
    'leaf':('d7a650','gold'), 'honey':('e6bd71','gilt_bronze'),
    'shadowgold':('a77845','bronze'), 'night':('373536','obsidian'),
    'brass':('bb995e','gilt_bronze'), 'maskstone':('cda976','stone'),
}


def border(g, level, width, depth, z):
    """The raised green zigzag tracks real corners and breaks only at the stairwell."""
    for side in range(4):
        part=Joinery()
        span=(width if side%2==0 else depth)/2-.076
        y=-(depth if side%2==0 else width)/2+.040
        ranges=[(-span,span)] if side else [(-span,-.722),(.722,span)]
        for a,b in ranges:
            mid=(a+b)/2
            l=b-a
            part.box(mid,y-.016,z+.189,l,.046,.182,'vermillion')
            n=max(1,round(l/.295))
            step=l/n
            for j in range(n):
                u=a+j*step
                # Tesserae meet at quarter turns; each jewel has a bevelled face.
                for dx,w,h,dh in ((0,.29,.046,.023),(.27,.17,.103,.024),(.40,.39,.044,.082),
                                  (.79,.17,.103,.024),(.94,.06,.046,.023)):
                    face_block(part,u+(dx+w/2)*step,y-.043,z+.190+dh*1.22,
                               w*step-.0015,h*1.22,0,('jadegreen','jadedark','jadelit')[(j+side+level)%3],.016)
                face_block(part,u+.56*step,y-.037,z+.210,.15*step,.024,0,'honey',.014)
            part.box(mid,y-.008,z+.179,l,.041,.021,'honey')
        place(g,part,0,CY,0,side*pi/2)


def lens(g,x,y,z,w,h,d,color):
    # Chamfered gemstone or raised carved eyelid, in a forward-facing X/Z relief.
    rings=[]
    for t,r in ((0,.83),(.27,1),(.76,.91),(1,.50)):
        rings.append([(x+w*.5*r*cos(i*tau/8),y-d*t,z+h*.5*r*sin(i*tau/8)) for i in range(8)])
    g.rings(rings,color)


def mask(g,x,y,z,scale,color,eyes):
    """Crown fluting, bridge, stepped cheek plates and cut teeth create a readable relief."""
    head=Joinery()
    head.front([(-.37,.23),(-.29,.43),(-.11,.49),(.11,.49),(.29,.43),(.37,.23),
                (.35,-.14),(.22,-.34),(0,-.41),(-.22,-.34),(-.35,-.14)],-.020,.134,color)
    for s in (-1,1):
        head.front([(s*.025,.24),(s*.17,.34),(s*.33,.28),(s*.34,.18),(s*.17,.25),
                    (s*.05,.18)],-.079,.07,color)
        lens(head,s*.164,-.082,.125,.228,.120,.058,eyes)
        lens(head,s*.164,-.143,.127,.106,.078,.021,'night')
        head.front([(s*.102,.020),(s*.25,.071),(s*.315,.001),(s*.26,-.145),
                    (s*.145,-.125)],-.060,.065,color)
        for k in range(2):
            disk(head,s*(.37+.015*k),-.027,-.104+k*.245,.100,.085,'shadowgold' if eyes=='honey' else 'coping',16)
            disk(head,s*(.37+.015*k),-.046,-.104+k*.245,.059,.042,color,12)
            disk(head,s*(.37+.015*k),-.060,-.104+k*.245,.023,.022,eyes,9)
        lens(head,s*.159,-.066,-.236,.069,.089,.047,'ivory')
    head.solid([(-.087,-.057,.203),(.087,-.057,.203),(-.128,-.088,-.069),
                (.128,-.088,-.069),(.018,-.197,-.016),(0,-.145,-.108)],
               [(0,1,4),(0,4,2),(1,3,4),(2,4,5),(4,3,5),(2,5,3)],color)
    lens(head,0,-.068,-.19,.305,.092,.033,'night')
    for k in range(3):
        lens(head,(k-1)*.063,-.107,-.173,.052,.045,.030,'ivory')
    for k in range(7):
        a=(k-3)/3
        head.stick((a*.20,-.048,.39-abs(a)*.04),(a*.26,-.057,.468-abs(a)*.048),
                   .032,'honey' if eyes=='honey' else 'coping',n=5)
    head.verts=[v*scale for v in head.verts]
    place(g,head,x,y,z)


def feather(g,start,end,width,variant):
    """Two notched vanes catch the light independently on their thick, tapering quill."""
    a,b=Vector(start),Vector(end)
    axis=(b-a).normalized()
    normal=Vector((0,-1,0))
    cross=axis.cross(normal).normalized()
    rings=[]
    for k in range(14):
        t=k/13
        shaft=a.lerp(b,t)
        shaft.y+=.047*sin(t*pi)
        r=width*(sin(t*pi)**.68+.018)
        rings.append([shaft+cross*r*(1-(.18 if k in (5,9) else 0)),
                      shaft+normal*.028*sin(t*pi),shaft-cross*r*(1-(.20 if k in (4,10) else 0)),
                      shaft-normal*.017*sin(t*pi)])
    tag=('jadedark','jadegreen','jadelit','jadegrey')[variant%4]
    g.rings(rings,[tag]+[c for _ in range(13) for c in (tag,'jadegreen',tag,'jadedark')]+[tag])
    for i in range(2,12,2):
        k=i/13
        spine=a.lerp(b,k)
        spine.y+=.047*sin(k*pi)-.029*sin(k*pi)
        for s in (-1,1):
            tip=a.lerp(b,k+.095)+cross*(s*width*.77*sin((k+.07)*pi)**.68)
            tip.y+=.047*sin((k+.095)*pi)-.015
            g.stick(spine,tip,.0075,'jadedark',.0035,n=4)


def solar_comb(g):
    base=SUMMIT+1.009
    cy=.400
    for j in range(19):
        a=(j+.7)*pi/19.4
        length=.84+.15*sin(a)+.065*(j%2)
        feather(g,(.37*cos(a),cy+.03,base+.25*sin(a)),
                (length*cos(a),cy+.124,base+length*sin(a)),.059,j)
    # A carved circular clock face rises from the parapet surrounded by nine gilt keys.
    for r,depth,tag in ((.560,.115,'shadowgold'),(.541,.106,'honey'),(.493,.095,'vermillion'),
                        (.461,.085,'honey'),(.428,.074,'jadedark')):
        pts=[(r*cos(k*pi/40),base+r*sin(k*pi/40)) for k in range(41)]
        g.front(pts,cy-depth,depth+.008,tag)
        cy-=.027
    for i in range(9):
        a=(i+.3)*pi/8.6
        def xy(r,v):
            return (r*cos(a)-v*sin(a),base+r*sin(a)+v*cos(a))
        plaque=[xy(.515,-.032),xy(.717,-.032),xy(.726,.061),xy(.64,.061),
                xy(.64,.030),xy(.69,.030),xy(.69,0),xy(.515,0)]
        g.front(plaque,.218,.061,'honey')
    mask(g,0,.128,base+.241,.86,'leaf','honey')


def serpent_spines(g):
    front,run,lower,rise=-1.87,1.39,.087,SUMMIT-.087
    direction=Vector((0,run,rise)).normalized()
    n=Vector((0,-direction.z,direction.y))
    for s in (-1,1):
        for i in range(19):
            t=.24+i*.039
            x=s*(.621+.021*sin(t*13))
            pos=Vector((x,front+t*run,lower+t*rise+.162))
            for lane in (-1,0,1):
                center=pos+direction*.035*(abs(lane)) + Vector((lane*.055,0,0))
                outline=[(-.034,.029),(-.031,.058),(0,.081),(.031,.058),(.034,.028),(0,-.025)]
                ring=[center+Vector((u,0,0))+direction*v for u,v in outline]
                # Distinct light-catching carved scales overlap downhill like a real serpent's skin.
                cap=center+direction*.032+n*(.035 if lane==0 else .025)
                pts=ring+[cap]
                shade=('jadegrey','jadelit','ivory')[(i//3+lane)%3] if lane else 'clayred'
                g.solid(pts,[tuple(range(5,-1,-1))]+[(k,(k+1)%6,6) for k in range(6)],shade)

        # Heavy supraorbital scales pitch the eyes up into the gameplay camera.
        x=s*.67
        for side in (-1,1):
            brow=Joinery()
            for j in range(4):
                u=(j-1.5)*.039
                brow.stick((u,-.021,.026*sin(pi*j/3)),(u+.033,-.047,.054-.012*j),
                           .036,'clayred' if j%2==0 else 'jadegreen',.023,n=6)
            disk(brow,0,-.057,0,.047,.020,'shadowgold',14)
            disk(brow,0,-.076,.004,.027,.013,'night',10)
            for v in brow.verts:
                v.y,v.z=v.y*.91+v.z*.415,v.z*.91-v.y*.415
            place(g,brow,x+side*.160,-1.625,.643,side*pi/2)
            for j in range(3):
                g.stick((x+side*.052,-1.827+j*.059,.546+j*.023),
                        (x+side*(.082+.008*j),-1.791+j*.061,.567+j*.032),
                        .023,'jadegreen',.011,n=5)
        g.front([(x-.084,.255),(x,.247),(x+.083,.256),(x+.047,.279),(x-.041,.281)],
                -1.875,.059,'clayred')


def stela(g,x):
    part=Joinery()
    clipped(part,0,0,.085,.332,.205,.099,'coping',.025)
    part.front([(-.14,.18),(.14,.18),(.132,.52),(.107,.59),(.043,.62),
                (-.042,.62),(-.108,.584),(-.135,.53)],-.035,.087,'maskstone')
    mask(part,0,-.043,.485,.170,'coping','jadegrey')
    for i in range(4):
        x0=(i%2-.5)*.076
        lens(part,x0,-.050,.242+i//2*.066,.061,.052,.014,'jadegrey')
    place(g,part,x,-1.692)


def portico(g):
    z=SUMMIT
    clipped(g,0,.237,z,1.81,1.11,.098,'coping',.030)
    g.box(0,.601,z+.093,1.49,.22,.574,'tufalight')
    for s in (-1,1):
        g.box(.70*s,.360,z+.09,.14,.418,.575,'tufalight')
    for x in (-.716,-.238,.238,.716):
        for zz,w,h,tag in ((.091,.221,.045,'coping'),(.136,.206,.036,'clayred'),
                            (.172,.182,.037,'jadegreen'),(.209,.180,.250,'tufalight'),
                            (.459,.180,.141,'ivory'),(.600,.191,.038,'jadegreen'),
                            (.638,.224,.044,'clayred'),(.682,.252,.046,'coping')):
            clipped(g,x,-.179,z+zz,w,w,h,tag,.013)
    for zz,w,d,h,tag in ((.712,1.819,1.073,.061,'coping'),(.773,1.822,1.06,.144,'vermillion'),
                         (.911,1.875,1.122,.041,'jadegreen'),(.952,1.921,1.16,.057,'coping')):
        clipped(g,0,.231,z+zz,w,d,h,tag,.020)
    for side in range(4):
        panel=Joinery()
        length=1.77 if side%2==0 else .994
        reach=.538 if side%2==0 else .915
        count=3 if side%2==0 else 2
        for i in range(count):
            u=((i+.5)/count-.5)*length
            mask(panel,u,-reach-.023,z+.839,.243,'maskstone','ivory')
        for j in range(6 if side%2==0 else 4):
            u=((j+.5)/(6 if side%2==0 else 4)-.5)*length
            face_block(panel,u,-reach-.002,z+.842,.116,.059,0,'jadegreen')
        place(g,panel,0,.231,0,side*pi/2)
    clipped(g,0,.34,z+.101,.403,.258,.115,'clayred',.022)
    clipped(g,0,.34,z+.213,.443,.287,.042,'maskstone',.020)
    altar=Joinery()
    offering(altar,0,0)
    place(g,altar,0,.366,.254)
    solar_comb(g)
    for s in (-1,1):
        x=s*.989
        g.pillar(x,.452,z,.045,.021,1.117,'shadowgold',12)
        disk(g,x,.447,z+1.143,.066,.038,'leaf',16)
        crest_banner(g,x,.402,z+1.034,.277,.602)
        offering(g,s*.787,-.461)


def audience_court(g):
    clipped(g,0,0,0,3.84,3.84,.09,'tufadark',.055)
    for i in range(4):
        w,d,z=3.72-.550*i,3.46-.525*i,.088+i*.454
        terrace(g,i,w,d,z)
        border(g,i,w,d,z)
    clipped(g,0,.307,SUMMIT-.042,2.055,1.526,.042,'coping',.028)
    for s in (-1,1):
        clipped(g,s*.870,-.598,SUMMIT-.042,.316,.389,.042,'coping',.022)
        stela(g,s*1.32)
    staircase(g)
    serpent_spines(g)
    portico(g)
