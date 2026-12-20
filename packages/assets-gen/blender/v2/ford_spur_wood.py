"""Laminated arches, bent rafters, brass casting and livery for the Spur."""
from math import sin, cos, pi
from mathutils import Vector as V

Z=V((0,0,1))


def loft(k,points,axis,width,depth,key):
    """A continuous rib cut square to the bend, not intersecting box ends."""
    p=[V(a) for a in points]
    axis=V(axis).normalized()
    sections=[]
    for i,c in enumerate(p):
        tangent=(p[min(len(p)-1,i+1)]-p[max(i-1,0)]).normalized()
        cross=tangent.cross(axis).normalized()
        w=width if isinstance(width,(int,float)) else width[i]
        a=cross.cross(tangent)*(.5*depth)
        b=cross*(.5*w)
        sections.append([c-a-b,c+a-b,c+a+b,c-a+b])
    k.panel(sections[0][::-1],key)
    for left,right in zip(sections,sections[1:]):
        for j in range(4):
            k.panel([left[j-1],left[j],right[j],right[j-1]],key)
    k.panel(sections[-1],key)


def bow(k,a,b,rise,width,depth,*,trim=None,steps=8):
    """Shoulder to shoulder elliptical arch, optional facing fillet."""
    a,b=V(a),V(b)
    across=(b-a).normalized()
    normal=across.cross(Z)
    center=(a+b)*.5
    radius=.5*(b-a).length
    angles=[pi*i/steps for i in range(steps+1)]
    points=[center-across*(radius*cos(t))+Z*(rise*sin(t)) for t in angles]
    widths=[width*(1.37-.5*sin(t)) for t in angles]
    loft(k,points,normal,widths,depth,"oak")
    if trim:
        loft(k,[p+normal*(depth*.493) for p in points],normal,width*.31,.017,trim)


def pier(k,x,y,z,h,bottom,top,key="stone",*,shift=(0,0)):
    """Squared battered ashlar post, chamfered at all four corners."""
    def section(height,size,f):
        return [(x+i*size*.5+shift[0]*f,y+j*size*.5+shift[1]*f,height) for i,j in
                [(-.76,-1),(.76,-1),(1,-.76),(1,.76),(.76,1),(-.76,1),(-1,.76),(-1,-.76)]]
    lo=section(z,bottom,0.)
    hi=section(z+h,top,1.)
    for i in range(8):
        k.panel([lo[i-1],lo[i],hi[i],hi[i-1]],key)
    k.panel(hi,key)


def bell(k,x,y,bottom,s):
    """Turn a tall waisted bronze bell, genuinely hollow beneath its flared lip."""
    profile=[(.273,.084),(.38,.005),(.436,.042),(.42,.088),(.356,.132),
             (.327,.186),(.275,.42),(.268,.601),(.237,.68),(.164,.732),(.08,.746)]
    count=16
    def ring(rad,h):
        return [(x+s*rad*cos(2*pi*i/count),y+s*rad*sin(2*pi*i/count),bottom+s*h) for i in range(count)]
    prev=None
    for j,(r,h) in enumerate(profile):
        row=ring(r,h)
        if prev:
            for i in range(count):
                k.panel([prev[i-1],prev[i],row[i],row[i-1]],
                        "tar" if j==1 else ("jade" if j==5 else "gold"))
        else:
            k.panel(row[::-1],"shade")
        prev=row
    k.panel(prev,"gold")
    for r,z,key in ((.307,.302,"gold"),(.282,.57,"cut")):
        a,b=ring(r,z),ring(r-.004,z+.021)
        for i in range(count):
            k.panel([a[i-1],a[i],b[i],b[i-1]],key)
    pier(k,x,y,bottom-.071*s,.151*s,.108*s,.135*s,"tar")
    pier(k,x,y,bottom+.691*s,.22*s,.16*s,.154*s,"gold")
    k.box((x,y,bottom+.898*s),(.482*s,.216*s,.124*s),"tar")


def banner(k,x,y,z,w,h,angle=0.):
    """Split-tail pennant; raised metal binding is separate from the dye."""
    def pt(a,b):
        sway=.032*sin(4.1*a+2.7*b)+.024*b
        return (x+a*w*cos(angle)+sway*sin(angle),
                y+a*w*sin(angle)-sway*cos(angle),z-h*b-.13*h*max(0.,(b-.78)/.22)*(1.-2.*abs(a)))
    knots=[-.50,-.43,-.23,0.,.23,.43,.50]
    for i,(a,b) in enumerate(zip(knots,knots[1:])):
        for j,(q,r) in enumerate(zip([0.,.49,.81,.973],[.49,.81,.973,1.])):
            p=[pt(a,q),pt(a,r),pt(b,r),pt(b,q)]
            key="gold" if i in (0,5) or j==3 else "team"
            k.panel(p,key)
            k.panel(p[::-1],key)
    k.beam(pt(-.69,0),pt(.69,0),.039,.042,"gold")


def roof(k,point,stations,ribs,lip,*,trim="cut",material="slate"):
    """Clockwise or counter-clockwise plan is accepted; first edge follows eaves."""
    for u,v in zip(stations,stations[1:]):
        for a,b in zip(ribs,ribs[1:]):
            p=[V(point(u,a)),V(point(v,a)),V(point(v,b)),V(point(u,b))]
            if (p[1]-p[0]).cross(p[2]-p[0]).z<0:
                p.reverse()
            k.panel(p,material)
            k.panel([q-Z*lip for q in p[::-1]],"tar")
        c,d=point(u,0.),point(v,0.)
        k.beam(c,d,.097,.067,"gold" if trim=="gold" else "clay")
    for end in (ribs[0],ribs[-1]):
        rail=[V(point(u,end)) for u in stations]
        tangent=(rail[-1]-rail[0]).normalized()
        axis=tangent.cross(Z)
        loft(k,[q-Z*.51*lip for q in rail],axis,lip*1.32,.067,"oak")
        loft(k,rail,axis,lip*.47,.071,trim)
    for end in (stations[0],stations[-1]):
        cut=[V(point(end,v)) for v in ribs]
        axis=(cut[-1]-cut[0]).normalized().cross(Z)
        loft(k,[q-Z*.5*lip for q in cut],axis,lip*1.32,.069,"oak")
        loft(k,cut,axis,lip*.47,.072,trim)
