"""The keel hall: rows of split shakes and carved gold mastheads."""
from math import cos, sin, pi, tau
from gauge import fillet, lathe, point, jewel, board


def shakes(k,x,y,z,length,span,rise,lift,cols,rows,north=False):
    def node(u,t):
        a=abs(t)
        h=z+rise*(1-a)*(1-.31*a)+lift*u*u*(1-.551*a)
        u,v=length*.5*u*(.87+.13*a),span*.5*t*(1-.049*u*u)
        return (x-v,y+u,h) if north else (x+u,y+v,h)
    def bed(u,t,h):
        # Place the courses on the cut flats of marvel_north.ridge.
        a=min(3,int((u+1)*2))*.5-1
        b=min(2,int(abs(t)*3))/3
        r=1 if t>=0 else -1
        f=(u-a)*2
        g=(abs(t)-b)*3
        panels=[]
        for v in (b*r,(b+1/3)*r):
            panels.append([l+f*(q-l) for l,q in zip(node(a,v),node(a+.5,v))])
        X,Y,H=[l+g*(q-l) for l,q in zip(*panels)]
        return X,Y,H+h
    for s in (-1,1):
        for j in range(rows):
            def at(u,d,h):
                return bed(u, s*(j+d)/rows,h)
            # Stagger the joints; the tapered drip turns back under the next row.
            for i in range(cols+j%2):
                a=max(-.974,-.977+(i-.5*(j%2))*1.954/cols)
                b=min(.974,-.977+(i+1-.5*(j%2))*1.954/cols)
                mat='slate' if (i*37+j*41)%7==3 or cols==20 else 'coal'
                if (i*13+j*17)%19==11:
                    mat='moss_tile'
                path=[at(a,0.,.014),at(b,0.,.014),at(b,.883,.047),
                      at(b-.009,.973,.048),at(a+.009,.973,.048),at(a,.883,.047)]
                k.panel(path[::s],mat)
                for l,q in zip(path[2:5],path[3:]):
                    k.panel([l,(*l[:2],l[2]-.048),(*q[:2],q[2]-.048),q][::s], 'tar')
            # A narrow ridge runs with the slope rather than the horizontal grain.
        for i in (-.51,.51):
            fillet(k,[bed(i,s*j/6,.062) for j in range(7)],.048,'knot')
    for s in (-1,1):
        # Rails sweeping over the existing dragon collar.
        for a in (-1,1):
            p=[node(s,.985*a*j/3) for j in range(4)]
            dx,dy=(0,s) if north else (s,0)
            chain=[(u+dx*.063,v+dy*.063,h+.014) for u,v,h in p]
            fillet(k,chain,.031,'gold',5)
            for u,v,h in chain[1:]:
                f=point((u,v,h),(dx,dy))
                jewel(k,f,0,0,.009,.053,.071,'bronze')
        X,Y,H=node(s,.0)
        dx,dy=(0,s) if north else (s,0)
        f=point((X,Y,H),(dx,dy))
        # Round, chased screen beneath the apex.
        radius=rise*.189
        offset=-rise*.558
        board(k,f,0,offset,-.013,radius*1.36,radius*1.38,.24,'tar')
        jewel(k,f,0,offset,.106,radius,radius,'knot',14)
        jewel(k,f,0,offset,.106+radius*.478,radius*.29,radius*.29,'gold',10)
        fillet(k,[f(radius*cos(i*pi/12),offset+radius*sin(i*pi/12),.119) for i in range(25)],.019,'bronze',5)


def torches(k):
    for s in (-1,1):
        x=s*1.397
        y=-2.327
        lathe(k,x,y,[(.041,.178,'sill'),(.298,.161,'granite'),(.352,.196,'quarry'),
                     (.427,.089,'iron'),(1.52,.064,'knot'),(1.586,.109,'gold'),
                     (1.658,.176,'bronze'),(1.683,.166,'iron'),(1.963,.134,'amber'),
                     (1.994,.184,'iron'),(2.128,.029,'bronze')],8)
        for j in range(8):
            a=tau*j/8
            k.beam((x+.149*cos(a),y+.149*sin(a),1.66),
                   (x+.122*cos(a),y+.122*sin(a),2.032),.024,.023,'iron')


def carve(k):
    shakes(k,0,1.056,2.998,5.876,4.058,1.279,.288,26,9)
    shakes(k,0,1.056,4.87,4.524,3.232,.861,.243,20,7)
    shakes(k,0,1.056,6.17,2.692,2.651,1.093,.169,14,6,True)
    shakes(k,0,-.417,3.182,2.312,2.767,1.072,.169,12,6,True)
    torches(k)
    for s in (-1,1):
        for j in range(4):
            f=point((s*1.621,1.056+(j-1.5)*.507,4.342),(s,0))
            board(k,f,0,0,0,.311,.538,.047,'knot')
            jewel(k,f,0,.047,.033,.087,.129,'gold')
        for j in range(4):
            y=-2.696+j*.758
            lathe(k,s*3.04,y,[(.881,.062,'bronze'),(1.372,.068,'knot'),
                               (1.519,.047,'knot'),(1.676,.067,'gold'),(1.811,.078,'oak')],7)
        for j in range(10):
            a=j/10
            x=s*1.124
            y=-3.296+a*2.19
            z=.63+1.442*a
            k.beam((x,y,z-.14),(x,y,z+.224),.067,.074,'knot')
            jewel(k,point((x+s*.069,y,z+.197),(s,0)),0,0,.012,.034,.042,'gold')
