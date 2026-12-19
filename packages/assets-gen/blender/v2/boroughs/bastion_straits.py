"""The imperial round battery and the earlier double wall of the straits."""
from math import cos, sin, tau
from bastion_armory import rack, scorpion
from bastion_battery import Front, battery, hinged, parapet, stair, teeth
from bastion_standards import standard
from byzantine_med import _cupola, _walk


def _lantern(k, x, y, deck):
    """Brick and limestone drums separated by a real open loggia."""
    def ring(r, h):
        return [(x+sin((i-.5)*tau/10)*r,y-cos((i-.5)*tau/10)*r,deck+h) for i in range(10)]
    row = ring(.552,-.008)
    for h,r,m in [(.113,.571,'brick'),(.298,.54,'snow'),(.357,.551,'brick'),
                  (.397,.561,'fossil')]:
        top = ring(r,h)
        k.join(row,top,m)
        row = top
    k.panel(row,'sill')
    posts = ring(.463,.39)
    for p in posts:
        k.drum(p,.052,.049,.444,7,'snow')
        k.drum((*p[:2],deck+.762),.082,.097,.104,7,'chalk')
    k.drum((x,y,deck+.801),.513,.546,.107,10,'brick')
    k.drum((x,y,deck+.893),.546,.552,.077,16,'plaster')
    k.drum((x,y,deck+.966),.552,.461,.126,16,'brick')
    _cupola(k,x,y,deck+1.083,.496,.321,metal='smoke',flutes=9)


def crescent(k):
    plan = [(1.463*sin((i-.5)*tau/12),-1.474*cos((i-.5)*tau/12)) for i in range(12)]
    deck,r = 1.087,.914
    faces = battery(k,plan,[
        (.022,1.,None),(.172,.989,'stone'),(.337,.949,'snow'),(.416,.926,'brick'),
        (.461,.886,'plaster'),(.89,.886,':snow'),(.963,.893,'brick'),(.998,.925,'chalk'),
        (1.036,.928,'wine'),(deck,r,'quarry')
    ],[1,1,0,1,1,1,0,1,1,0,1,1],reveal='brick',arch=True)
    parapet(k,plan,deck,r,'snow',rise=.188,cap='brick')
    for i,f in enumerate(faces):
        if i not in (7,8):
            teeth(k,f,deck+.188,2,'snow','plaster',rise=.173,depth=.152)
        u = .428*f.length
        k.beam(f(u,-.021,.904), f(u,.045,1.023), .066,.086,'chalk')
        if i in (2,9):
            f.hang(k,'byzantine_med',deck+.153,.485,.736)
    hinged(k,faces[6],0.,.082,.417,.741,out=.051,frame='chalk')
    _lantern(k,-.494,.434,deck)
    # A short brick arcade along the shoulder of the lantern. The beams
    # above it are a narrow stone patrol walk rather than another roof.
    _walk(k,[-.061,.35,.763],.567,deck,.32+deck,deck+.613,.047,.153)
    k.box((.361,.671,deck+.668),(.926,.441,.094),'brick')
    k.box((.314,.671,deck+.729),(.848,.393,.053),'chalk')
    for i in range(4):
        k.box((.025+i*.191,.802,deck+.831),(.133,.144,.172),'snow')
    stair(k,Front((-1.,.521),(1.,.521)),deck,.579,.914,.046,.338,.759,8,'stone','chalk')
    rack(k,-.699,-.319,deck,4)
    scorpion(k,-.067,-.551,deck,-.314,.803)


def _house(k,x,y,z,h):
    """Pair of square projecting towers with stepped tooth returns."""
    w,d = .686,.723
    k.box((x,y,z+h*.5),(w,d,h),'snow')
    for v in (.076,.391,.731,.957):
        k.box((x,y,z+h*v),(w+.022,d+.022,.063),'brick')
    for s in (-1,1):
        for q in (.079,.629):
            k.box((x+s*w*.445,y-.041,z+h*q+.132),(.11,d+.106,.212),'chalk')
        for j in (.19,.558):
            u = x+s*.137
            k.box((u,y-d*.5,z+h*j+.055),(.062,.026,.153),'shade')
            k.box((x+s*w*.5,y-.071,z+h*j+.055),(.026,.069,.153),'shade')
    k.box((x,y,z+h+.04),(w+.102,d+.11,.092),'quarry')
    for s in (-1,1):
        for t in (-1,1):
            k.box((x+.257*s,y+.276*t,z+h+.175),(.212,.211,.218),'snow')
            k.box((x+.257*s,y+.276*t,z+h+.282),(.222,.225,.059),'fossil')
    k.box((x,y+.256,z+h+.147),(.441,.146,.126),'brick')
    standard(k,'byzantine_med',(x,y-d*.5-.102,z+h+.064),.365,.616)


