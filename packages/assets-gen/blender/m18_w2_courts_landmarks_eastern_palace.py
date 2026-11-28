"""Paired glazed hip-and-gable roofs of the jade audience hall."""

from math import cos, pi, sin, tau
from mathutils import Vector

from building_craft import Joinery
from m10_ordo_craft import pendant, piping, skin
from royal_masonry import clipped, place, spun


PAINT={
    'upper_glaze':('25745d','glazed_tile'), 'upper_crown':('398872','glazed_tile'),
    'blue_glaze':('326783','glazed_tile'), 'blue_crown':('49839a','glazed_tile'),
    'panel_ivory':('d7c89f','marble'), 'inkblue':('284f60','wood'),
    'lacquer_gold':('d3a445','gilt_bronze'), 'lit_paper':('eccc99','cloth'),
    'roof_shadow':('344940','wood')
}


def roof(g,cy,base,w,d,rise,upper,guardian):
    """The ends of the upper tier stop at the bargeboard. The front spans the ridge."""
    def sample(side,u,t):
        halfwidth=w-(.46*min(1,t/.58) if upper else .435*t)
        halfdepth=d*(1-t) if upper else d-.42*t
        height=base+rise*(.26*t+.74*t*t)+(.197 if upper else .162)*abs(u)**5*(1-t)**2
        if side==0: return (halfwidth*u,cy-halfdepth,height)
        if side==1: return (halfwidth,cy+halfdepth*u,height)
        if side==2: return (-halfwidth*u,cy+halfdepth,height)
        return (-halfwidth,cy-halfdepth*u,height)

    for side in range(4):
        end=.58 if upper and side%2 else 1.
        lanes=(29 if upper else 33) if side%2==0 else 23
        courses=(7 if not side%2 else 4) if upper else 3
        pan,crest=('upper_glaze','upper_crown') if upper else ('blue_glaze','blue_crown')
        # A rolled pan, a semi-cylindrical cover tile, and a thickened down-slope
        # nose follow the true perimeter. Side tiles converge along the hip.
        for k in range(courses):
            t0=end*k/courses
            t1=end*(k+1)/courses
            rows=[]
            overlap=.002 if k+1<courses else 0.
            for t,lip in ((t0,-.004),(t0+.006,.011),(t1+overlap,0.)):
                row=[]
                for lane in range(lanes):
                    for frac,bump in ((0,0),(.20,-.005),(.43,-.008),(.57,0.),
                                      (.66,.022),(.78,.028),(.89,.020)):
                        px,py,pz=sample(side,-1+2*(lane+frac)/lanes,t)
                        row.append((px,py,pz+lip+bump*(1-.24*t)))
                row.append(sample(side,1,t))
                rows.append(row)
            skin(g,rows,lambda j,i:crest if i%7 in (4,5) else pan)
        # An underside closes the contact between raised corners and roof fascia.
        lip=[Vector(sample(side,-1+2*j/lanes,0)) for j in range(lanes+1)]
        skin(g,[[tuple(v-Vector((0,0,.073))) for v in lip],lip],'tealwood')
        piping(g,[v-Vector((0,0,.054)) for v in lip],.013,'lacquer_gold',6)
        for i in range(lanes):
            v=Vector(sample(side,-1+2*(i+.76)/lanes,0))
            direction=Vector(((0,-1),(1,0),(0,1),(-1,0))[side]+(0,))
            g.stick(v+.002*direction,v+.017*direction,.044,crest,n=8)
        hip=[sample(side,1,end*j/12) for j in range(13)]
        piping(g,[(x,y,z+.021) for x,y,z in hip],.028,'lacquer_gold',8)
        for j in range(1,4):
            v=Vector(hip[j]); v.z+=.030
            g.stick(v,v+Vector((0,0,.033)),.036,'lacquer_gold',.012,n=7)
        if upper and side%2:
            ridge_x=(1 if side==1 else -1)*(w-.46)
            baseline=sample(side,0,end)[2]
            edge=[(ridge_x,cy+d*.42*s,base+rise*(.26*t+.74*t*t))
                  for j in range(17) for s in [-1+j/8] for t in [1-.42*abs(s)]]
            skin(g,[[(x,y,baseline-.011) for x,y,z in edge],edge],'redpanel',side==3)
            piping(g,edge,.015,'lacquer_gold',6)
            for sign in (-1,1):
                scroll=[(ridge_x+(.006 if side==1 else -.006),
                         cy+sign*(.040+j*.016),baseline+.07+.06*sin(j*pi/11))
                        for j in range(12)]
                piping(g,scroll,.008,'lacquer_gold',5)
    if upper:
        hw=w-.46
        for h,r,tone in ((-.006,.043,'oldgold'),(.032,.032,'lacquer_gold')):
            g.stick((-hw,cy,base+rise+h),(hw,cy,base+rise+h),2*r,tone,n=8)
        for s in (-1,1):
            guardian(g,s*(hw-.039),cy,base+rise+.041,s)
    else:
        a,b=w-.435,d-.42
        clipped(g,0,cy,base+rise-.014,2*a,2*b,.24,'tealwood',.025)
        for side in (-1,1):
            for j in range(12):
                x=a*(2*j-11)/12
                g.box(x,cy+side*(b+.005),base+rise+.059,.138,.021,.104,'lit_paper')
                for k in (-1,0,1):
                    g.box(x+k*.035,cy+side*(b+.020),base+rise+.057,.010,.014,.109,'cedar')


