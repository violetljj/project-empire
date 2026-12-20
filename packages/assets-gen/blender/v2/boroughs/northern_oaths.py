"""Frostwolf assembly grounds. The feast and the memorial share a hearth,
a bossed shield and an eight-facet hewn granite vocabulary."""
from math import cos, sin, tau


def slab(k, at, width, depth, height, material, angle=0., chip=.11):
    """An unequal loss on each corner; set the bevel below the bearing."""
    x,y,z=at
    c,s=cos(angle),sin(angle)
    d=min(width,depth)*chip
    u,v=width*.5,depth*.5
    key=x*13.+y*29.+z*37.
    a,b,f,g=[d*(.94+.43*sin(key+i*1.57)) for i in range(4)]
    rim=[(-u,-v+a),(-u+a,-v),(u-b,-v),(u,-v+b),
         (u,v-f),(u-f,v),(-u+g,v),(-u,v-g)]
    lip=min(height*.32,d*.48)

    def ring(h,wear):
        return [(x+c*p*(1.-wear/u)-s*q*(1.-wear/v),
                 y+s*p*(1.-wear/u)+c*q*(1.-wear/v),
                 z+h+(lip*.33*sin(key+i*3.8) if not wear else 0.))
                for i,(p,q) in enumerate(rim)]
    low=ring(0.,.28*lip)
    body=ring(height-lip,0.)
    top=ring(height,lip*.81)
    k.panel(low[::-1],material)
    k.join(low,body,material)
    k.join(body,top,material)
    k.panel(top,material)


def shield(k, at, radius, angle=0., paint='team', lean=0.):
    """Carved linden, hide-covered and bossed. Angle zero faces south."""
    x,y,z=at
    c,s=cos(angle),sin(angle)

    def ring(r,offset):
        points=[]
        for i in range(12):
            t=i*tau/12
            u,v=radius*r*cos(t),radius*r*sin(t)
            d=offset*radius-lean*v
            points.append((x+c*u+s*d,y+s*u-c*d,z+v))
        return points
    last=ring(.96,-.13)
    k.panel(last[::-1],'tar')
    for r,h,m in [(1.,.07,'tar'),(.91,.139,'cut'),(.78,.136,'iron'),
                  (.31,.183,paint),(.234,.271,'iron'),(.116,.336,'iron')]:
        points=ring(r,h)
        k.join(last,points,m)
        last=points
    k.panel(last,'gold')


def hearth(k, at, size):
    """A low ember bed and curled tongues of fire, not a pile of cones."""
    x,y,z=at
    k.drum((x,y,z),size*.76,size*.91,size*.23,9,'soot')
    for j in range(4):
        t=j*2.4
        glow,heat=('spice','amber') if j else ('amber','fossil')
        lift=(1.04,.61,.88,.68)[j]

        def rim(h, r, bend):
            return [(x+size*((bend+.157*j)*cos(t)+r*cos(a*tau/5)),
                     y+size*(.164*j*sin(t)+.071*h+r*sin(a*tau/5)),
                     z+size*(.174+h*lift)) for a in range(5)]
        a=rim(0.,.32,0.)
        b=rim(.39,.281,.112)
        c=rim(.72,.106,-.062)
        k.join(a,b,glow)
        k.join(b,c,heat)
        tip=rim(1.02,0.,.135)[0]
        for i,p in enumerate(c):
            k.panel((c[i-1],p,tip),heat)


def build(k, style, role):
    if style!='nordic_viking':
        raise ValueError(style)
    if role=='mead_hall':
        from northern_oaths_hall import hall
        hall(k)
    elif role=='runestone_circle':
        from northern_oaths_circle import memorial
        memorial(k)
    else:
        raise ValueError(role)
