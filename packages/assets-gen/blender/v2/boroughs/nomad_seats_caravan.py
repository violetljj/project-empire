"""The royal merchant vault: a charter wagon parked on its unloading court."""
from math import cos, sin, pi
from nomad_rites import grass, sward
from nomad_seats_lash import chain, hem, lathe, scales, silk, stake, wheel


def tilt(k):
    # The cover lies over five bent hoops. A heavy double cloth flap descends
    # outside the side planks and the people at the counting bench.
    def pt(i,j,extra=0.):
        a, v = i*pi/16, j/12
        dip = sin(j*pi/3)**2
        r = 1.016+.037*cos(v*2*pi)-.043*dip+extra
        return (r*sin(a), -.685+1.889*v,
                1.424+(.876-.071*dip+extra)*cos(a)+.027*sin(i*1.487)-.046*sin(v*pi))

    for i in range(-8,8):
        for j in range(12):
            mark = ['indigo','honey','felt','linen','linen','felt'][min(j,11-j)]
            k.sheet([pt(i,j),pt(i+1,j),pt(i+1,j+1),pt(i,j+1)],mark)
    for j in (0,3,6,9,12):
        chain(k,[pt(i,j,.009) for i in range(-8,9)],.052 if j in (0,12) else .031,
              'cut' if j%6 == 0 else 'oak')
    for s in (-1,1):
        hem(k,lambda j: pt(s*8,j),12,.145,'wine')
        for j in (0,3,6,9,12):
            x,y,z = pt(s*8,j)
            k.beam((x,y,z+.02),(s*.836,y+.019,.534),.051,.057,'tar')
            k.beam((s*.814,y,.836),(x,y,z-.173),.059,.041,'cut')
        # Recessed timber doors are below a padded, semicircular headboard.
        j = 0 if s == -1 else 12
        middle = (0.,pt(0,j)[1]-.111*s,1.394)
        for i in range(-8,8):
            k.sheet([middle,pt(i,j),pt(i+1,j)],'honey' if i in (-5,4) else 'felt')
        k.beam(pt(-8,j),pt(8,j),.118,.11,'tar')
        k.beam((-.854,middle[1],1.346),(.854,middle[1],1.346),.146,.137,'oak')
        lathe(k,(0.,middle[1]+s*.072,1.634),(0,s,0),
              [(-.145,.156),(.048,.156),(.067,.13),(.069,.074),(.097,.059)],
              ['tar','gold','wine','honey'],12)


def chest(k):
    # The charter wagon is supported by two through axles, chocked in camp.
    for y in (-.314,.788):
        k.beam((-1.031,y,.462),(1.031,y,.462),.108,.125,'tar')
        for s in (-1,1):
            wheel(k,s*.917,y,.462,.444)
            k.beam((s*.81,y-.269,.04),(s*.992,y-.269,.04),.134,.076,'cut')
    for s in (-1,1):
        k.beam((s*.592,-.769,.489), (s*.592,1.184,.489),.12,.182,'oak',True)
        k.beam((s*.598,-.866,.422),(s*.598,-.551,.511),.126,.161,'tar')
        stake(k,(s*.611,-.769,.019),(s*.588,-.75,.681),.087,'cut')
    k.box((0.,.219,.581),(1.791,1.858,.144),'tar')
    k.box((0.,.25,.669),(1.714,1.78,.052),'cut')
    k.box((0.,.293,1.018),(1.648,1.69,.746),'oak')
    for s in (-1,1):
        k.beam((s*.838,-.621,.777),(s*.838,1.153,.777),.06,.074,'tar')
        k.beam((s*.839,-.661,1.279),(s*.839,1.139,1.279),.066,.092,'cut')
        k.beam((s*.096,1.174,.715),(s*.814,1.174,1.367),.087,.063,'tar',True)
        k.beam((s*.584,-.622,.622),(s*.581,-.626,1.4),.117,.142,'tar',True)
        k.beam((s*.51,-.704,1.246),(s*.293,-.701,1.424),.081,.071,'cut')
        for z in (.747,1.196):
            k.beam((s*.57,-.633,z),(s*.124,-.631,z),.059,.057,'iron')
    k.box((0.,-.574,1.019),(.98,.051,.713),'shade')
    for i in range(-3,3):
        k.box(((i+.5)*.154,-.611,1.023),(.143,.046,.657),'oxblood' if i%2 else 'oak')
    lathe(k,(0,-.635,1.017),(0,-1,0),
          [(-.035,.269),(.016,.292),(.065,.261),(.069,.181),(.107,.156),(.113,.079),(.159,.05)],
          ['iron','cut','gold','iron','iron','gold'],14)
    lathe(k,(0,-.801,.951),(0,-1,0),[(-.018,.089),(.022,.089),(.022,.052),(-.018,.052)],
          ['gold']*4,10,True)


def weighing(k):
    for i in range(4):
        y,z = -.73-i*.155,.57-i*.145
        k.beam((-.144,y,z),(.751,y,z),.177,.086,'cut' if i%2 else 'oak',True)
    for x in (-.073,.701):
        k.beam((x,-1.245,.069),(x,-.666,.546),.091,.093,'tar')
    # Goods and ledgers are handled under a separate forward fly.
    for x in (-1.114,-.323):
        stake(k,(x,-.956,.02),(x,-1.126,1.541),.051)
        k.beam((x,-1.123,1.463),(x*.878,-.639,1.733),.051,.061,'cut')

    def pt(i,j):
        # Clear the upper arris of the wagon's dark head beam at the inner
        # seam. Take the sag across the span rather than through the lintel.
        return (-1.185+.12*i, -.467-.224*j,
                1.793-.112*j-.113*sin(i*pi/8)-.019*sin(j*pi/3))

    for i in range(8):
        for j in range(3):
            k.sheet([pt(i,j),pt(i,j+1),pt(i+1,j+1),pt(i+1,j)],
                    'wine' if i in (0,7) else 'honey' if i in (1,6) else 'felt')
    chain(k,[pt(i,3) for i in range(9)],.042,'tar')
    hem(k,lambda i: pt(i,3),8,.126,'wine')
    k.beam((-1.202,-1.019,.536),(-.227,-1.019,.536),.352,.103,'cut',True)
    scales(k,-.735,-1.058,.582,.671)
    k.beam((.695,-.581,1.387),(.695,-.73,1.536),.066,.061,'tar')
    silk(k,.699,-.731,1.525,.439,.726)
    for x,y in ((-1.089,.604),(.953,.962)):
        sward(k,x,y,.169,.21,.028,'turf')
        grass(k,x,y,.188)


def vault(k):
    chest(k)
    tilt(k)
    weighing(k)
