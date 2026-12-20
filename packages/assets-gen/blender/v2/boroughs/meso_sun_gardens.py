"""Planting in pots, in the sunken beds and around the water channels.

Folded leaves follow the sun and spill over the edge of a ledge. Keep the
same opaque atlas as the stonework and a clean, quiet centre to each roof.
"""
from math import cos, sin, tau


def tuft(k,x,y,z,r,flower=''):
    phase = 2.069*x+3.747*y
    for i in range(13):
        a = 2.4*i+phase
        u,v = cos(a)*r,sin(a)*r
        h = .47+.061*i
        reach = .903-.031*i
        root = (x+.081*u,y+.081*v,z)
        rib = (x+.482*u,y+.482*v,z+r*h*.837)
        tip = (x+reach*u,y+reach*v,z+r*(h-.282+.165*sin(7*i)))
        for s in (-1,1):
            edge = (x+.363*u+.151*v*s,y+.363*v-.151*u*s,z+r*.612*h)
            k.sheet([root,rib,edge],'leaf' if s<0 else 'sage')
            k.sheet([rib,tip,edge], 'turf' if (i+s)%3 else 'leaf')
    if not flower:
        return
    for j in range(3):
        a = phase+tau*j/3
        dx,dy = .447*r*cos(a),.447*r*sin(a)
        p = (x+dx,y+dy,z+r*(1.048+.227*cos(a)))
        k.beam((x,y,z),p,.054*r,.053*r,'leaf')
        q = [(p[0]+s*.141*r,p[1]+t*.139*r,p[2]+(.158+.082*cos(j+3*i))*r)
             for i,(s,t) in enumerate(((-1,-1),(1,-1),(1,1),(-1,1)))]
        for i in range(4):
            k.sheet([q[i-1],q[i],p],flower if i%3 else 'straw')


def cascade(k,x,y,z,r,normal=(0,-1)):
    """Three uneven trails of heart-shaped leaves descend over a coping."""
    dx,dy = normal
    along = -dy,dx

    def point(u,d,t):
        return (x+r*(dx*d+along[0]*u),y+r*(dy*d+along[1]*u),z+r*t)

    for j in (-1,0,1):
        start = point(.153*j,-.489,.008)
        steps = (3,6,4)[j+1]
        for n in range(steps):
            u = j*.325+.165*sin(2*n+7*j)
            d = .058+.123*cos(n*1.6+j)
            t = .159-.39*n
            end = point(u,d,t)
            k.beam(start,end,.049*r,.041*r,'leaf')
            start = end
            for s in (-1,1):
                length = .476-.036*n
                a = u+length*s
                m = point(u+.76*length*s,d+.226,t-.212)
                tip = point(a,d+.361,t-.52+.115*sin(2*n+j))
                left = point(u+.076*s,d+.256,t-.26)
                right = point(a+.182*s,d+.167,t-.134)
                k.sheet([end,left,tip,m],'leaf' if n%2 else 'sage')
                k.sheet([end,m,tip,right],'turf' if (s+j+n)%3 else 'leaf')
