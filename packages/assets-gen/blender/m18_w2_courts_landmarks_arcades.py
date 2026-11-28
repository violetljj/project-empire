"""Arcade spandrels and ashlar facing for the age-up landmarks."""

from math import cos, pi, sin
from gen_guilds import panel


def street_arch(g,x,y,z,width,depth,spring,r,rise,top,tints):
    """Open passage through a solid arcade wall; the underside carries its own stone courses."""
    wall,light,shade=tints
    band=min(.085*r/.28,(width/2-r)*.68)
    for s in (-1,1):
        edge=(width/2-r)/2
        xx=x+s*(r+edge)
        g.box(xx,y+depth/2,z,2*edge,depth,top-z,wall)
        for zz,hh,tint in ((z,.047,shade),(spring-.045,.048,light)):
            g.box(xx,y+depth/2,zz,2*edge+.020,depth+.027,hh,tint)
    for i in range(8):
        a,b=pi*i/8,pi*(i+1)/8
        l,h=x+r*cos(a),x+r*cos(b)
        low,high=spring+rise*sin(a),spring+rise*sin(b)
        span=[(l,low),(h,high),(h,top),(l,top)]
        for yy,side in ((y,-1),(y+depth,1)):
            panel(g,[(u,yy,v) for u,v in span],(0,side,0),wall)
        points=[(x+(r+outer)*cos(t),spring+(rise+outer)*sin(t)) for t,outer in
                ((a+.006,0),(b-.006,0),(b-.006,band),(a+.006,band))]
        color=shade if i%3==0 else light
        for yy,side in ((y-.012,-1),(y+depth+.012,1)):
            panel(g,[(u,yy,v) for u,v in points],(0,side,0),color)
        panel(g,[(l,y-.012,low),(h,y-.012,high),(h,y+depth+.012,high),(l,y+depth+.012,low)],
              (-cos((a+b)/2),0,-sin((a+b)/2)),color)


def painted_courses(g,x,y,z,w,h,tones,rows=5):
    """Individual external stones break up broad walls without concealing the mortar bed."""
    for row in range(rows):
        count=max(2,round(w/.18))
        cuts=sorted({0,1}|{(i+.48*(row%2))/count for i in range(count+1) if 0<(i+.48*(row%2))/count<1})
        for col,(a,b) in enumerate(zip(cuts,cuts[1:])):
            u=x+(a-.5)*w+.005; v=x+(b-.5)*w-.005
            low=z+row*h/rows+.006; top=z+(row+1)*h/rows-.006
            if v-u>.027:
                panel(g,[(u+.008,y,low),(v,y,low+.003),(v-.004,y,top),(u,y,top-.006)],
                      (0,-1,0),tones[(row*7+col*5+row*col)%len(tones)])
