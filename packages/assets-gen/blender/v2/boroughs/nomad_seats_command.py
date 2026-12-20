"""Imperial ordnance. The great marching drum beats above the gun court,
backed by a low magazine rather than a second tower or a masonry keep.
"""
from math import cos, sin, pi, tau
from nomad_rites import pennon, sward, grass
from nomad_seats_lash import chain, hem, lathe, silk, stake, wheel

X = -.74


def dais(k):
    # Raise the open drum on timber bents, with a broad stair for the player.
    for x in (-1.361,-.126):
        for y in (-.74,.098,.732):
            stake(k,(x,y,.016),(x,y,.696),.09,'cut')
        k.beam((x,-.744,.146),(x,.026,.599),.087,.102,'oak',True)
        k.beam((x,.091,.178),(x,.653,.602),.074,.111,'oak')
        k.beam((x,-.931,.585),(x,.869,.585),.124,.113,'tar')
    for i in range(10):
        y = -.974+.187*i
        k.beam((-1.513,y,.659),(.028,y,.659),.184,.082,'cut' if i%2 else 'oak',True)
    for i in range(5):
        y = -1.641+.141*i
        z = .124+.122*i
        k.beam((X-.487,y,z),(X+.487,y,z),.157,.094,'oak',True)
    for s in (-1,1):
        x = X+s*.461
        k.beam((x,-1.706,.052),(x,-.888,.622),.094,.093,'tar')
        k.beam((x,-1.664,.462),(x,-.964,1.018),.051,.052,'cut')
        for i in range(3):
            y,z = -1.638+.291*i,.109+.244*i
            stake(k,(x,y,z),(x,y,z+.487),.046)
    for s in (-1,1):
        for y in (-.683,.694):
            x = X+.65*s
            stake(k,(x,y,.657),(x+s*.075,y,2.461),.101)
            k.beam((x,y,1.784),(x-.374*s,y,2.32),.077,.095,'cut',True)
        k.beam((X+.692*s,-.711,2.302),(X+.692*s,.789,2.302),.16,.139,'tar')
        for i in range(3):
            stake(k,(X+.726*s,-.073+.33*i,.646),(X+.726*s,-.075+.33*i,1.174),.052)
        k.beam((X+.714*s,-.341,1.119),(X+.714*s,.792,1.119),.073,.077,'cut')


def drum(k):
    pivot = (X,-.481,1.532)
    axis = (0,-1,.129)
    lathe(k,pivot,axis,
          [(-.397,.488),(-.364,.567),(-.317,.598),(-.261,.571),(.0,.623),(.247,.584),
           (.291,.609),(.346,.599),(.37,.562),(.376,.489),(.381,.341),(.381,.267),
           (.387,.194),(.398,.1)],
          ['linen','gold','tar','wine','oxblood','iron','gold','wine','tar','linen','honey','linen','wine'],24)
    for i in range(15):
        def pt(t,d,r):
            a = t*tau/15
            return X+r*cos(a),pivot[1]-d+.127*r*sin(a),pivot[2]+.127*d+r*sin(a)
        chain(k,[pt(i,-.335,.586),pt(i+.45,.0,.622),pt(i+1,.308,.594)],.021,'honey')
        k.beam(pt(i,.346,.531),pt(i,.401,.531),.032,.038,'gold')
    for s in (-1,1):
        x = X+.486*s
        k.beam((x,-.798,.688),(x-.091*s,-.35,1.36),.081,.106,'oak',True)
        k.beam((x,-.198,.679),(x-.043*s,-.743,1.362),.081,.102,'cut',True)
        a,b = (X+.116*s,-.977,.732),(X+.474*s,-.874,1.421)
        k.beam(a,b,.039,.046,'cut')
        k.drum((b[0],b[1],b[2]-.041),.067,.059,.116,8,'wine')
    silk(k,X,.763,2.278,.575,.938)
    k.beam((X-.74,.769,2.276),(X+.74,.769,2.276),.107,.108,'oak')
    k.beam((X-.772,-.728,2.294),(X+.772,-.728,2.294),.141,.163,'tar')


def drum_roof(k):
    # A winged cap, lashed onto four portal beams. Its pointed ends are
    # raised above the adjoining felt to announce the command platform.
    def pt(i,j):
        u,v = i/8,j/6
        rise = .409*abs(u)**2.66
        slope = .758*abs(v)+.173*sin(abs(v)*pi)
        w = .853+.227*abs(v)
        return (X+u*w,-.117+.958*v,
                3.039+rise-slope-.043*sin(i*pi/4)**2-.128*(u*v)**2)
    for i in range(-8,8):
        for j in range(-6,6):
            t = max(j,-1-j)
            mat = ['honey','indigo','bluecloth','indigo','wine','honey'][t]
            if i in (-8,7):
                mat = 'wine'
            k.sheet([pt(i,j),pt(i+1,j),pt(i+1,j+1),pt(i,j+1)],mat)
    chain(k,[pt(i,0) for i in range(-8,9)],.073,'gold')
    for s in (-1,1):
        for i in (-8,-4,0,4,8):
            chain(k,[pt(i,j*s) for j in range(7)],.032,'cut')
        hem(k,lambda i: pt(i-8,6*s),16,.148,'wine')
        hem(k,lambda j: pt(8*s,j-6),12,.14,'honey')
        for j in (-6,6):
            q = pt(8*s,j)
            k.beam((X+.68*s,.69*j/6,2.038),q,.074,.082,'cut',True)
            k.beam((X+.674*s,.69*j/6,2.316),pt(8*s,0),.079,.084,'tar')
            x,y,z = q
            k.drum((x,y,z-.275),.051,.014,.279,6,'gold')
        x,y,z = pt(8*s,0)
        k.drum((x,y,z-.038),.068,0.,.216,7,'gold')
        k.beam((X+s*.673,.171,2.259),pt(4*s,0),.071,.074,'oak')
    silk(k,-1.483,-.807,2.276,.329,.854)
    k.beam((-1.428,-.636,2.194),(-1.478,-.809,2.286),.054,.057,'oak')


