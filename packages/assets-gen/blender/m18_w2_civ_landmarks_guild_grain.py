"""Raised stave bins, reed caps, receiving shed and a working sack hoist."""
from math import cos, pi, sin, tau

from royal_masonry import crest_banner, spun


PAINT = {
    'binheart': ('895b37', 'wood'), 'binlight': ('a57146', 'wood'),
    'binsmoke': ('65452f', 'wood'), 'binend': ('bd9364', 'endgrain'),
    'loftslate': ('74675c', 'shingle'), 'loftpale': ('857567', 'shingle'),
    'reedsun': ('e9b96c', 'thatch'), 'reedold': ('bf8b49', 'thatch'),
    'reedcut': ('d9a758', 'thatch'), 'reedgold': ('e8c68b', 'thatch'),
    'grainband': ('ae8d59', 'gilt_bronze'), 'grainbolt': ('57483b', 'cast_iron'),
    'mealbag': ('c6a87a', 'cloth'), 'bagshade': ('a18c68', 'cloth'),
    'bagcord': ('a4814f', 'rope'), 'grainpier': ('ac9f89', 'granite'),
}


def sack(g, x, y, z, r, h, turn):
    profile = ((0, .68), (.085, .95), (.32, 1.03), (.57, .94), (.79, .65),
               (.90, .27), (.95, .19), (1, .39))
    n = 16
    rings = []
    for t, radius in profile:
        level = []
        for j in range(n):
            a = tau*j/n
            bulge = radius * r * (1+.06*sin(3*a+turn)+.04*cos(5*a+4*t))
            level.append((x+bulge*cos(a)+r*.11*t, y+bulge*.89*sin(a),
                          z+h*t+.012*r*cos(3*a+turn)))
        rings.append(level)
    g.rings(rings, 'mealbag' if turn < 4 else 'bagshade')
    spun(g,x+r*.10,y,[(z+h*.908,r*.255),(z+h*.927,r*.26),(z+h*.94,r*.23)],
         12,['bagcord','bagcord'])
    for j in range(2):
        g.stick((x+r*.12,y-r*.22,z+h*.92),(x+r*(.17+.1*j),y-r*.57,z+h*(.79-.06*j)),
                .009,'bagcord',.006,n=5)


def thatch_cap(g,x,y,eave,rise,r):
    # The lowest wrap is clipped long, the crown is tight around a ventilating lantern.
    def pt(t,a,lift):
        radius = r*(1.11-.98*t+.040*sin(pi*t)) + lift
        return (x+radius*cos(a), y+radius*sin(a), eave+rise*t+lift*.5)
    spun(g,x,y,[(eave-.035,r*1.07),(eave+.004,r*1.11),
                (eave+rise*.52,r*.63),(eave+rise,r*.13)],32,
         ['reedold','reedold','reedcut'])
    for course in range(7):
        low,high=course/7,(course+1)/7
        n=round((49 if r>.36 else 41)*(1-.82*low))
        for j in range(n):
            middle=tau*(j+.37*(course%2))/n
            half=pi*1.025/n
            toe=low-.016-.012*(1+sin(j*2.83+course))
            left,mid,right=middle-half,middle,middle+half
            upper=[pt(high+.005,a,.006) for a in (left,mid,right)]
            lower=[pt(toe-.012*(k==1),a,lift) for k,(a,lift) in enumerate(
                ((left,.020),(mid,.031),(right,.020)))]
            under=[(a,b,c-.013) for a,b,c in lower]
            reed=('reedold','reedsun','reedcut','reedcut','reedgold')[(j*13+course*3)%5]
            g.solid(upper+lower+under,[(0,3,4,1),(1,4,5,2),(3,6,7,4),(4,7,8,5)],reed)
            # Relief follows the length of the reeds. Frayed blades project past the cut lip.
            for strand in range(2):
                a=left+half*(strand+.6)*.84
                q=a+.065*half*sin(j+strand)
                tip=toe-.012-.019*(1+cos(j*5+strand*2))
                root=high-.016-.035*((j+strand)%3)
                crown=.022+.007*sin(pi*(a-left)/(2*half))
                spine=[pt(root,a,.009),pt((toe+root)/2,q,crown),
                       pt(tip,q+.035*half,crown-.002)]
                verts=[p for k,(p0,t) in enumerate(zip(spine,(root,(toe+root)/2,tip)))
                       for p in (pt(t,(a if k==0 else q)-.06*half,(.008,crown-.002,crown-.004)[k]),
                                 p0,
                                 pt(t,(a if k==0 else q)+.06*half,(.008,crown-.002,crown-.004)[k]))]
                g.solid(verts,[(0,3,4,1),(1,4,5,2),(3,6,7,4),(4,7,8,5)],
                        'reedgold' if (j+strand)%5==0 else reed)
    for j in range(8):
        a=tau*j/8
        for i in range(4):
            start,end=pt(i/4+.008,a,.038),pt((i+1)/4,a,.029)
            g.stick(start,end,.019,'binend',.013,n=7)
    top=eave+rise
    g.bevel_box(x,y,top-.015,r*.30,r*.30,.035,'binsmoke',.006)
    g.box(x,y,top+.015,r*.21,r*.21,.096,'binsmoke')
    for side in (-1,1):
        for k in range(3):
            g.box(x,y+side*r*.115,top+.026+.026*k,r*.21,.012,.012,'binlight')
            g.box(x+side*r*.115,y,top+.026+.026*k,.012,r*.21,.012,'binlight')
    g.pillar(x,y,top+.111,r*.24,.011,r*.137,'binheart',4,pi/4)
    g.pillar(x,y,top+.111+r*.137,.012,.006,.028,'grainband',8)


