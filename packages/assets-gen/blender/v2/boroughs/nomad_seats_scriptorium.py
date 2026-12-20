"""The abbey of the high pasture: an open bell lantern rises from a
many-lobed felt sanctuary. Worshippers can follow the rail of bronze wheels.
"""
from math import cos, sin, pi, tau
from nomad_rites import grass, sward
from nomad_seats_lash import chain, lamp, lathe, silk, stake

Y = .147
N = 48


def at(i,r,z):
    a = i*tau/N
    return r*sin(a), Y-r*cos(a), z


def stone_and_felt(k):
    lathe(k,(0,Y,.014),(0,0,1),
          [(0.,1.099),(.127,1.04),(.184,1.06),(.247,1.057),(.286,1.009)],
          ['sill','quarry','tar','cut'],24)
    profile = [(.881,.27),(.914,.411),(.921,.49),(.886,.602),(.894,1.04),
               (.887,1.161),(.889,1.224),(.898,1.296),(.903,1.439),(.872,1.618)]

    def pt(i,j):
        r,z = profile[j]
        if j in (5,6):
            z += .066*cos(i*pi/2)
        return at(i, r+.018*sin(pi*i/3+z), z+.009*sin(i*.91))
    for j,mat in enumerate(['tar','honey','indigo','felt','bluecloth','linen','indigo','honey','felt']):
        for i in range(4,N-4):
            k.panel([pt(i,j),pt(i+1,j),pt(i+1,j+1),pt(i,j+1)],mat)
    for i in range(6,N,6):
        # Oil-dark lashings against the light enclosure.
        for s in (-1,1):
            k.beam(at(i,.947,.291),at(i+s*2.58,.944,1.598),.034,.036,'tar')
        k.beam(at(i,.968,.362),at(i,.969,1.484),.047,.055,'cut')


def petals(k):
    # Eight high shoulders. Between each pair the embroidered lower binding
    # sinks deeply; above it the cloth pulls almost vertically to the throat.
    profile = [(.839,1.531), (1.107,1.429), (1.218,1.461), (1.241,1.599),
               (1.201,1.649), (1.114,1.683), (.997,1.753), (.811,1.854),
               (.653,2.006), (.482,2.221), (.364,2.504),(.339,2.572)]

    def pt(i,j):
        r,z = profile[j]
        t = cos(i*pi/3)
        lift = max(0.,1.-abs(j-3)/6)
        lobes = .133*t*lift+.031*cos(i*pi/6)*lift
        return at(i,r+.062*lift*t,z+lobes)

    for j,mat in enumerate(['tar','honey','indigo','gold','bluecloth','linen',
                            'felt','felt','linen','honey','bluecloth']):
        for i in range(N):
            k.panel([pt(i,j),pt(i+1,j),pt(i+1,j+1),pt(i,j+1)],mat)
    for i in range(0,N,6):
        chain(k,[pt(i,j) for j in range(3,12)],.022,'honey')
        k.beam(pt(i,0),pt(i,2),.086,.064,'oak',True)
        tip = at(i,1.36,1.897+.03*cos(i*pi/6))
        k.beam(pt(i,3),tip,.065,.051,'gold')
        x,y,z = tip
        k.drum((x,y,z-.213),.019,.023,.222,6,'cut')
        k.drum((x,y,z-.239),.046,.027,.081,7,'gold')
        k.drum((x,y,z-.362),.009,.041,.141,6,'wine')
        if i:
            stake(k,at(i,1.104,.201),pt(i,1),.06)
            k.beam(at(i,1.133,1.194),pt(i,3),.056,.062,'cut',True)
            x,y,_ = at(i,1.104,0.)
            k.drum((x,y,.016),.099,.086,.256,8,'quarry')


