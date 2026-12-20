"""Open timber gates. Even over the boards a full ±.345 clears 1.2 m.

The shoulders of the frame meet the palisade ledgers; the leaves stand
against the inside returns, not across a path already marked walkable.
"""
from math import sin

from picket_joinery import leaf, pin, timber
from rampart_bond import block
from works import spindle


def jambs(k, style, stock):
    """Three hewn baulks, a splayed raking prop and a pair of shouldered knees."""
    wood = 'oxblood' if style=='east_asia' else 'tar' if style=='ironforge_guild' else 'oak'
    iron = 'iron' if stock.clasp in ('linen','reed','tar') else stock.clasp
    for s in (-1,1):
        x = .426*s
        # The three baulks butt through at x=±.5. Chamfer the cheeks to
        # leave narrow dark channels on the exposed return.
        timber(k,(x,0.,.019),(x,0.,1.35),.148,.145,wood)
        for side in (-1,1):
            y = .115*side
            timber(k,(.436*s,y,.019),(.436*s,y,1.37),.128,.094,wood,.011)
            pin(k,(x,side*.154,.832),side,.027,.044,'iron')
        h = stock.shoe
        u,v=sorted((.348*s,.497*s))
        block(k,u,v,.014,.187,.388,.332,h,wear=.013)
        block(k,u-.0015,v+.0015,.181,.227,.349,.367,stock.clasp)
        # An open U fixed through the inner reveal. A solid ring would
        # flicker through the post and show blue slivers on the cut end.
        band = [(.347,-.179),(.481,-.179),(.493,-.167),(.493,-.15),(.366,-.15),
                (.366,.15),(.493,.15),(.493,.167),(.481,.179),(.347,.179)]
        k.extrude([(s*a,b,.774) for a,b in band][::s], (0.,0.,.112),'team')
        block(k,u,v,1.171,1.249,.318,.428,stock.rails)
        timber(k,(x,-.395,.066),(x,-.133,.786),.089,.099,'tar' if wood=='oak' else 'oak')
        block(k,x-.071,x+.071,.015,.129,.169,.123,h,y=-.384)
        timber(k,(x,-.358,.161),(x,-.339,.214),.121,.113,iron)
        pin(k,(s*.484,-.348,.188),s,.018,.013,'cut','x')
        timber(k,(x,-.145,.939),(x,-.247,1.311),.094,.085,stock.rails)
        timber(k,(x, .141,1.09),(x,.242,1.314),.083,.082,stock.rails)
        # Four planks folded back on real pintles. The outside strap and
        # brace show from the end of the curtain; the inner face clears carts.
        leaf(k,s,.155,.481,.064,1.082,.393,'iron',iron)
        timber(k,(s*.421,.189,.231),(s*.421,.456,.948),.028,.052,stock.rails,.004)
        for z in (.192,.987):
            k.box((s*.424,.32,z),(.033,.316,.064),'iron')
            for y in (.215,.441):
                pin(k,(s*.439,y,z),s,.015,.012,'cut','x')
        block(k,x-.063,x+.063,.015,.098,.101,.076,'sill',y=.448)
        k.box((x,.462,.127),(.079,.046,.087),'iron')
    for j in range(5):
        y = (j-2)*.138
        timber(k,(-.35,y,.028),(.35,y,.028),.136,.027 if j%2 else .024,
               'oak' if j!=2 else 'tar',.005)


def head(k, stock, face, fillet):
    """Through-beam cut to receive the ends of the two guard joists."""
    timber(k,(-.494,0.,1.072),(.494,0.,1.072),.309,.137,stock.rails)
    timber(k,(-.489,0.,1.171),(.489,0.,1.171),.344,.112,face)
    timber(k,(-.496,0.,1.226),(.496,0.,1.226),.384,.05,fillet)
    for s in (-1,1):
        timber(k,(s*.414,-.263,1.127),(s*.414,.263,1.127),.131,.112,stock.rails)
        timber(k,(s*.291,0.,.999),(s*.291,0.,1.173),.062,.351,stock.clasp)
        pin(k,(.291,.175*s,1.068),s,.024,.019,'cut')
        pin(k,(-.291,.175*s,1.068),s,.024,.019,'cut')
        timber(k,(-.226,.18*s,1.148),(.226,.18*s,1.148),.026,.104,'team')
        for t in (-1,1):
            k.box((.219*t,.186*s,1.149),(.033,.031,.126),fillet)


