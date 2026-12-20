"""Cross-vaulted communal grain stores below the horse road and elm walk.

The upper street is finished at z=2.60; its two approaches, parapets and
everything above the turf are built separately. Negative Y is the market.
"""
from math import pi, sin, cos

from ford_granary_goods import BOTH, lathe, stock, hoist, shop
from ford_granary_patina import border, colors, fringe, hanging_basket, lantern, rack
from ford_granary_shed import compact
from ford_granary_stone import buttress, vault


def street(k,elm):
    # Break up the walk edge without putting any terrain above street level.
    k.box((0,0,2.455),(15.96,3.183,.219),'stone')
    for s in BOTH:
        k.box((0,s*1.639,2.557),(16,.122,.086),'cut' if elm else 'chalk')
    def course(i):
        x=i*.5-8
        return [(x,y,2.6) for y in (
            -1.578,-.812+.038*sin(1.73*i),.81+.055*cos(2.47*i),1.578)]
    for i in range(32):
        a,b=course(i),course(i+1)
        for j in range(3):
            k.panel([a[j],b[j],b[j+1],a[j+1]],'chalk' if j==1 else 'turf')
        if i in (0,31):
            p,q=(a[0],a[-1]) if not i else (b[-1],b[0])
            k.panel([p,q,(*q[:2],2.35),(*p[:2],2.35)],'stone')


def gate(k,elm,fourth):
    vault(k,0,-1.462,1.462,1.49,1.663,.653,19,True)
    for s in BOTH:
        x=s*1.647
        k.box((x,0,1.183),(.32,2.928,2.366),'stone')
        for y in (-1.481,1.481):
            for j in range(6):
                k.box((x,y,.135+j*.27),(.353,.235,.265),
                      'chalk' if (j%3==1 or elm) else 'stone')
            k.box((x,y,.141),(.424,.32,.282),'stone')
            k.box((x,y,1.619),(.418,.331,.148),'chalk')
            k.box((x,y,1.499),(.381,.271,.099),'cut' if not fourth else 'gold')
    # Receding courses across the dark barrel reveal its depth in oblique view.
    for y in (-.79,.79):
        for n in range(13):
            p,q=[(1.483*cos(t*pi/13),y,1.682+.652*sin(t*pi/13)) for t in (n,n+1)]
            k.beam(p,q,.128,.049,'stone')
        for s in BOTH:
            k.box((s*1.49,y,.835),(.106,.125,1.67),'stone')


def lamp(k,x,y,z):
    k.beam((x,y,z-.271),(x,y,z),.026,.026,'tar')
    lathe(k,x,y,z-.452,[(0,.056,None),(.045,.113,'tar'),(.214,.097,'gold'),
                        (.233,.121,'tar'),(.292,.046,'cut')],6)


def back(k,x,w,elm,fourth):
    # Recessed dark sliding doors on the market side; shuttered store
    # windows set into the lighter wall on the quiet side.
    k.box((x,.607,1.236),(w,1.56,2.303),'plaster' if elm else 'stone')
    k.box((x,-.187,1.192),(w-.05,.085,2.164),'shade')
    k.box((x,-.261,1.036),(w*.742,.094,1.912),'tar')
    k.box((x,-.316,.882),(w*.687,.036,.133),'oak')
    k.box((x,1.39,1.296),(w*.515,.061,.886),'shade')
    for s in BOTH:
        k.box((x,1.443,1.296+s*.464),(w*.645,.124,.108),'chalk' if fourth else 'cut')
        k.box((x+s*w*.221,1.43,1.296),(w*.12,.089,.857),'oak')
        k.box((x+s*w*.072,1.426,1.292),(.044,.055,.866),'cut')
    if not fourth:
        k.box((x,1.392,.462),(w,.115,.124),'oak')
        for s in BOTH:
            k.beam((x+s*w*.477,1.417,1.647),(x+s*w*.137,1.417,2.31),.095,.117,'oak')


def oak_frame(k,x):
    k.box((x,-1.24,.204),(.314,.334,.408),'stone')
    k.box((x,-1.24,.432),(.262,.28,.104),'chalk')
    k.box((x,-1.24,1.375),(.172,.19,1.862),'oak')
    k.box((x,-1.24,1.27),(.213,.235,.103),'cut')
    k.box((x,-1.24,2.117),(.291,.27,.14),'cut')
    k.box((x,-.079,2.233),(.194,3.082,.184),'oak')
    k.beam((x,-1.237,1.383),(x,-.563,2.21),.105,.109,'cut')


def awning(k,x,w):
    # A sloping tiled pent roof below the timber-clad raised granary.
    k.box((x,-.736,1.948),(w-.014,.983,.793),'honey' if x<-3 else 'plaster')
    k.box((x,-1.25,2.013),(w*.494,.087,.482),'shade')
    for s in BOTH:
        k.box((x+s*w*.142,-1.298,2.03),(.203,.079,.463),'cut')
        k.beam((x+s*w*.263,-1.242,1.733),(x+s*w*.439,-1.242,2.25),.077,.09,'oak')
    a,b=x-w*.492,x+w*.492
    k.extrude([(a,-1.668,1.359),(b,-1.668,1.359),
               (b,-1.047,1.756),(a,-1.047,1.756)],(0,-.016,.085),
              'moss_tile' if cos(x)>0 else 'umber_tile')
    k.box((x,-1.646,1.348),(w,.098,.114),'tar')
    k.box((x,-1.672,1.399),(w,.053,.037),'cut')
    for s in BOTH:
        k.beam((x+s*w*.479,-1.655,1.42),(x+s*w*.479,-1.085,1.797),.084,.098,'oak')


