"""Silk, cedar and gilded felt of the Khan's octagonal assembly court."""
from math import atan2, cos, pi, sin, tau
from mathutils import Vector
from building_craft import Joinery
from royal_masonry import clipped, place, spun


def skin(g, rows, color, reverse=False):
    """Indexed open surface. Rows run up the surface or along a fabric fold."""
    start=len(g.verts)
    width=len(rows[0])
    for row in rows:
        g.verts.extend(Vector(p) for p in row)
    for j in range(len(rows)-1):
        for i in range(width-1):
            k=start+j*width+i
            face=(k,k+1,k+1+width,k+width)
            g.faces.append(face[::-1] if reverse else face)
            g.materials.append(color(j,i) if callable(color) else color)


def piping(g, path, width, color, sides=6):
    """One continuous modelling sweep, without a seam at every change in direction."""
    points=[Vector(p) for p in path]
    rings=[]
    for i,p in enumerate(points):
        tangent=(points[min(i+1,len(points)-1)]-points[max(i-1,0)]).normalized()
        ref=Vector((0,0,1)) if abs(tangent.z)<.92 else Vector((0,1,0))
        a=tangent.cross(ref).normalized(); b=tangent.cross(a)
        rings.append([p+width*(a*cos(tau*j/sides)+b*sin(tau*j/sides)) for j in range(sides)])
    g.rings(rings,color)


def pendant(g,x,y,top,w,h,steps=9,fork=.17):
    def point(u,t):
        return (x+w*u,y+.033*sin(tau*u+.4*t)-.019*t,top-h*t*(1-fork+fork*cos(4*pi*u)))
    us=[i/steps-.5 for i in range(steps+1)]
    for low,hi,tag in ((0,.07,'gilt'),(.07,.87,'team'),(.87,.91,'gilt'),(.91,1,'team')):
        skin(g,[[point(u,hi) for u in us],[point(u,low) for u in us]],tag)
    g.stick((x-.58*w,y,top+.005),(x+.58*w,y,top+.005),.034,'oldgold',n=6)
    path=[point(u,v) for u,v in ((0,.23),(.21,.43),(0,.61),(-.21,.43),(0,.23))]
    piping(g,[(px,py-.008,pz) for px,py,pz in path],.008,'gilt',5)


def wolf_standard(g,x,y,h,sign):
    spun(g,x,y,[(.04,.105),(.10,.10),(.14,.065),(.20,.058)],8,['ash','marble','cedar'])
    g.pillar(x,y,.17,.029,.023,h-.17,'oldgold',10)
    pendant(g,x,y,h-.11,.26,.76)
    # Upright ears, brow and elongated muzzle are cut as a little gold finial.
    head=Joinery()
    profile=[(-.095,.015),(-.07,.073),(-.076,.148),(-.014,.117),(.017,.143),
             (.045,.109),(.109,.089),(.133,.056),(.105,.037),(.065,.046),
             (.048,.012),(.014,-.020),(-.050,-.016)]
    head.front(profile,-.026,.052,'gilt')
    for sx in (-.028,.028):
        head.stick((.02,sx,.096),(.075,sx,.078),.014,'linen')
    place(g,head,x,y,h,-.16 if sign>0 else pi+.16)