def magazine(k):
    x,y = .852,.784
    def at(i,r,z):
        a = i*tau/32
        return x+r*sin(a),y-r*cos(a),z

    profile = [(.817,.018),(.842,.204),(.826,.292),(.799,.862),
               (.813,.923),(.819,1.032),(.901,1.093),(.936,1.157),
               (.914,1.256),(.648,1.398),(.427,1.564),(.184,1.833)]

    def pt(i,j):
        r,z = profile[j]
        return at(i,r+.012*sin(i*pi/2),z+(.026 if j>5 else .008)*cos(i*pi/2))

    for j,mat in enumerate(['tar','madder','felt','honey','wine','tar','honey',
                            'wine','felt','linen','indigo']):
        for i in range(32):
            if j<5 and (i<3 or i>28):
                continue
            k.panel([pt(i,j),pt(i+1,j),pt(i+1,j+1),pt(i,j+1)],mat)
    for i in range(0,32,4):
        chain(k,[pt(i,j) for j in range(7,12)],.021,'cut')
        if i:
            k.beam(at(i,1.032,.018),pt(i,7),.035,.043,'tar')
    k.drum((x,y,1.784),.222,.199,.136,13,'tar')
    k.drum((x,y,1.897),.216,.192,.071,13,'gold')
    k.drum((x,y,1.948),.131,.127,.024,12,'shade')
    k.beam((x,.166,.023),(x,.166,1.059),.887,.068,'shade')
    for s in (-1,1):
        stake(k,(x+.451*s,.073,.017),(x+.422*s,.082,1.069),.065)
        silk(k,x+.343*s,.061,1.018,.27,.759,'wine')
    k.beam((x-.541,.079,1.042),(x+.541,.079,1.042),.142,.107,'cut')


def bombard(k):
    # A conspicuous dark bore, bronze chase, cheek timbers and wheels.
    x,y,z = .942,-.961,.706
    axis = (.178,-1,.184)
    lathe(k,(x,y,z),axis,
          [(-.688,.066),(-.632,.109),(-.563,.11),(-.551,.171),(-.474,.203),(-.4,.199),
           (-.338,.224),(-.302,.203),(.074,.169),(.114,.186),(.151,.176),(.168,.164),
           (.56,.136),(.604,.174),(.688,.176),(.714,.159),(.714,.098),(.211,.083)],
          ['gold','bronze','gold','bronze','bronze','gold','iron','bronze','gold','gold',
           'iron','bronze','gold','bronze','iron','gold','shade'],16)
    for s in (-1,1):
        k.beam((x+s*.242,y-.119,z-.051),(x+s*.201,y+.709,.139),.121,.179,'oak',True)
        k.beam((x+s*.207,y+.206,.588),(x+s*.273,y-.061,.619),.15,.162,'tar')
        wheel(k,x+s*.383,y+.045,.431,.416)
    k.beam((x-.435,y+.045,.431),(x+.437,y+.045,.431),.11,.114,'iron')
    k.beam((x-.352,y+.028,.681),(x+.373,y+.028,.681),.099,.118,'iron')
    k.beam((x-.258,y+.671,.098),(x+.249,y+.671,.098),.152,.116,'tar')
    # The faceted shot narrows sharply at its poles. Seat the upper round
    # in the triangular hollow between the three equators, not on their tips.
    for x,y,z in ((.246,-1.221,.054),(.439,-1.256,.054),(.314,-1.404,.054),
                  (.333,-1.294,.166)):
        lathe(k,(x,y,z),(0,0,1),
              [(-.044,.033),(.019,.094),(.087,.086),(.137,.041)],
              ['iron']*3,7)


def ordnance(k):
    dais(k)
    drum(k)
    drum_roof(k)
    magazine(k)
    bombard(k)
    x,y = -1.239,1.049
    stake(k,(x,y,.019),(x,y,3.303),.078,'gold')
    k.drum((x,y,3.249),.086,0.,.279,7,'gold')
    pennon(k,(x,y,3.176),(.874,.231,-.271),.269,'team',1.41,'honey')
    pennon(k,(x,y,3.037),(.758,.167,-.548),.147,'wine',1.97,'honey')
    for a,b in ((-1.211,1.069),(1.367,-.41)):
        sward(k,a,b,.257,.342,.027,'turf')
        grass(k,a,b,.218)
