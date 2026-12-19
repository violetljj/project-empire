"""On the examination stair the imperial seal takes the shape of a coin.
On the terraces, a band of turquoise gold-workers' lozenges marks the vault.
"""
import east_asia_roofs as roof
import meso_sun_stone as sun
from bastion_standards import standard
from keep_stone import courses, loopholes, oblong
from vault_balance import chest, seal, weigh


def guardian(k,x,y,z):
    """Crouching stone guardian on a low base: swept mane, paws and short muzzle."""
    k.box((x,y,z+.066),(.35,.383,.144),'stone')
    k.box((x,y,z+.154),(.382,.423,.057),'chalk')
    sun.taper(k,x,y+.042,z+.166,.301,.341,.304,'quarry',.042,.055)
    for s in (-1,1):
        k.box((x+s*.089,y-.109,z+.244),(.097,.136,.126),'lime')
        k.box((x+s*.111,y-.038,z+.511),(.079,.087,.153),'stone')
    k.drum((x,y-.064,z+.347),.16,.182,.136,8,'sill')
    k.drum((x,y-.064,z+.438),.187,.116,.122,8,'lime')
    k.box((x,y-.189,z+.436),(.148,.107,.111),'quarry')
    for s in (-1,1):
        k.box((x+s*.071,y-.202,z+.487),(.042,.034,.031),'tar')
    k.box((x,y-.239,z+.453),(.066,.034,.046),'stone')


def ingot_hall(k):
    x,y=.0,.473
    roof.plinth(k,x,y,2.642,1.834,.326)
    court=oblong(x,y,1.089,.709,.119)
    courses(k,court,[(.313,.114,None),(.621,.043,'stone'),(.715,.057,'chalk'),
                     (.778,.009,'stone'),(1.189,.009,'snow')])
    loopholes(k,court,.009,1.189,1.82,[0,0,3,0,4,0,3,0],.157,.352,'snow','stone')
    courses(k,court,[(1.82,.009,None),(1.904,.038,'tar'),
                     (1.961,.068,'cut'),(2.091,.109,'oxblood')],top=True)
    for s in (-1,1):
        for j in (0,1,2):
            t=y+.611*(j-1)
            roof.post(k,s*1.129,t,.329,2.101,size=.107,ornate=(j==0))
        for t in (y-.308,y+.308):
            roof.screen(k,1.112*s,t,1.069,.363,.568,side=s,paper='tar',wood='oak')
            k.box((1.156*s,t,.854),(.109,.509,.062),'oxblood')
            k.box((1.153*s,t,1.804),(.141,.544,.048),'cut')
        for t in (-1,1):
            k.box((s*.567,y+t*.679,1.197),(.151,.138,1.602),'oxblood')
            k.box((s*.567,y+t*.679,1.716),(.192,.189,.067),'cut')
        guardian(k,s*.766,-.443,.323)
        k.box((s*.906,-.262,1.429),(.327,.142,.763),'tar')
        standard(k,'east_asia',(s*.907,-.414,1.834),.351,.726)
        roof.lamp(k,s*1.229,-.223,2.068,.396)
    roof.tiles(k,(x,y,2.106),2.811,1.895,.873,.175,'jade',detail=2,gilt=True)
    # A stone hatch stays shut under the shallow inspection roof.
    k.box((x,-.296,.988),(1.141,.171,1.381),'tar')
    k.box((x,-.331,1.529),(1.379,.334,.171),'oxblood')
    k.box((x,-.377,1.606),(1.488,.383,.059),'cut')
    roof.tiles(k,(x,-.409,1.642),1.595,.711,.296,.071,'coal',detail=0)
    for j in range(-3,4):
        k.box((j*.179,-.422,1.542),(.064,.201,.082),'cut')
    seal(k,.0,-.374,.336,.921,1.041,wood='oxblood',plate='tar',round_key=False)
    sun.stairs(k,.0,-1.229,.034,.844,.707,.307,5,.086)
    standard(k,'east_asia',(.0,1.287,1.788),.606,.862,(-1.,0.))
    weigh(k,.883,-1.077,h=1.351,arm=.392,stone='stone',wood='oxblood')
    chest(k,-.934,-1.036,angle=-.425,wood='oxblood')


def inlay(k,x,y,z,scale,side=1):
    """Layered diamonds are laid into a recessed stone border on the vault."""
    for s,d,m in ((1.,0.,'sand'),(.78,.009,'turquoise'),(.419,.017,'gold')):
        pts=[(x+u*s*scale,y-side*d,z+v*s*scale) for u,v in
             ((0.,-.724),(1.,0.),(0.,.724),(-1.,0.))]
        k.panel(pts[::side],m)