def forks(k,x,w,carved):
    # Two knee braces meet at the same post. The mature arcade replaces
    # the simple elbow with a swept ivory rib and a narrow gilt reveal.
    for s in BOTH:
        if not carved:
            k.beam((x+s*w*.489,-1.242,1.34),(x+s*w*.214,-1.242,2.18),.126,.117,'cut')
            k.beam((x+s*w*.33,-1.244,1.815),(x,-1.244,2.201),.103,.098,'oak')
            continue
        profile=[(.491,1.075),(.421,1.55),(.32,1.904),(.198,2.118),(0,2.283)]
        for (u,h),(v,t) in zip(profile,profile[1:]):
            a=x+s*u*w
            b=x+s*v*w
            face=[(a,-1.14,h),(b,-1.14,t),(b,-1.14,t+.128),(a,-1.14,h+.167)]
            k.extrude(face if s<0 else face[::-1],(0,-.273,0),'chalk')
            k.beam((a,-1.419,h+.067),(b,-1.419,t+.067),.033,.032,'gold')
        k.beam((x+s*w*.441,-1.233,1.685),(x+s*w*.367,-1.233,2.323),.099,.106,'cut')
    k.box((x,-1.242,2.301),(w,.222,.169),'oak')
    if carved:
        k.box((x,-1.392,2.371),(w,.119,.083),'chalk')


def wing(k,sign,elm,fourth):
    start,end=1.69,7.709
    count=3 if fourth else 4
    w=(end-start)/count
    center=sign*(start+end)*.5
    fortress=fourth and not elm
    k.box((center,0,.067),(6.48,3.053,.134),'stone')
    k.box((center,1.421,2.298),(6.453,.244,.203),'chalk' if fourth else 'oak')
    k.box((center,-1.386,2.399),(6.424,.336,.174),'chalk' if fourth else 'tar')
    for i in range(count+1):
        x=sign*(start+i*w)
        k.box((x,1.314,1.197),(.332 if fourth else .18,.415,2.343),'stone' if fourth else 'oak')
        if fortress:
            buttress(k,x,gate=i==0)
            if i==1 or (i==2 and sign>0):
                colors(k,x,-1.832,2.405,.573,1.245+.065*sin(x))
            elif i<count:
                lantern(k,x,-2.011,2.322)
            if i>0:
                border(k,x-sign*.334,-2.261,.79 if i%2 else 1.364,i)
            else:
                border(k,x+sign*.429,-2.23,.507,i)
        else:
            oak_frame(k,x)
            if i>0 and (elm or i%2):
                border(k,x-.113*sign,-1.542,.485 if i%2 else .663,i,elm)
            if i==0 or fourth:
                buttress(k,x,gate=i==0,short=True)
        if i==count:
            k.box((x,.131,1.237),(.198,2.35,2.285),'stone' if fourth else 'plaster')
            k.box((x,0,.266),(.359,2.754,.265),'stone')
            if not fourth:
                for s in BOTH:
                    k.beam((x+s*.114,-1.193,.46),(x+s*.114,1.165,2.218),.101,.131,'oak')
            break
        x+=sign*w*.5
        n=i+(0 if sign<0 else 5)
        back(k,x,w,elm,fourth)
        k.box((x,-1.471,.111),(w-.012,.209,.126),'chalk' if fourth else 'stone')
        if fortress:
            vault(k,x,-1.365,-.149,.851,1.09,.942,11)
        else:
            forks(k,x,w,fourth)
            if not elm and i!=1:
                awning(k,x,w)
            elif i==1 and not fourth:
                hoist(k,x)
            elif elm and (i==2 or n%2==1):
                hanging_basket(k,x,2.281,n)
            elif i%2==0:
                lamp(k,x,-1.25,2.271)
            if i==(2 if not fourth else 1):
                colors(k,x-sign*w*.48,-1.51,2.311,.357,.864 if elm else .636)
        if fourth and elm:
            shop(k,x,n)
        else:
            if fortress or elm or i==1:
                rack(k,x,w,n,fortress)
            stock(k,x,-1.028 if fourth else -.872,.138,n)
            if fourth:
                lathe(k,x+.597*sign,-.682,.138,[(0,.127,None),(.32,.165,'clay'),
                      (.501,.091,'clay'),(.544,.101,'cut')],7)


def build(k,stage):
    if stage=='II':
        compact(k)
        for x in (-7.327,-3.347,4.23,7.29):
            border(k,x,-1.294,.646,int(abs(x)))
        return
    age,path=stage.split('-')
    elm=path=='Elm'
    fourth=age=='IV'
    street(k,elm)
    fringe(k,elm,fourth)
    gate(k,elm,fourth)
    for sign in BOTH:
        wing(k,sign,elm,fourth)