def round_tent(g,x,y,z,r,low=False):
    n=16 if low else 48
    eave=z+(.35 if low else 1.30)
    top=eave+(.19 if low else .69)
    drums=[(z,r*.96),(z+.033,r),(eave-.09,r*.98),(eave-.025,r*.95),(eave,r*.935)]
    spun(g,x,y,drums,n,['oldgold','linen','team' if low else 'turquoise','gilt'])
    # Rounded tension surface: peaks of the twelve gores sit halfway between sewn ribs.
    sectors=8 if low else 12
    def dome(u,t):
        a=tau*u
        radius=r*(.935-.175*t-.520*t*t)
        puff=.016*r*sin(sectors*pi*u)**2*sin(pi*t)
        return (x+(radius+puff)*cos(a),y+(radius+puff)*sin(a),
                eave+(top-eave)*(1-(1-t)**1.34)+puff)
    across=3 if low else 6
    levels=4 if low else 8
    for s in range(sectors):
        rows=[[dome((s+k/across)/sectors,j/levels) for k in range(across+1)]
              for j in range(levels+1)]
        skin(g,rows,('linen' if low else ('silkgold' if s%3 else 'goldwarm')))
        piping(g,[dome(s/sectors,j/levels) for j in range(levels+1)],
               .007 if low else .012,'strap' if low else 'gilt',5)
    spun(g,x,y,[(top-.012,.245*r),(top+.025,.259*r),(top+.062,.224*r)],
         n,['oldgold','gilt'])
    if low:
        spun(g,x,y,[(top+.050,.084),(top+.095,.068),(top+.135,.011)],10,['cedar','oldgold'])
        pendant(g,x,y-r-.006,eave-.051,.18,.20,7)
        return
    # Diamond embroidery is laid on the wall of the tent, with the same arc as the felt.
    for i in range(32):
        a=i*tau/32
        def mark(du,dz): return (x+.992*r*cos(a+du),y+.992*r*sin(a+du),eave-.22+dz)
        for band in (0,.047):
            path=[mark(du*.090,dz*.061+band) for du,dz in ((-1,0),(0,.85),(1,0),(0,-.85),(-1,0))]
            piping(g,path,.008,'strap',4)
    # A pierced sun and crescent: their gaps survive as sky in the side silhouette.
    cx,cy=x,y
    cz=top+.243
    piping(g,[(cx+.176*cos(tau*j/28),cy,cz+.176*sin(tau*j/28)) for j in range(29)],
           .019,'gilt',7)
    for i in range(13):
        a=pi*i/12
        g.stick((cx+.181*cos(a),cy,cz+.181*sin(a)),
                (cx+.237*cos(a-.035),cy,cz+.237*sin(a-.035)),.028,'gilt',.006,n=5)
    g.front([(cx+.117*cos(a),cz+.116*sin(a)) for a in [pi+.40+j*(pi-.80)/15 for j in range(16)]]
            +[(cx+.117*cos(a),cz+.070*sin(a)+.001) for a in [tau-.40-j*(pi-.80)/15 for j in range(16)]],
            cy-.012,.024,'gilt')


def balustrade(g,a,b,style):
    a,b=Vector(a),Vector(b)
    length=(b-a).length
    part=Joinery()
    for h,w in ((.045,.047),(.217,.052)):
        part.box(0,0,h,length,.047,w,style)
    count=max(2,round(length/.18))
    for i in range(count):
        x=-length/2+(i+.5)*length/count
        r=.058
        for dx,dz,ex,ez in [(-r,0,0,r),(0,r,r,0),(r,0,0,-r),(0,-r,-r,0)]:
            part.stick((x+dx,0,.142+dz),(x+ex,0,.142+ez),.022,style)
    place(g,part,(a.x+b.x)/2,(a.y+b.y)/2,a.z,atan2(b.y-a.y,b.x-a.x))