def bin_body(g,x,y,r,bottom,eave):
    sides=24
    def pt(a,rr,z):
        return (x+rr*cos(a),y+rr*sin(a),z)
    spun(g,x,y,[(bottom-.17,.27*r),(bottom-.01,r*.97),(eave,r*.97)],
         sides,['binsmoke','binsmoke'])
    for j in range(sides):
        a,b=tau*(j+.018)/sides,tau*(j+.982)/sides
        points=[pt(t,rr,z) for t in (a,b) for rr,z in
                ((r*.967,bottom),(r,bottom+.018),(r,eave-.012),(r*.967,eave))]
        g.solid(points,[(0,4,5,1),(1,5,6,2),(2,6,7,3),(0,1,2,3),(4,7,6,5)],
                ('binheart','binlight','binheart','binheart','binsmoke')[j%5])
        if j%2==0:
            xx,yy,_=pt((a+b)/2,r*.97,eave)
            g.bevel_box(xx,yy,eave-.063,.051,.05,.073,'binheart',.007)
    for t in (.045,.34,.67,.98):
        z=bottom+(eave-bottom)*t
        spun(g,x,y,[(z-.017,r+.003),(z-.013,r+.011),(z+.014,r+.011),
                    (z+.018,r+.003)],sides,['grainband','grainband','grainband'])
        for j in range(sides):
            a=tau*(j+.5)/sides
            g.stick(pt(a,r+.010,z),pt(a,r+.017,z),.017,'grainbolt',.012,n=7)
    for sx in (-1,1):
        for sy in (-1,1):
            xx,yy=x+sx*r*.63,y+sy*r*.63
            for k in range(2):
                g.bevel_box(xx,yy,k*.068,.15-.014*k,.146-.012*k,.068,'grainpier',.009)
            g.bevel_box(xx,yy,.136,.087,.092,bottom-.12,'binheart',.009)
            g.stick((xx,yy,bottom-.31),(x+sx*.10,yy,bottom-.017),.056,'binlight')
            g.stick((xx,yy,bottom-.38),(xx,y+sy*.07,bottom-.042),.054,'binlight')
    thatch_cap(g,x,y,eave,r*1.23,r)


