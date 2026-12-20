"""Joinery for the Holy Shield square. All coordinates use the original Blender axes."""
from math import sin, cos, tau


def lantern(k, x, y, top):
    k.box((x,y,top-.037),(.024,.024,.094),"tar")
    k.box((x,y,top-.151),(.107,.107,.153),"gold")
    for i in (-1,1):
        for j in (-1,1):
            k.box((x+.052*i,y+.052*j,top-.15),(.017,.017,.15),"tar")
        k.box((x,y,top-.15+i*.078),(.137,.137,.026),"tar")


def mill(k):
    # Two limewashed stages divided by a slightly proud corbel course.
    # The radial centre of the tapered shaft is offset from its plot.
    def at(a,r,z):
        return r*cos(a),.15+r*sin(a),z
    for i in range(16):
        a=i*tau/16
        b=a+tau/16
        for r,z,w,h,mat in ((.785,.359,.079,.122,"stone" if i%3 else "chalk"),
                            (.594,1.85,.094,.111,"tar"),(.61,1.915,.091,.071,"cut")):
            k.beam(at(a,r,z),at(b,r,z),w,h,mat)
        if i%2==0:
            k.beam(at(a,.568,1.606),at(a,.63,1.876),.064,.078,"oak")
    # The east and west inspection shutters sit below the bearing.
    for side in (-1,1):
        x=.667*side
        k.box((x,.15,1.108),(.074,.292,.424),"shade")
        for i in (-1,1):
            k.box((x+.046*side,.15+.15*i,1.108),(.072,.047,.45),"oak")
            k.box((x+.04*side,.15,1.108+.229*i),(.144,.402,.057),"cut")
            k.box((x+.041*side,.15+.064*i,1.108),(.025,.022,.436),"gold")
        k.box((x+.046*side,.15,1.126),(.029,.29,.031),"oak")
        for i in (-1,1):
            k.beam((x+.061*side,.15+.24*i,1.363),(x+.061*side,.15,1.5),.149,.055,"tar")
    k.box((0,.838,1.14),(.28,.111,.4),"shade")
    for side in (-1,1):
        k.box((.151*side,.898,1.14),(.05,.066,.44),"oak")
        k.box((0,.879,1.14+.22*side),(.379,.139,.074),"stone")
    k.box((0,.921,1.14),(.026,.051,.4),"cut")


def town_center(k):
    # Carved gallery below the belfry. Cut discontinuous highlights at the
    # corners to keep the four piers silhouetted in the long shot.
    def point(side,u,r,z):
        x,y=((u,-r),(r,u),(-u,r),(-r,-u))[side]
        return .931+x,.902+y,z-.46
    for side in range(4):
        def line(a,b,w,d,mat):
            k.beam(point(side,*a),point(side,*b),w,d,mat)
        line((-.484,.459,3.742),(.484,.459,3.742),.066,.074,"cut")
        line((-.5,.477,3.657),(.5,.477,3.657),.065,.065,"tar")
        for i in (-1,1):
            line((i*.389,.425,3.972),(i*.152,.425,4.257),.075,.071,"oak")
            line((i*.396,.467,3.702),(i*.396,.467,3.835),.068,.065,"gold")
            line((i*.458,.486,3.773),(i*.458,.486,3.842),.076,.083,"gold")
        for j in range(5):
            line((-.32+.16*j,.464,3.635),(-.32+.16*j,.506,3.731),.066,.072,"oak")
    # Cantilevered hanging inn sign / lanterns flanking the front arcade.
    for side in (-1,1):
        x=-.62+.608*side
        k.beam((x,-1.345,1.19),(x,-1.862,1.19),.053,.059,"oak")
        k.beam((x,-1.394,.978),(x,-1.685,1.19),.048,.046,"tar")
        lantern(k,x,-1.808,1.18)
    # Warm copper ridge casting and dark iron hoops across pale limestone.
    for j in range(9):
        y=-1.483+j*.365
        k.box((-.62,y,3.342),(.131,.043,.089),"gold" if j%4==0 else "tar")


def market(k):
    # Coping and alternating capstones, a heavy centre boss over the
    # through-aisle, iron stall hangers with warm brass lamps.
    for j in range(11):
        x=(j-5)*.245
        k.beam((x-.121,.671,2.06),(x+.121,.671,2.06),.166,.084,
               "oak" if j%3 else "cut",True)
    for i in (-1,1):
        x=i*1.33
        k.beam((x,.671,1.81),(x,.671,2.157),.085,.092,"cut")
        k.box((x,.671,2.138),(.113,.118,.063),"gold")
        y=-.596-(.091 if i==1 else 0)
        k.box((i*.286,y-.129,.931),(.047,.334,.047),"tar")
        lantern(k,i*.286,y-.268,.903)
        # Two diagonal knees spanning the market's blind gable.
        for j in (-1,1):
            k.beam((i*1.291,.671+j*.404,1.243),(i*1.291,.671,1.712),.052,.044,"oak")


def home(k, role):
    # Narrow end in the rear of each medieval house, split into
    # whitewashed panels with a dark St Andrew's brace.
    x,y,w,d,eave={"house":(-.091,.094,1.31,1.42,1.13),
                  "house_v2":(-.109,.08,1.20,1.31,1.21),
                  "house_v3":(-.107,.076,1.36,1.25,1.19),
                  "house_tier1":(-.086,.088,1.13,1.16,.828),
                  "house_tier3":(-.061,.071,1.43,1.42,1.9)}[role]
    lower={"house_tier3":1.063,"house_tier1":.135}.get(role,.287)
    if role=="house_v2":
        return
    for i in (-1,1):
        k.beam((x+w*.427*i,y+d*.506,lower),(x-w*.427*i,y+d*.506,eave-.07),.059,.056,"oak")
    if role!="house_tier1":
        k.beam((x+.033,y-d*.44,.906),(x+.033,y-d*.669,.906),.036,.045,"tar")
        lantern(k,x+.033,y-d*.641,.899)
