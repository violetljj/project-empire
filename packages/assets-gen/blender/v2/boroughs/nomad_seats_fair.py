"""The world exchange. Twin tension peaks sit over an open caravan lane.
The scales, pottery and wool market come forward into the sunlight.
"""
from math import cos, sin, pi, hypot
from nomad_rites import sward, grass
from nomad_seats_lash import chain, hem, lathe, scales, silk, stake


def canopy(i,j):
    # One sheet, not two intersecting cones. The outer poles raise the
    # perimeter at each tie; the passage through the middle is left high.
    u,v = i/12,j/6
    dist = hypot((abs(u)-.5)*1.763,v*1.114)
    peaks = 1.551*max(0.,1.-dist/1.441)**1.88
    access = .51*(1.-abs(u))**2
    gather = -.057*sin(i*pi/4)**2-.069*sin(j*pi/3)**2
    x = u*(1.691+.041*v*v)
    y = .27+v*(1.205+.069*cos(i*pi/4))
    return x,y,1.561+peaks+access+gather


def pavilion(k):
    for i in range(-12,12):
        for j in range(-6,6):
            u,v = abs(i+.5),abs(j+.5)
            distance = hypot((u-6)*.149,v*.191)
            mat = 'linen'
            if u>11 or v>5:
                mat = 'indigo'
            elif u>10 or v>4 and int(u)%4 in (0,3):
                mat = 'honey'
            elif distance<.477:
                mat = 'honey' if distance<.301 else 'wine'
            elif v>3 or u>8:
                mat = 'felt'
            k.sheet([canopy(i,j),canopy(i+1,j),canopy(i+1,j+1),canopy(i,j+1)],mat)

    for s in (-1,1):
        hem(k,lambda i: canopy(i-12,s*6),24,.177,'wine')
        hem(k,lambda j: canopy(s*12,j-6),12,.161,'wine')
        # Square up the spreaders and stake out the two high centre spars.
        x,y,z = canopy(s*6,0)
        stake(k,(x,y,.019),(x,y,z+.141),.104,'honey')
        k.drum((x,y,.017),.167,.127,.289,9,'oak')
        k.drum((x,y,z-.088),.15,.107,.156,10,'gold')
        k.drum((x,y,z+.047),.098,.057,.206,8,'tar')
        k.drum((x,y,z+.216),.076,0.,.216,7,'gold')
        for i,j in [(0,-6),(6,-6),(12,-6),(12,0),(12,6),(6,6),(0,6)]:
            path = [canopy(s*(6+(i-6)*v/6),j*v/6) for v in range(7)]
            chain(k,path,.031,'cut')
        for j in (-6,-3,0,3,6):
            x,y,z = canopy(s*12,j)
            stake(k,(x*.961,y*.982,.016),(x,y,z+.058),.061)
            k.beam((x*.971,y,z-.421),canopy(s*10,j),.05,.066,'oak')
        for j in (-6,6):
            x,y,z = canopy(s*4,j)
            stake(k,(x*.837,y,.017),(x,y,z+.068),.076)
            k.beam((x*.921,y,z-.387),canopy(s*2,j),.055,.059,'cut',True)
            if j<0:
                silk(k,x,y-.025,z-.119,.386,.715)
            chain(k,[canopy(s*i,j) for i in range(13)],.044,'oak')
        chain(k,[canopy(s*12,j) for j in range(-6,7)],.041,'cut')


def silk_merchant(k,s):
    # Short, tilted aprons over the stalls. Their curtains face the side road.
    def roof(i,j):
        u,v = i/8,j/4
        return (s*(.681+.887*u),-.592-.657*v,
                1.631-.329*v-.085*sin(pi*v)-.11*sin(u*pi)+.046*cos(u*2*pi))

    for i in range(8):
        for j in range(4):
            k.sheet([roof(i,j),roof(i,j+1),roof(i+1,j+1),roof(i+1,j)],
                    'wine' if i%4 in (0,3) else 'honey' if i%2 else 'linen')
    hem(k,lambda i: roof(i,4),8,.108,'indigo')
    for i in (0,8):
        x,y,z = roof(i,4)
        stake(k,(x,y,.016),(x,y,z+.085),.053,'gold')
        k.beam((x,y,z),roof(i,0),.041,.055,'oak')
    k.beam(roof(0,0),roof(8,0),.062,.066,'tar')
    k.beam(roof(8,0),canopy(s*12,-3),.058,.052,'oak')

    # A long trestle supports the bolts; a precious rug folds over its edge.
    for x in (.691,1.516):
        k.beam((s*x,-1.473,.041),(s*x,-1.147,.566),.071,.092,'tar')
        k.beam((s*x,-1.125,.041),(s*x,-1.511,.568),.071,.092,'tar')
    k.beam((s*.616,-1.336,.522),(s*1.626,-1.336,.522),.419,.083,'cut',True)

    def runner(i,j):
        u = i/10
        z = [.571,.574,.509,.304,.249,.156][j]
        y = [-1.224,-1.542,-1.564,-1.561,-1.549,-1.561][j]
        return s*(.767+.735*u),y-.024*sin(i*1.79),z+.019*(j>2)*cos(i*1.77)

    for i in range(10):
        for j in range(5):
            pattern = ['indigo','indigo','wine','linen','wine'][j]
            mat = 'honey' if i in (0,9) else pattern
            k.sheet([runner(i,j),runner(i,j+1),runner(i+1,j+1),runner(i+1,j)],mat)
    for i,mat in enumerate(('wine','indigo','honey')):
        x = s*(.872+.207*i)
        lathe(k,(x,.976,.419),(0,0,1),
              [(-.396,.112),(-.361,.119),(.159,.113),(.223,.111),(.397,.109),(.412,.063)],
              [mat,mat,'linen',mat,'cut'],9)

    # A swept curtain on the windward side. The folds gather on the eave
    # rail, opening just before the stall and the rear loading space.
    def cloth(i,j):
        x,y,z = canopy(s*12,i-3)
        t = j/5
        return x+s*.053*t*sin(i*2.07),y+t*.032*sin(i*2.),z+(.326-z)*t
    for j in range(5):
        for i in range(7):
            k.sheet([cloth(i,j),cloth(i+1,j),cloth(i+1,j+1),cloth(i,j+1)],
                    'bluecloth' if j in (0,4) else 'madder' if j==3 else 'felt')
    k.beam((s*1.655,-.372,.364),(s*1.674,1.132,.364),.061,.078,'tar')


def exchange(k):
    pavilion(k)
    silk_merchant(k,-1)
    silk_merchant(k,1)
    scales(k,-1.119,-1.432,.539,.633)
    for i in range(3):
        x = .944+.254*i
        lathe(k,(x,-1.399,.557),(0,0,1),
              [(0.,.072),(.058,.106),(.192,.117),(.261,.071),
               (.317,.05),(.343,.067),(.366,.061),(.366,.044),(.31,.04)],
              ['potsherd','potsherd','unglazed','slip','unglazed','potsherd','slip','shade'],10)
    # Broken, wheel-worn lengths of split decking only at the entrance.
    for j in range(6):
        y = -1.601+.209*j
        k.beam((-.383-.056*cos(j),y,.051),(.372+.044*sin(3.*j),y,.052),
               .194,.039,'oak' if j%2 else 'cut',True)
    for s in (-1,1):
        sward(k,s*1.407,1.214,.239,.411,.034,'turf')
        grass(k,s*1.414,1.373,.215)
        grass(k,s*1.239,1.231,.162)