def receiving_deck(g):
    deck=.249
    for i in range(17):
        x=-.779+i*.096
        g.bevel_box(x,-.401,deck,.095,.821,.042,'binlight' if i%4==0 else 'binheart',.003)
    for x in (-.77,.0,.75):
        for y in (-.763,-.064):
            g.bevel_box(x,y,0,.117,.129,.085,'grainpier',.011)
            g.bevel_box(x,y,.077,.076,.077,.204,'binsmoke',.005)
            g.stick((x,y,.109),(x+(.167 if x<.7 else -.167),y,.248),.042,'binheart')
    for y in (-.769,-.056):
        g.bevel_box(0,y,.213,1.64,.075,.073,'binsmoke',.006)
    for j in range(3):
        g.bevel_box(.14,-.942+.063*j,.057*j+.020,.38,.085,.049,'binlight',.006)
    for s in (-1,1):
        xx=.14+s*.186
        g.stick((xx,-.978,.022),(xx,-.748,.283),.035,'binheart')
    for x in (-.767,-.06,.622):
        g.bevel_box(x,-.648,.282,.052,.058,.511,'binheart',.005)
        g.stick((x,-.648,.637),(x+(.119 if x<0 else -.119),-.648,.794),.032,'binlight')
        g.stick((x,-.675,.792),(x,-.088,1.005),.046,'binsmoke')
    for y,z in ((-.682,.779),(-.084,.996)):
        g.bevel_box(-.071,y,z,1.53,.066,.045,'binheart',.005)
    # Individual slate shakes overlap above the open loading bay.
    def canopy(x,y,lift):
        return (x,y,.803+(y+.710)*.348+lift)
    for row in range(8):
        ya=-.726+row*.079
        cuts=[-.846]+[i*.094-.846+.047*(row%2) for i in range(17)
                      if -.846<i*.094-.846+.047*(row%2)<.702]+[.702]
        for col,(a,b) in enumerate(zip(cuts,cuts[1:])):
            top=[canopy(u,v,.006 if k<2 else .015) for k,(u,v) in enumerate(
                 ((a+.001,ya+.090),(b-.001,ya+.090),(b-.002,ya),((a+b)/2,ya-.005),(a+.001,ya)))]
            g.solid(top+[tuple((x,y,z-.012)) for x,y,z in top[2:]],[(0,4,3,2,1),(2,3,6,5),(3,4,7,6)],
                    ('loftslate','loftpale','loftslate','loftslate')[(col+row*7)%4])
    for i,(x,y,r,h) in enumerate(((-.58,-.43,.115,.213),(-.38,-.46,.127,.249),
              (-.16,-.39,.124,.222),(.08,-.40,.126,.219),(.28,-.40,.131,.232),
              (.43,-.26,.109,.211),(-.50,-.18,.115,.192),(-.27,-.16,.13,.241))):
        sack(g,x,y,.292,r,h,i)


def granary(g):
    bin_body(g,-.365,.258,.439,.958,1.94)
    bin_body(g,.436,.197,.349,.933,1.53)
    receiving_deck(g)
    # Front-left jib and a suspended sack, visible through the open shed profile.
    x,y=-.717,-.738
    g.bevel_box(x,y,.284,.075,.082,.850,'binsmoke',.006)
    g.stick((x-.247,y,1.144),(x+.134,y,1.144),.071,'binheart')
    g.stick((x,y,.925),(x-.184,y,1.137),.046,'binlight')
    for xx in (x-.22,x+.023):
        for k in (-1,1):
            g.stick((xx+k*.009,y-.041,1.121),(xx+k*.009,y+.041,1.121),.017,'bagcord',n=6)
    hook=x-.211
    g.stick((hook,y,1.13),(hook,y,1.035),.012,'bagcord',n=6)
    g.stick((hook,y-.023,1.017),(hook,y+.022,1.017),.068,'grainband',n=16)
    g.stick((hook,y,1.015),(hook,y,.750),.011,'bagcord',n=7)
    sack(g,hook-.008,y,.586,.073,.166,1)
    # The rear ladder runs past the low shed to the small bin's hatch.
    for xx in (.582,.762):
        g.stick((xx,-.677,.286),(xx,-.094,1.195),.031,'binheart')
    for k in range(10):
        t=(k+.5)/10
        yy=-.677+.583*t
        g.stick((.582,yy,.286+.909*t),(.762,yy,.286+.909*t),.021,'binlight',n=7)
    g.stick((.789,-.59,.292),(.789,-.59,1.138),.026,'binheart',n=9)
    crest_banner(g,.791,-.606,1.066,.169,.354)