def sun_steps(k):
    # Long low terraces wear away to a narrow, painted ridge over the chamber.
    for i in range(3):
        z=.016+.204*i
        w,d=2.831-.189*i,1.927-.094*i
        sun.taper(k,0.,.376,z,w,d,.179,'lime',.061,.09)
        sun.taper(k,0.,.376,z+.159,w-.036,d-.041,.059,'fossil',.007,.092)
    body=oblong(0.,.418,1.091,.711,.113)
    courses(k,body,[(.629,.031,None),(.763,.0,'madder'),(.839,.0,'fossil')])
    loopholes(k,body,0.,.839,1.525,[0,0,3,0,5,0,3,0],.119,.421,'lime','sand')
    courses(k,body,[(1.525,.0,None),(1.637,.045,'turquoise'),
                    (1.756,.107,'lime')],top=True)
    for s in (-1,1):
        sun.pier(k,s*.577,-.351,.609,1.18,.211)
        sun.taper(k,s*.942,-.36,.511,.372,.438,1.214,'lime',.041,.033)
        k.box((s*.947,-.37,1.681),(.392,.413,.093),'turquoise')
        standard(k,'meso_sun',(s*.939,-.663,1.625),.371,.756)
        for j in (-1,0,1):
            a=.386+j*.391
            k.box((s*1.099,a,1.137),(.149,.141,.813),'fossil')
            for h in (.814,1.477):
                k.box((s*1.094,a,h),(.164,.173,.062),'sand')
            k.box((s*1.093,a,1.154),(.183,.148,.188),'copper')
    # Terraced entablature and roof comb. The deep notches are part of the skyline.
    sun.taper(k,0.,.376,1.743,2.531,1.706,.101,'sand',.019,.147)
    sun.taper(k,0.,.383,1.844,2.314,1.394,.258,'lime',.14,.096)
    sun.taper(k,0.,.372,2.091,2.097,1.197,.086,'turquoise',.01,.096)
    sun.taper(k,0.,.388,2.176,1.991,1.078,.094,'fossil',.037,.118)
    for i in range(3):
        w,h=1.572-i*.456,2.258+i*.235
        sun.taper(k,.0,.441,h,w,.539,.215,'sand',.02,.051)
        sun.taper(k,.0,.441,h+.193,w+.044,.576,.069,'madder',.013,.031)
    sun.taper(k,.0,.438,2.986,.485,.36,.134,'turquoise',.021,.067)
    for s in (-1,1):
        k.box((.0,.441-s*.283,2.618),(.575,.137,.558),'lime')
        k.box((.0,.441-s*.352,2.62),(.447,.064,.43),'stone')
        inlay(k,0.,.441-s*.399,2.627,.208,s)
        for j in range(3):
            t=.313+j*.213
            k.box((t*s,.172,2.379),(.128,.065,.163),'copper')
            k.box((t*s,.141,2.364),(.069,.037,.099),'gold')
        for j in range(3):
            t=.376+(j-1)*.449
            k.box((s*1.102,t,1.894),(.103,.251,.139),'sand')
            k.box((s*1.151,t,1.907),(.053,.161,.085),'copper')
        # Narrow stepped drain in the rear face of the foundation.
        for j in range(3):
            k.box((s*.761,1.299-.048*j,.118+j*.203),(.189,.136,.207),'sand')
            k.box((s*.761,1.367-.048*j,.154+j*.203),(.091,.037,.117),'sill')
    sun.taper(k,0.,-.15,1.604,1.487,.931,.202,'fossil',-.023,.073)
    for j in range(-2,3):
        inlay(k,.266*j,-.623,1.701,.121)
        inlay(k,.358*j,1.183,1.587,.136,-1)
    k.box((0.,-.299,1.098),(1.069,.172,1.017),'sill')
    seal(k,0.,-.349,.638,.879,.876,wood='tar',plate='copper')
    sun.stairs(k,0.,-1.384,.037,.846,.914,.601,7,.078)
    standard(k,'meso_sun',(-1.274,.406,1.683),.469,.744,(0.,-1.))
    standard(k,'meso_sun',(0.,1.284,1.482),.539,.702,(-1.,0.))
    weigh(k,.942,-1.038,arm=.367,angle=-.671,h=1.791,stone='lime')
    chest(k,-.901,-1.085,angle=-.291,wood='tar')
    sun.agave(k,-1.22,-.516,.264,r=.174)
