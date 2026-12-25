"""The returning sun. A gilded calendar, feather cheek pieces and mosaic screens."""
from math import sin,cos,tau
from gauge import jewel,fillet,board,point
from wonder_horizon_carvings import _quill


def sun(k):
    # Each radial tooth has two narrow returns. A flat segment at the base
    # allows the brass wheel to pass behind the eagle and its supports.
    f=point((0,1.504,7.624),(0,-1))
    for i in range(32):
        a=tau*i/32
        for radius,mat in ((.873,'gold'),(1.018,'quill')):
            b=tau*(i+1)/32
            fillet(k,[f(radius*cos(t),radius*sin(t),.012) for t in (a,b)],.024,mat,5)
        jewel(k,f,.937*cos(a),.937*sin(a),.016,.039,.046,'turquoise' if i%2 else 'amber')
        height=1.433 if i%4==0 else 1.308 if i%2==0 else 1.218
        if i in (8,21,22,23,24,25,26,27):
            continue
        def node(r,w,d):
            return f(r*cos(a)-w*sin(a),r*sin(a)+w*cos(a),d)
        for s,material in ((-1,'gold'),(1,'amber')):
            path=[node(1.016,0,-.017),node(1.064,s*.081,-.089),
                  node(height,s*.017,-.062),node(height-.007,0,-.042)]
            k.sheet(path[::s],material)
            k.sheet([path[1],node(1.049,0,-.177),node(height,0,-.099),path[2]],'bronze')
    for s in (-1,1):
        # Separated breast gorget feathers, cut from translucent greenstone.
        for j in range(6):
            t=j/5
            _quill(k,s,(.105+.109*t,.646,7.191-.271*t),(.315+.393*t,.346,7.21-.314*t),
                   (.526+.496*t,.683+.143*t,7.038-.748*t),.088,.066,('quill','gold','quill'))
        for j in range(7):
            t=j/6
            _quill(k,s,(1.179+.474*t,1.206,7.378-.198*t),
                   (1.546+.549*t,.942,7.638-.424*t),(2.028+.684*t,1.39-.561*t,7.934-1.314*t),
                   .118,.097,('quill','turquoise','gold'))


def glyph(k,f,scale):
    def tile(x,y,w,h,d,mat):
        board(k,f,x*scale,y*scale,d*scale,w*scale,h*scale,.047*scale,mat)
    # Alternating step and hook. Real side walls separate the obsidian ground
    # from the tips of the polished tiles; the bands wrap round the corners.
    board(k,f,0,0,-.074,.914*scale,.387*scale,.148+.06*scale,'obsidian')
    tile(-.272,-.116,.307,.071,.039,'chalk')
    tile(-.153,-.046,.074,.184,.039,'chalk')
    tile(-.017,.033,.339,.064,.039,'chalk')
    tile(.136,.081,.062,.154,.039,'chalk')
    tile(.26,.118,.276,.068,.039,'chalk')
    for s in (-1,1):
        jewel(k,f,s*.301*scale,-s*.036*scale,.031*scale,.071*scale,.081*scale,'turquoise',6)


def face(k,f):
    for s in (-1,1):
        board(k,f,s*.13,0,-.07,.216,.543,.218,'quarry')
        board(k,f,s*.134,.073,.016,.244,.118,.134,'quill')
        jewel(k,f,s*.132,.047,.081,.07,.074,'gold',8)
        jewel(k,f,s*.132,.049,.114,.039,.037,'obsidian',8)
        k.beam(f(s*.224,.162,.06),f(s*.025,.123,.071),.061,.083,'fossil')
        board(k,f,s*.081,-.16,.078,.06,.161,.086,'porcelain')
    jewel(k,f,0,-.016,.084,.114,.158,'turquoise',6)
    board(k,f,0,-.116,.078,.362,.063,.082,'clay')


def carve(k):
    sun(k)
    for s in (-1,1):
        for j in range(7):
            f=point((s*3.054,-1.878+.708*j,1.009),(s,0))
            glyph(k,f,.683)
        for j in range(5):
            f=point((s*2.695,-1.407+.953*j,2.61),(s,0))
            # Bronze torch sockets along the low gallery, above the stair piers.
            x,y,h=f(0,.344,.189)
            k.drum((x,y,h-.092),.096,.091,.318,8,'quill')
            k.drum((x,y,h+.174),.109,.164,.096,8,'gold')
            k.dome((x,y,h+.248),.154,.151,8,'amber',3)
        for v in (.833,1.195,1.557):
            face(k,point((s*1.728,v,4.987),(s,0)))
        for j in range(4):
            face(k,point((s*(1.179+.428*j),-2.713,1.041),(0,-1)))
        # Narrow obsidian-and-gilt teeth set down the outer stair cheeks.
        for start,end,bottom,top,n in [(-3.03,-1.492,.493,2.162,11),
                                        (-1.217,.233,2.162,4.218,12)]:
            for j in range(1,n):
                l=j/n
                y=start+(end-start)*l
                z=bottom+(top-bottom)*l+.136
                k.drum((s*1.062,y,z-.154),.071,.062,.194,6,'copper')
                k.drum((s*1.062,y,z+.029),.063,.034,.051,6,'gold')
    for j in range(9):
        glyph(k,point(((j-4)*.609,3.064,1.026),(0,1)),.621)