def golden_ordo(g):
    cy=.20
    # Low octagonal fortress platform leaves room for the two separate guard yurts.
    spun(g,0,cy,[(0,1.75),(.055,1.82),(.12,1.77),(.31,1.65),(.36,1.69),(.41,1.68)],
         8,['ash','buffstone','ash','buffstone','marble'],pi/8)
    # Individually stepped courses and a carved cabochon on each face.
    for face in range(8):
        a=face*pi/4
        for z,rad in ((.12,1.603),(.218,1.579),(.305,1.547)):
            dx,dy=cos(a),sin(a); v=Vector((-dy,dx,0)); c=Vector((dx*rad,cy+dy*rad,z))
            g.stick(c-v*(rad*.409),c+v*(rad*.409),.021,'buffstone')
            for j in (-2,-1,0,1,2):
                pos=c+j*.228*v+(v*.072 if z==.218 else v*.0)
                g.stick(pos,pos+Vector((-dx*.014,-dy*.014,.073)),.011,'shadow')
    round_tent(g,0,cy,.402,1.19)
    # Fretwork and cedar slats line the octagonal ambulatory.
    sides=16
    outer=[Vector((1.565*cos(tau*i/sides-pi/2-pi/sides),
                   cy+1.565*sin(tau*i/sides-pi/2-pi/sides),.41)) for i in range(sides)]
    for i,p in enumerate(outer):
        q=outer[(i+1)%sides]
        for z,r0,r1,h,col in ((.41,.080,.063,.10,'buffstone'),(.505,.049,.046,.67,'cedar'),
                               (1.13,.063,.09,.08,'oldgold')):
            g.pillar(p.x,p.y,z,r0,r1,h,col,8)
        a,b=p.copy(),q.copy(); a.z=b.z=1.226
        g.stick(a,b,.082,'cedar')
        if i==0: continue
        balustrade(g,p,q,'cedar')
        center=Vector((0,cy,0))
        vec=p-center; vec.z=0
        vec2=q-center; vec2.z=0
        for k in range(5):
            out0=p.lerp(q,k/5); out1=p.lerp(q,(k+1)/5)
            inn0=center+vec.lerp(vec2,k/5)*.78; inn1=center+vec.lerp(vec2,(k+1)/5)*.78
            skin(g,[[(out0.x,out0.y,1.229),(out1.x,out1.y,1.229)],
                    [(inn0.x,inn0.y,1.318),(inn1.x,inn1.y,1.318)]],
                 'cedar' if k%3 else 'redwood')
        wave=[]; lower=[]
        for j in range(11):
            t=j/10; e=p.lerp(q,t); drop=.094*sin(pi*t)**.65
            wave.append((e.x,e.y,1.212)); lower.append((e.x,e.y,1.188-drop))
        skin(g,[lower,wave],'team')
        piping(g,lower,.010,'gilt',5)
    # Front portal and gathered curtains beneath the high peaked entry awning.
    g.box(0,cy-1.15,.41,.70,.105,.78,'cedar')
    for s in (-1,1):
        g.box(s*.154,cy-1.215,.43,.269,.027,.64,'redwood')
        for j in range(2):
            x=s*.151;z=.58+j*.273
            piping(g,[(x-.086,cy-1.239,z),(x,cy-1.239,z+.102),(x+.086,cy-1.239,z),
                      (x,cy-1.239,z-.102),(x-.086,cy-1.239,z)],.011,'gilt',5)
        g.pillar(s*.386,cy-1.53,.405,.055,.052,.85,'cedar',10)
        rows=[]
        for j,(z,off,w) in enumerate(((1.35,.256,.145),(1.17,.288,.115),(.89,.340,.055),
                                      (.81,.343,.044),(.72,.326,.062),(.42,.318,.083))):
            rows.append([(s*(off+w*(k/4-.5)*2),cy-1.543-.034*cos(k*pi),z) for k in range(5)])
        skin(g,rows,'team',s>0)
        g.pillar(s*.343,cy-1.547,.80,.047,.048,.043,'gilt',8)
        for j in range(3):
            yy=cy-1.08-.24*j
            piping(g,[(0,yy,1.565),(.46*s,yy,1.306)],.020,'gilt')
        skin(g,[[(0,cy-1.066,1.57),(.472*s,cy-1.066,1.295)],
                [(0,cy-1.61,1.57),(.472*s,cy-1.61,1.295)]],'team',s>0)
        round_tent(g,s*1.325,-1.33,.012,.46,True)
        wolf_standard(g,s*1.59,-.69,2.04,s)
    for i in range(7):
        g.box(0,-1.857+i*.061,0,.74,.09,.056+i*.055,'buffstone' if i%2 else 'marble')
    for s in (-1,1):
        g.stick((s*.422,-1.913,.070),(s*.422,-1.389,.41),.10,'ash')
