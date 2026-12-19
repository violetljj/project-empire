"""Open timber gates. Even over the boards a full ±.345 clears 1.2 m.

The shoulders of the frame meet the palisade ledgers; the leaves stand
against the inside returns, not across a path already marked walkable.
"""
from works import spindle


def jambs(k, style, stock):
    """Shouldered jambs, iron pintles, leaves pinned back and a field-side prop."""
    wood = 'oxblood' if style=='east_asia' else 'tar' if style=='ironforge_guild' else 'oak'
    for s in (-1,1):
        x=.426*s
        k.box((x,0.,.6825),(.148,.292,1.321),wood)
        k.box((.423*s,0.,.099),(.150,.351,.181),stock.shoe)
        k.box((.423*s,0.,.203),(.151,.33,.047),stock.clasp)
        k.box((.423*s,0.,.828),(.15,.327,.089),'team')
        k.box((.423*s,0.,1.201),(.148,.356,.115),stock.rails)
        k.beam((x,-.391,.025),(x,-.119,.743),.079,.091,'tar' if wood=='oak' else 'oak')
        k.box((x,-.389,.068),(.139,.143,.111),stock.shoe)
        # Paired knees support the projecting guard beam.
        k.beam((x,-.125,.907),(x,-.219,1.285),.08,.073,stock.rails)
        k.beam((x,.127,1.11),(x,.228,1.285),.071,.075,stock.rails)
        # Doors turn into the rear court. Use narrow vertical boards rather
        # than one plate, with different brace angles on the two hinges.
        for j in range(3):
            k.box((s*.394,.194+j*.115,.596),(.059,.113,1.07-.011*j),
                  'oak' if j!=1 else 'cut')
        for z in (.217,.924):
            k.box((s*.366,.307,z),(.029,.358,.069),'iron')
            k.box((s*.415,.162,z),(.106,.079,.111),stock.clasp)
            k.box((s*.356,.43,z),(.019,.031,.032),'gold' if stock.clasp=='gold' else 'cut')
        k.beam((s*.365,.187,.245),(s*.365,.424,.902),.022,.049,'tar')
        k.box((x,.469,.119),(.093,.054,.101),'iron')
        k.box((x,.457,.064),(.113,.074,.098),'sill')
    # Worn timber across the threshold; the lintel is visible below the hood.
    for j in range(5):
        k.box((0.,(j-2)*.137,.028),(.697,.134,.027 if j%2 else .024),'oak' if j!=2 else 'tar')


def head(k, stock, face, fillet):
    """A continuous lintel, double-sided colours and two tenons per face."""
    k.box((0.,0.,1.072),(.985,.309,.137),stock.rails)
    k.box((0.,0.,1.171),(.978,.344,.112),face)
    k.box((0.,0.,1.226),(.992,.384,.05),fillet)
    for s in (-1,1):
        k.box((.419*s,0.,1.133),(.131,.482,.093),stock.rails)
        k.box((.291*s,0.,1.084),(.057,.339,.178),stock.clasp)
        k.box((.291*s,0.,1.057),(.028,.357,.038),'cut')
        k.box((0.,.18*s,1.148),(.459,.026,.104),'team')
        for t in (-1,1):
            k.box((.219*t,.186*s,1.149),(.033,.031,.126),fillet)


def split_roof(k, rise, dip, sweep, tile, crown):
    """Three lapped courses on each face, lips turned up on the jade roof."""
    z = 1.244
    def point(u, v, extra=0.):
        t=abs(v)
        return (u*(.401+.073*t), v*.274,
                z+rise*(1.-t)*(1.-dip*t)+sweep*u*u*(.373+.627*t)+extra)
    n=3 if sweep>.08 else 2 if sweep else 1
    for side in (-1,1):
        for i in range(3):
            a,b=side*i/3,side*(i+1)/3
            for j in range(n):
                u,v=2*j/n-1,2*(j+1)/n-1
                q=[point(u,a),point(v,a),point(v,b,.014),point(u,b,.014)][::side]
                k.sheet(q,tile)
                k.panel([point(u,b),point(u,b,.014),point(v,b,.014),point(v,b)][::side],'tar')
                if i==2:
                    k.beam(point(u,b),point(v,b),.032,.057,crown)
            for t in (-1,1):
                base=(.477*t,0.,1.216)
                k.sheet([base,point(t,a),point(t,b)],'oak')
                k.beam(point(t,a),point(t,b),.034,.043,crown if i==2 else 'tar')
    for j in range(n):
        u,v=2*j/n-1,2*(j+1)/n-1
        k.beam(point(u,0.,.019),point(v,0.,.019),.058,.067,crown)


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
    k.verts[start:] = [(x,y,1.247+(z-1.)*.600) for x,y,z in k.verts[start:]]
