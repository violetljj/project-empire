"""The dyers' landing. Origin at high water; +Y uphill and -Y downstream
across the bank. The cloth and spars leave the access ramp open to daylight.
"""
from math import sin, cos, pi

from ford_river_kit import cask, rope, sheaf
from ford_river_dock import barge, coil


def sail(k):
    # Sloping sun cover on unequal staves, stitched from old sailcloth.
    for x in (-1.401, -.252):
        for y, z in ((-.861, 1.083), (-.138, 1.369)):
            k.beam((x, y, .057), (x, y, z+.042), .061, .064, 'oak')
            k.box((x, y, z-.065), (.078, .082, .056), 'reed')
            k.beam((x, y, z-.348), (x, y+(.236 if y<-.5 else -.236),
                    z+(.04 if y<-.5 else -.137)), .051, .045, 'cut')
        k.beam((x,-.925,1.048),(x,-.084,1.385),.052,.051,'oak')
    for y,z in ((-.861,1.082),(-.138,1.37)):
        k.beam((-1.479,y,z),(-.18,y,z),.057,.068,'cut')

    def seam(i,t):
        u=i/12
        x=-1.55+1.453*u
        return (x, -.047-.978*t, 1.458-.374*t-.084*sin(t*pi)
                -.063*sin(u*pi)+.016*cos(i*pi))
    for i in range(12):
        mat='linen' if i in (1,10) else 'copper' if i in (3,4,7,8) else 'jade'
        for a,b in ((0,.32),(.32,.75),(.75,.957),(.957,1)):
            face=[seam(i,a),seam(i,b),seam(i+1,b),seam(i+1,a)]
            k.panel(face, mat if b!=1 else 'reed')
            k.panel(face[::-1],'oak')
        x,y,z=seam(i,1)
        u,v,w=seam(i+1,1)
        k.panel([(x,y,z),(x,y-.004,z-.061),((u+x)/2,y-.02,(z+w)/2-.107),
                 (u,v-.004,w-.061),(u,v,w)],mat)


def build(k):
    # Three sleepers and a stitched edge of sun-bleached boards.
    for y in (-.894,-.473,-.149):
        k.box((-.18,y,.132),(2.856,.083,.114),'tar')
    for i in range(19):
        x=-1.525+.148*i
        k.box((x,-.514,.209+.005*sin(6.8*i)),(.141,.952+.053*sin(i*4.6),.071),
              ('cut','oak','reed','cut','oak')[i%5])
    for i in range(6):
        x=.022+i*.148
        k.beam((x,-.338,.243),(x,.418+.032*cos(i*3),.256),.14,.063,'oak' if i%3 else 'cut')
    for x in (-1.522,-.226,1.117):
        for y in (-.926,-.128):
            h=.452+.069*cos(7*x+y)
            k.beam((x,y,0),(x,y,h),.119,.12,'tar',True)
            k.box((x,y,h-.065),(.132,.137,.051),'reed')
            k.box((x,y,h),(.124,.122,.029),'cut')
    sail(k)
    for x,y,z,dim in [(-.883,-.305,.244,1.03),(-1.184,-.618,.244,.83)]:
        cask(k,x,y,z,dim,'cut')
    sheaf(k,-.484,-.541,.238,.87,'linen')
    sheaf(k,-.783,-.698,.242,1.04,'straw')
    coil(k,.79,-.643,.242)
    # Leave a gap at the quay. Both ends are made fast, but the stern
    # swings slightly into the current and the oars lie loose inside.
    base=len(k.verts)
    k.mooring=base
    a,b=barge(k,.383,-1.47,2.638,-.114)
    def lift(q):
        x,y,z=q
        return x,y,(z+.355)*.816
    k.verts[base:]=[lift(p) for p in k.verts[base:]]
    rope(k,(-1.522,-.926,.369),lift(a),.094,'reed',5,.024)
    rope(k,(1.117,-.926,.337),lift(b),.091,'reed',5,.024)


def ferry(k):
    """Secondary barley lighter on a narrow landing. Bow, water line, ramp
    and clear envelope match the merchant dock; no new water reservation."""
    from ford_granary_goods import sack
    for i in range(7):
        x=-.062+i*.156
        k.beam((x,-.931,.169),(x,.439,.256),.145,.068,'cut' if i%3 else 'oak')
    for i in range(10):
        k.box((-.216-i*.147,-.751,.202+.006*sin(i)),(.141,.443,.059),'cut' if i%2 else 'oak')
    for y in (-.872,-.633):
        k.box((-.365,y,.144),(2.452,.073,.081),'tar')
    for x in (-1.522,-.184,.827):
        height=1.552 if x< -1 else .484
        k.beam((x,-.873,0),(x,-.873,height),.093,.094,'tar',True)
        for h in (.285,.338,height-.044):
            k.box((x,-.873,h),(.118,.118,.032),'reed')
    # Return hook for the net; keep both faces of the old cloth visible.
    k.beam((-1.578,-.873,1.408),(-.783,-.873,1.408),.046,.057,'cut')
    k.beam((-1.522,-.873,1.097),(-1.152,-.873,1.406),.056,.047,'oak')
    for i,mat in enumerate(('madder','linen','madder','madder')):
        x=-1.426+i*.136
        def edge(u,t):
            return x+u*.136,-.874+.068*t*cos(12*x+1.63*u),1.413-.544*t+.06*t*(u+i)
        face=[edge(0,1),edge(1,1),edge(1,0),edge(0,0)]
        k.panel(face,mat)
        k.panel(face[::-1],mat)
    for i in range(3):
        sack(k,-1.212+.337*i,-.696,.232,.147,.237+.062*i,'linen' if i==1 else 'reed')
    base=len(k.verts)
    k.mooring=base
    a,b=barge(k,.383,-1.47,2.638,-.114)
    def lift(p):
        x,y,z=p
        return x,y,(z+.355)*.816
    k.verts[base:]=[lift(p) for p in k.verts[base:]]
    rope(k,(-1.522,-.873,.45),lift(a),.077,'reed',6,.021)
    rope(k,(.827,-.873,.369),lift(b),.096,'reed',6,.024)
    # Hooped waxed canvas amidships; keep both ends open.
    def hoop(t,phi):
        x=-.204+.981*t
        v=.322*cos(phi)
        return (.383+.993*x+.114*v,-1.47-.114*x+.993*v,.189+(.51-.043*sin(t*pi))*sin(phi))
    for i in range(5):
        for j in range(8):
            a,b=pi*j/8,pi*(j+1)/8
            p=[hoop(i/5,a),hoop((i+1)/5,a),hoop((i+1)/5,b),hoop(i/5,b)]
            k.panel(p,'linen' if i in (1,3) else 'reed')
            k.panel(p[::-1],'oak')
            if i in (0,2,4):
                u=(i+.46)/5
                k.beam(hoop(u,a),hoop(u,b),.039,.04,'oxblood')
    for i in range(2):
        sheaf(k,-.352,-1.472+.229*i,.074,.66,'linen' if i else 'straw')