def bell(k):
    lathe(k,(0,Y,2.491),(0,0,1),
          [(0.,.36),(.078,.406),(.138,.406),(.174,.362)],['tar','gold','oak'])
    for i in range(3,48,6):
        stake(k,at(i,.33,2.603),at(i,.3,3.146),.038,'cut')
    lathe(k,(0,Y,2.744),(0,0,1),
          [(0.,.194),(.027,.206),(.086,.167),(.224,.13),(.269,.063),(.393,.038)],
          ['gold','bronze','bronze','gold','iron'],14)
    k.drum((0,Y,2.684),.041,.034,.087,6,'gold')
    lathe(k,(0,Y,3.087),(0,0,1),
          [(0.,.392),(.064,.401),(.137,.294),(.201,.173),(.359,.079),(.398,.091)],
          ['tar','honey','indigo','indigo','gold'],12)
    k.drum((0,Y,3.469),.08,0.,.236,8,'gold')


def vestibule(k):
    # The sanctuary remains open to the bell. A low lectern catches light
    # from the door, with a break in the curtain above the folio.
    k.box((0.,-.282,.911),(.893,.136,1.292),'shade')
    k.beam((-.451,-.559,1.463),(.451,-.559,1.463),.546,.119,'tar')
    for s in (-1,1):
        k.beam((s*.419,-.541,.283),(s*.419,-.541,1.472),.077,.433,'oak')
        stake(k,(s*.463,-.737,.247),(s*.458,-.726,1.564),.073)
        k.beam((s*.477,-.749,1.128),(s*.241,-.765,1.438),.076,.089,'cut',True)
        silk(k,s*.502,-.793,1.461,.287,.688)
        k.beam((s*.467,-.702,1.329),(s*.502,-.799,1.479),.05,.059,'cut')
        k.beam((s*.217,-.549,.281),(-s*.141,-.548,.582),.043,.05,'cut')
        k.beam((s*.222,-.574,.633),(0.,-.574,.588),.211,.044,'linen')
        k.drum((s*.506,-.887,.173),.103,.076,.467,7,'tar')
        k.drum((s*.506,-.887,.571),.102,.097,.087,7,'cut')
        lamp(k,s*.506,-.887,.642,.131)
    k.beam((-.614,-.718,1.457),(.614,-.718,1.457),.198,.126,'tar',True)
    k.beam((-.424,-.794,1.209),(.424,-.794,1.209),.054,.079,'gold',True)
    k.beam((-.233,-.567,.571),(.233,-.567,.571),.239,.05,'tar')
    for j in range(3):
        y,z = -1.248+.154*j,.117+.088*j
        k.beam((-.57,y,z-.053),(.57,y,z-.053),.169,.106,'quarry',True)
        for x,w,mat in [(0.,.41,'indigo'),(-.224,.037,'honey'),(.224,.037,'honey')]:
            k.panel([(x-w/2,y-.09,z+.006),(x+w/2,y-.09,z+.006),
                     (x+w/2,y+.064,z+.006),(x-w/2,y+.064,z+.006)],mat)
            k.panel([(x-w/2,y-.09,z-.082),(x+w/2,y-.09,z-.082),
                     (x+w/2,y-.09,z+.006),(x-w/2,y-.09,z+.006)],mat)
            if j==2:
                k.panel([(x-w/2,y+.064,z+.006),(x+w/2,y+.064,z+.006),
                         (x+w/2,y+.074,z-.016),(x-w/2,y+.074,z-.016)],mat)


def prayer_rails(k):
    for s in (-1,1):
        for j in range(5):
            a,b = s*(5.+2.28*j),s*(7.28+2.28*j)
            if j%2==0:
                stake(k,at(a,1.189,.019),at(a,1.189,.817),.047,'honey')
            for z in (.197,.719):
                k.beam(at(a,1.189,z),at(b,1.189,z),.087,.062,'oak',True)
            x,y,z = at((a+b)*.5,1.171,.196)
            lathe(k,(x,y,z),(0,0,1),
                  [(0.,.031),(.092,.031),(.116,.124),(.168,.117),(.373,.117),
                   (.412,.124),(.436,.034),(.533,.034)],
                  ['tar','gold','cut','bronze','cut','gold','tar'],9)
        stake(k,at(s*16.4,1.189,.019),at(s*16.4,1.189,.817),.047,'honey')
        x,y,z = at(s*19,1.113,.021)
        sward(k,x,y,.154,.179,.032,'turf')
        grass(k,x,y,.171)


def sanctuary(k):
    stone_and_felt(k)
    petals(k)
    bell(k)
    vestibule(k)
    prayer_rails(k)
