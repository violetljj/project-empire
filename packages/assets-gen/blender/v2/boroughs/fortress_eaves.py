"""Xuanyao's drum court, on the axis of a pair of open shooting pavilions."""
from east_asia_roofs import lamp, tiles
from fortress_crowns import curtain, gate
from fortress_relief import loopholes, standard
from keep_stone import courses, oblong, port
from meso_sun_stone import stairs


def _frame(k, x, y, z, w, d, h, bays):
    """A deep reveal on either side of the silk screens; heavier at the ends."""
    shell = oblong(x, y, w*.5-.074, d*.5-.074, .025)
    n = 2 if bays > 2 else 1
    loopholes(k, shell, .0, z, z+h-.05, (bays,0,n,0,bays,0,n,0),
              .221, h*.491, 'plaster', 'tar')
    for lift, extent, rise, tone in ((.031, .17, .081, 'tar'), (.106, .11, .083, 'oxblood'),
                                     (h-.097, .11, .126, 'oxblood'), (h-.029, .24, .071, 'cut')):
        k.box((x, y, z+lift), (w+extent,d+extent,rise), tone)
    for s in (-1,1):
        for t in (-1,1):
            u,v=x+s*w*.5,y+t*d*.5
            k.box((u,v,z+h*.5),(.117,.117,h),'oxblood')
            k.box((u,v,z+.124),(.147,.147,.113),'chalk')
            k.box((u,v,z+h-.127),(.227,.183,.107),'cut')
        for j in range(1,bays):
            u = x+(j/bays-.5)*w
            k.box((u,y+s*d*.5,z+h*.5),(.084,.093,h),'oxblood')
        if n > 1:
            k.box((x+s*w*.5,y,z+h*.5),(.113,.107,h),'oxblood')


def _corner(k, sign):
    """Fan outboard: no roof overhangs the square, even at the turned corners."""
    x, y = sign*1.775, -1.71
    shaft = oblong(x,y,.449,.457,.043)
    courses(k, shaft, [(.018,.177,None), (.216,.177,'sill'), (.312,.135,'quarry'),
                       (.749,.045,'stone'), (.855,.053,'chalk'), (.892,.0,'sill')])
    loopholes(k, shaft, .0, .892, 1.833, (0,0,2,0,0,0,2,0), .105, .343, 'lime', 'sill')
    courses(k, shaft, [(1.833,.0,None), (1.868,.061,'sill'), (1.972,.063,'quarry'),
                       (2.046,.111,'chalk')],top=True)
    for a in (-1,1):
        for b in (-1,1):
            u,v=x+.361*a,y+.357*b
            k.box((u,v,2.376),(.118,.123,.664),'oxblood')
        k.box((x+a*.415,y,2.216),(.091,.877,.237),'oak')
        k.box((x,y+a*.412,2.216),(.877,.092,.237),'oak')
        k.box((x+a*.417,y,2.35),(.116,.93,.05),'cut')
        k.box((x,y+a*.417,2.346),(.724,.116,.05),'cut')
    k.box((x,y,2.64),(.955,.951,.117),'oxblood')
    tiles(k,(x,y,2.742),1.277,1.31,.439,.163,'slate',hip=.396,detail=0,gilt=True)
    standard(k,'east_asia',(x,-2.295,1.924),.637,1.232)