def _gin(k):
    """Repair crane. The finished ashlar hangs from both halves of a rope sling."""
    x, y, h = -.458,.747,1.544
    k.drum((x,y,h-.023),.164,.142,.168,8,'stone')
    k.box((x,y,h+.48),(.106,.131,.943),'oak')
    for s in (-1,1):
        k.beam((x+s*.191,y,h),(x+s*.024,y,h+.583),.068,.069,'cut')
    k.beam((x,y+.327,h+.757),(x,y-.979,h+1.066),.089,.107,'oak')
    k.beam((x,y,h+.308),(x,y-.715,h+.981),.076,.077,'cut')
    k.beam((x,y+.222,h+.794),(x,y+.226,h+.51),.037,.037,'tar')
    k.box((x,y+.225,h+.474),(.229,.151,.163),'stone')
    for v in (-.901,.061):
        k.beam((x-.085,y+v,h+.837-.236*v),(x+.085,y+v,h+.837-.236*v),
               .106,.119,'iron',True)
    k.beam((x,y+.061,h+.873),(x,y-.909,h+1.102),.022,.021,'linen')
    end = x,y-.934,h+.599
    k.beam((x,y-.934,h+1.088),end,.022,.022,'cut')
    k.box((x,y-.934,h+.289),(.351,.167,.156),'fossil')
    for s in (-1,1):
        a = x+s*.112
        for t in (-1,1):
            k.beam(end,(a,y-.934+t*.096,h+.346),.022,.022,'oak')
            k.box((a,y-.934+t*.094,h+.268),(.031,.024,.142),'oak')
        k.box((a,y-.934,h+.205),(.022,.211,.028),'oak')


def double_wall(k):
    """Theodosian: two complete masonry circuits and an elevated repair gangway."""
    plan = [(-1.188,-1.372),(1.188,-1.372),(1.446,-1.069),(1.446,1.31),
            (-1.446,1.31),(-1.446,-1.069)]
    deck,r = .789,.944
    faces = battery(k,plan,[
        (.027,1.,None),(.167,.991,'sill'),(.236,.943,'brick'),(.293,.926,'snow'),
        (.668,.926,':snow'),(.741,.947,'brick'),(deck,r,'chalk')
    ],[2,0,2,2,2,0],reveal='brick',arch=True)
    parapet(k,plan,deck,r,'snow',rise=.178,cap='brick')
    for i,n in enumerate((5,1,5,5,5,1)):
        teeth(k,faces[i],deck+.178,n,'snow','chalk',rise=.176,fill=.622)
    hinged(k,faces[0],0.,.052,.362,.632,out=.041,frame='brick')
    # An inner wall stepped back far enough to leave a protected, open ward.
    _house(k,-.94,.433,deck,1.014)
    _house(k,.94,.433,deck,1.327)
    k.box((0.,.839,deck+.284),(2.18,.59,.573),'snow')
    k.box((0.,1.119,deck+.398),(2.24,.068,.091),'brick')
    _walk(k,[-.608,-.207,.207,.608],.119,deck,deck+.362,deck+.652,.036,.163)
    k.box((0.,.549,deck+.701),(1.225,1.064,.116),'brick')
    k.box((0.,.551,deck+.752),(1.243,1.091,.049),'quarry')
    k.box((0.,1.042,deck+.858),(1.224,.153,.187),'snow')
    for i in (-1,0,1):
        k.box((.387*i,1.054,deck+1.021),(.219,.136,.166),'chalk')
    # Broad open stair at the centre. Blocks for the masons still sit at its foot.
    stair(k,Front((-1.,.024),(1.,.024)),deck,0.,.924,-.01,.406,.771,9,'stone','chalk')
    for i in range(5):
        j = i%3
        k.box((.918+.119*(i//3)-j*.022,-.818+.223*j+.012*(i//3),deck+.078+.159*(i//3)),
              (.306,.201,.163),'quarry' if j%2 else 'fossil')
    rack(k,-.896,-.404,deck,4)
    _gin(k)