def cloud_beams(g,cy):
    # Flaring timber bracket arms are cut from a stepped silhouette on both axes.
    for side in range(4):
        frame=Joinery()
        bays=11 if side%2==0 else 8
        width=2.78 if side%2==0 else 1.94
        for j in range(bays):
            x=(j-(bays-1)/2)*width/bays
            for tier in range(2):
                h=1.335+.098*tier; arm=.072+.024*tier
                edge=[(-arm,.072),(-arm,.046),(-arm*.60,.041),(-arm*.49,.014),
                      (-.029,0),(.029,0),(arm*.49,.014),(arm*.60,.041),(arm,.046),(arm,.072)]
                frame.front([(x+dx,h+dz) for dx,dz in edge],-.035-.049*tier,.084,
                            'inkblue' if not tier else 'tealwood')
                frame.box(x,-.066-.049*tier,h+.050,.058,.074,.033,'lacquer_gold')
        a=side*pi/2
        place(g,frame,1.434*sin(a) if side%2 else 0,
              cy-(1.030*cos(a) if side%2==0 else 0),yaw=a)


def terrace_panels(g):
    for side in range(4):
        frame=Joinery()
        width=3.56 if side%2==0 else 2.73
        n=12 if side%2==0 else 9
        for j in range(n):
            x=width*((j+.5)/n-.5)
            if side==0 and abs(x)<.53: continue
            frame.bevel_box(x,-.009,.198,width/n-.008,.030,.101,'panel_ivory',.012)
            curl=[(x+(i/10-.5)*width/n*.80,-.029,.243+.024*sin(tau*i/10))
                  for i in range(11)]
            piping(frame,curl,.006,'buffstone',4)
        angle=side*pi/2
        place(g,frame,1.781*sin(angle),.30-1.412*cos(angle),yaw=angle)


def jade_court(g,dais,arcade,guardian,lantern):
    dais(g)
    terrace_panels(g)
    arcade(g)
    cy=.25
    cloud_beams(g,cy)
    roof(g,cy,1.546,1.708,1.219,.411,False,guardian)
    roof(g,cy,2.146,1.545,1.036,.677,True,guardian)
    for side in (-1,1):
        # Silk standards hang from the portico; the approach and carved stair remain open.
        pendant(g,side*.938,cy-1.111,1.399,.25,.465,fork=.06)
        lantern(g,side*1.48,-1.405)