def split_roof(k, rise, dip, sweep, tile, crown):
    """Split shakes or fired tiles. Offset the laps between courses so no
    full-length dark straight line runs from the eaves to the ridge."""
    def point(u, v, extra=0.):
        t = abs(v)
        return (u*(.401+.073*t), v*.283,
                1.244+rise*(1.-t)*(1.-dip*t)+sweep*u*u*(.373+.627*t)+extra)
    n = 8 if tile=='jade' else 6
    for side in (-1,1):
        for i in range(3):
            a,b=side*i/3,side*(i+1)/3
            cuts=[-1.] + [2*(j-.42*(i%2))/n-1. for j in range(1,n+i%2)] + [1.]
            for j,(u,v) in enumerate(zip(cuts,cuts[1:])):
                edge=.018+.005*sin(i*11+j*4.7)
                top = [point(u,a),point(v,a),point(v,b,edge),point(u,b,edge)]
                # The lower course shows below the lip, in the shadow of
                # the next. A slight front notch separates adjacent shakes.
                k.sheet(top[::side],tile)
                k.panel([point(u,b),point(u,b,edge),point(v,b,edge),point(v,b)][::side],'tar')
                if j:
                    k.beam(point(u,a,.006),point(u,b,edge),.013,.014,tile)
                if i==2:
                    k.beam(point(u,b),point(v,b),.033,.054,crown)
            for t in (-1,1):
                base=(.477*t,0.,1.216)
                k.sheet([base,point(t,a),point(t,b)],'oak')
                timber(k,point(t,a,.009),point(t,b,.018),.039,.053,crown if i==2 else 'tar')
        for u in (-.722,-.316,.31,.708):
            timber(k,point(u,side*.613,-.044),point(u,side,-.036),.037,.057,'oak')
    splits = 4 if sweep else 1
    for j in range(splits):
        u,v=2*j/splits-1,2*(j+1)/splits-1
        timber(k,point(u,0.,.019),point(v,0.,.019),.071,.078,crown)


def west(k, stock):
    head(k,stock,'tar','oak')
    split_roof(k,.219,.105,0.,'coal','tar')
    for s in (-1,1):
        # Short converging iron plates carry a central hinge nail.
        for t in (-1,1):
            k.beam((.197*t,.196*s,1.178),(.068*t,.198*s,1.124),.016,.025,'sill')
        spindle(k,(0.,.205*s,1.148),.049,.038,'iron','y','gold',7)


def eastern(k, stock):
    head(k,stock,'oxblood','tar')
    split_roof(k,.219,.523,.092,'jade','oxblood')
    for s in (-1,1):
        k.beam((.319*s,0.,1.493),(.471*s,0.,1.561),.056,.052,'gold')
        k.box((.407*s,0.,1.197),(.131,.511,.047),'cut')
        k.box((.407*s,0.,1.239),(.159,.53,.048),'oxblood')
        k.box((0.,.197*s,1.143),(.102,.021,.138),'tar')
        k.box((0.,.207*s,1.147),(.061,.021,.086),'gold')


def north(k, stock):
    head(k,stock,'oak','cut')
    split_roof(k,.17,.19,.052,'tar','oak')
    # A single double-headed boss rivets the two faces to the lintel.
    spindle(k,(0.,0.,1.146),.105,.454,'tar','y','cut',10)
    spindle(k,(0.,0.,1.146),.085,.487,'oak','y','team',10)
    spindle(k,(0.,0.,1.146),.036,.543,'iron','y','gold',7)
    for s in (-1,1):
        k.beam((.287*s,0.,1.361),(.473*s,0.,1.556),.068,.058,'cut')
        k.beam((.462*s,0.,1.542),(.385*s,0.,1.518),.045,.034,'tar')
        for t in (-1,1):
            k.beam((.273*t,.195*s,1.096),(.389*t,.195*s,1.189),.033,.033,'tar')


def portcullis(k):
    """A raised, riveted comb and two pinion housings, not a closed grille."""
    k.box((0.,0.,1.243),(.981,.321,.196),'oak')
    k.box((0.,0.,1.169),(.965,.349,.073),'iron')
    k.box((0.,0.,1.332),(.991,.355,.056),'iron')
    for i in range(7):
        u=(i-3)*.102
        k.box((u,0.,1.106),(.048,.083,.153),'tar')
        k.drum((u,0.,.994),.009,.047,.058,4,'iron')
    for s in (-1,1):
        k.box((.431*s,0.,1.172),(.131,.411,.352),'iron')
        k.box((.431*s,0.,1.082),(.112,.465,.053),'gold')
        k.box((.431*s,0.,1.304),(.137,.442,.072),'gold')
        k.box((0.,.173*s,1.248),(.429,.038,.126),'team')
        for t in (-1,1):
            u=.317*t
            spindle(k,(u,.188*s,1.253),.106,.047,'sill','y','iron',9)
            spindle(k,(u,.218*s,1.253),.041,.043,'iron','y','gold',7)
            k.beam((u-.059,.215*s,1.175),(u+.059,.215*s,1.333),.022,.019,'iron')
    k.box((0.,0.,1.363),(.913,.429,.055),'tar')
    k.roof((0.,0.,1.373),.943,.468,.167,'slate','iron',hip=.109)


def portal(k, style, stock):
    jambs(k,style,stock)
    start=len(k.verts)
    if style=='west_europe':
        west(k,stock)
    elif style=='nordic_viking':
        north(k,stock)
    elif style=='east_asia':
        eastern(k,stock)
    elif style=='ironforge_guild':
        portcullis(k)
    elif style=='steppe_nomad':
        from picket_south import felt
        head(k,stock,'oak','cut')
        felt(k)
    elif style=='meso_sun':
        from picket_south import sun
        head(k,stock,'turquoise','cut')
        sun(k)
    else:
        from picket_south import arch
        arch(k,stock,style=='byzantine_med')
    # The carved heads below their eaves use a common 1 m spring line in
    # their local patterns. Lift the lintel above the cart, and keep the
    # head shallow when five adjacent spans repeat across the same road.
    k.verts[start:] = [(x,y,1.247+(z-1.)*.668) for x,y,z in k.verts[start:]]
