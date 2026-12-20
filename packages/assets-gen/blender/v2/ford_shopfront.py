"""Recessed shutters and shop fittings. The arcade keeps the whole walkway;
the upper front (1.68 m and up) belongs to the moving street hangings."""
from math import sin, pi
from ford_granary_goods import lathe, sack


def awning(k, dyes, lift=0.):
    # A fixed batten under the arch and a loose laced edge on short brackets.
    # Reverse the underside, but not the cloth valance facing the street.
    for s in (-1, 1):
        k.beam((s*.568,-.37,1.06),(s*.568,-.933,1.292+s*lift),.05,.049,'cut')
    k.beam((-.606,-.942,1.297-lift),(.606,-.942,1.297+lift),.057,.052,'oak')
    for i, mat in enumerate(dyes):
        def pt(t, f):
            u=(t+i)/len(dyes)
            h=1.498-.158*f-.069*sin(pi*f)+.024*sin(pi*t)+lift*(u*2-1)*f
            return ((u-.5)*1.217,-.282-.68*f,h)
        for a,b in ((0.,.5),(.5,1.)):
            for u,v in ((0.,.5),(.5,1.)):
                panel=[pt(a,v),pt(b,v),pt(b,u),pt(a,u)]
                k.panel(panel,mat)
                k.panel([(x,y,z-.009) for x,y,z in panel[::-1]],'tar')
            lip=[pt(a,1.),pt(b,1.)]
            hem=[(x,y-.019,z-(.169 if t==.5 else .087)) for (x,y,z),t in zip(lip,(a,b))]
            k.panel(hem+lip[::-1],mat)
            k.panel([(x,y-.003,z-.023) for x,y,z in hem]+hem[::-1],'honey')


def meal(k):
    # The miller measures flour from an open cask. A hinged plank shutter,
    # not a second fabric awning, sits over the sacks.
    lathe(k,-.326,-.644,.54,[(0,.208,None),(.083,.217,'oak'),(.12,.222,'tar'),
          (.37,.218,'cut'),(.415,.212,'tar'),(.461,.199,'oak'),
          (.518,.118,'linen'),(.541,.049,'linen')],8)
    sack(k,.087,-.423,.54,.218,.684,'reed')
    sack(k,.347,-.732,.54,.176,.561)
    k.box((0,-.556,1.432),(1.152,.726,.077),'cut')
    k.box((0,-.918,1.429),(1.19,.081,.107),'oxblood')
    for s in (-1,1):
        k.beam((s*.539,-.302,.982),(s*.539,-.867,1.414),.069,.055,'oak')
    k.box((-.253,-.89,.363),(.521,.112,.32),'bluecloth')
    k.box((-.253,-.952,.258),(.52,.018,.04),'linen')


def balance(k):
    # Fine brass balance set forward in front of the packing case.
    k.box((.295,-.365,.776),(.467,.431,.473),'cut')
    for s in (-1,1):
        k.box((.295,-.379,.776+s*.167),(.486,.476,.055),'tar')
    sack(k,-.315,-.374,.54,.206,.564,'reed')
    k.box((0,-.654,1.064),(.073,.071,1.069),'oak')
    k.box((0,-.697,1.542),(.135,.174,.103),'gold')
    k.beam((-.501,-.77,1.26),(.501,-.77,1.411),.044,.046,'honey')
    k.beam((0,-.77,1.342),(0,-.77,1.54),.033,.037,'tar')
    for s in (-1,1):
        x=.374*s
        h=.824+.056*s
        lathe(k,x,-.77,h,[(0,.082,None),(.089,.187,'gold'),(.108,.187,'honey')],8)
        for dx,dy in ((-.16,-.084),(.16,-.084),(0,.178)):
            k.beam((x+dx,-.77+dy,h+.1),(x,-.77,h+.509),.018,.018,'gold')
    # A brass-bound counting chest.
    for s in (-1,1):
        k.box((s*.47,-.877,.317),(.067,.074,.375),'tar')
    k.box((0,-.875,.397),(.17,.064,.17),'gold')