def _keep(k):
    y = .765
    base = oblong(0.,y,1.104,.875,.079)
    courses(k,base,[(.025,.238,None), (.204,.238,'sill'), (.281,.206,'quarry'),
                    (.937,.041,'stone'), (1.029,.046,'chalk'), (1.052,.0,'sill')])
    loopholes(k,base,.0,1.052,1.921,(0,0,3,0,5,0,3,0),.137,.322,'lime','sill')
    courses(k,base,[(1.921,.0,None), (2.044,.121,'stone'), (2.101,.126,'chalk'),
                    (2.167,.148,'tar')],top=True)
    k.box((0,-.248,1.241),(1.16,.338,1.4),'stone')
    port(k,0.,-.412,.583,.765,.739,.383,'quarry','chalk',wood='oxblood')
    k.box((0.,-.307,1.952),(1.246,.412,.131),'oxblood')
    stairs(k,0,-1.241,.05,.883,.811,.534,6,.076)
    for a in (-1,1):
        k.box((a*.866,-.143,1.446),(.179,.138,.79),'oxblood')
        k.box((a*.868,-.194,1.91),(.349,.213,.158),'cut')
    # Three distinct roof shadows. The wall of each upper hall rises from inside
    # the slope beneath; the old ridge must disappear under the next chamber.
    _frame(k,0.,y,2.154,2.142,1.594,.668,4)
    tiles(k,(0.,y,2.856),3.201,2.519,.45,.216,'coal',hip=.292,detail=0)
    _frame(k,0.,y,3.018,1.796,1.264,.653,3)
    tiles(k,(0.,y,3.707),2.894,2.193,.484,.229,'slate',hip=.313,detail=1)
    _frame(k,0.,y,3.866,1.395,.998,.616,3)
    tiles(k,(0.,y,4.522),2.419,1.792,.625,.217,'moss_tile',hip=.311,detail=1,gilt=True)
    for s in (-1,1):
        x=s*.649
        k.beam((x,y,5.157),(x+s*.139,y,5.328),.07,.066,'gold')
        k.beam((x+s*.139,y,5.317),(x+.065*s,y,5.385),.059,.056,'gold')
    for s in (-1,1):
        standard(k,'east_asia',(s*1.241,y,2.681),.634,.931,(0.,s))


def drum_court(k):
    _keep(k)
    for s in (-1,1):
        _corner(k,s)
        curtain(k,1 if s>0 else 3,1.914*s,.235,3.275,1.298,
                'lime','sill','quarry',6)
        # A projecting saddle under the rear wall walk; the front towers remain
        # unambiguously higher than the return galleries.
        r=oblong(s*1.871,1.888,.292,.315,.07)
        courses(k,r,[(.027,.149,None), (.209,.149,'sill'), (.731,.0,'stone'),
                     (1.503,.0,'lime'), (1.673,.083,'quarry')],top=True)
        k.box((s*1.871,1.888,1.819),(.575,.606,.338),'tar')
        tiles(k,(s*1.871,1.888,2.013),1.036,1.038,.341,.124,'slate',hip=.41,detail=0)
        spur = oblong(s*1.916,.003,.366,.153,.04)
        courses(k,spur,[(.024,.109,None),(.172,.111,'sill'),(.239,.074,'quarry'),
                        (.537,.024,'stone'),(.838,.0,'stone')],top=True)
        k.box((s*1.916,.003,.892),(.898,.499,.125),'quarry')
    curtain(k,2,0.,1.962,3.561,1.314,'lime','sill','quarry',6)
    standard(k,'east_asia',(0.,2.266,1.51),.628,1.041,(-1.,0.))
    gate(k,0.,-1.757,.204,1.773,2.67,.747,'stone','quarry','chalk','round','oxblood')
    stairs(k,0.,-2.446,.046,1.088,.331,.159,3,.073)
    # Twin lanterns beneath the gatehouse eave, hung from the stone jambs.
    for s in (-1,1):
        k.box((s*.96,-1.764,1.979),(.116,.116,.444),'oxblood')
        k.box((s*.962,-2.203,1.53),(.093,.333,.084),'tar')
        lamp(k,s*.962,-2.31,1.548,.401)
    k.box((0.,-1.743,1.798),(2.548,.845,.143),'tar')
    for b in (-1,1):
        k.box((0.,-1.743+.378*b,1.97),(2.411,.077,.217),'oxblood')
        for i in range(-3,4):
            k.box((.322*i,-1.743+.408*b,1.973),(.053,.081,.269),'cut')
        k.box((0.,-1.743+.405*b,2.135),(2.431,.107,.072),'gold')
    tiles(k,(0.,-1.752,2.238),2.462,1.088,.369,.143,'slate',hip=.269,detail=0)
    k.box((0.,-2.155,1.733),(.789,.113,.218),'oxblood')
    k.box((0.,-2.224,1.743),(.617,.044,.154),'gold')
    for u in (-.141,0,.141):
        k.box((u,-2.252,1.743),(.046,.019,.093),'tar')
