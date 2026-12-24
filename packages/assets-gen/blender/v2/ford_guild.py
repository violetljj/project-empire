"""Hearthford homes and public lots. Bake colour, courses and joinery once."""
from math import sin, pi
import numpy as np
from aegis_keel_dyes import INDEX
from ford_river_kit import lathe
from artisan_civic import Kit


# Roof swatch substitutions, sunlight on tiles, and mineral wash of the infill.
# Preserve secondary roof materials (particularly the vintner's pressing shed).
TRADES = {
    'malt':    ({'umber_tile':'clay'},    (1.02,.85,.72), (1.02,.90,.75)),
    'flax':    ({},                       (.63,.85,1.25), (.75,.96,1.09)),
    'potter':  ({},                       (1.18,.70,.58), (1.13,.69,.50)),
    'thatcher':({},                       (1.16,1.01,.69), (1.04,.99,.87)),
    'oriel':   ({'slate':'copper'},       (.41,1.08,1.02), (.85,1.04,.98)),
    'vintner': ({},                       (.76,.87,.70), (1.09,.72,.73)),
    'inn':     ({'moss_tile':'copper'},   (.61,.77,.97), (1.10,.89,.72)),
    'baker':   ({'umber_tile':'clay'},    (1.20,.78,.74), (1.07,.91,.79)),
    'weaver':  ({'moss_tile':'slate'},    (.55,.97,1.12), (.69,.94,1.12)),
    'grower':  ({'moss_tile':'copper'},   (.69,.96,.53), (1.03,.95,.68)),
    'hall-hamlet': ({}, (.87,.89,.82), (1.07,.94,.81)),
    'hall-league': ({}, (1.06,.90,.81), (1.07,.96,.86)),
    'hall-elm':    ({}, (.81,.95,1.04), (.96,.99,1.02)),
    'hall-elm-royal': ({}, (.80,.94,1.04), (1.01,1.03,1.06)),
    'hall-spur':   ({}, (.79,.81,.94), (1.03,.90,.81)),
    'hall-spur-royal': ({}, (.73,.80,.96), (1.08,.94,.82)),
    'market':      ({}, (.86,.91,.95), (1.07,.99,.94)),
    'weigh':       ({}, (1.,.95,.90), (1.,.94,.83)),
    'blacksmith':  ({}, (.76,.78,.86), (.93,.81,.74)),
}


class House(Kit):
    """Keep the bake intact, then strip triangles wholly inside solid timbers."""
    def __init__(self,trade):
        super().__init__()
        self.trade=trade
        self.solids=[]

    def beam(self,a,b,width,depth,mat,bevel=False):
        first=len(self.verts)
        super().beam(a,b,width,depth,mat,bevel)
        if not bevel and mat!='team':
            # Kit.extrude writes the reversed heel, then the opposite end.
            self.solids.append([first+i for i in (3,2,0,4)])

    def exterior(self,v,f):
        # Work after fit + shop_plinth: these may shear slanted timbers.
        # Triangle inside one convex solid iff all three corners are inside
        # that same solid. Keep touching faces, cloth and alpha cards.
        p=v[:,:3]
        buried=np.zeros(len(f),dtype=bool)
        for origin,x,y,z in p[self.solids]:
            basis=np.array([x-origin,y-origin,z-origin])
            local=(p-origin) @ np.linalg.inv(basis)
            inside=np.all((local>1e-5)&(local<1-1e-5),axis=1)
            buried |= np.all(inside[f],axis=1)
        return f[~buried | (v[f[:,0],14]!=0)]


def finish(k, v, ids, rgb):
    """Lay the tile sheet continuously across bent rafters, not once per quad.

    Work in final glTF coordinates. A common axis per pitch makes the course
    cross the face seams. The down vector includes run and drop so even a
    very shallow eave has relief. Stay inside the original atlas guard band.
    """
    _, sun, wash = TRADES[k.trade]
    # Offset the shared patches of lichen between trades and opposite slopes.
    rng = np.random.default_rng(sum(map(ord,k.trade)))
    body = v[:,14] == 0
    roof = body & np.isin(ids, [INDEX[m] for m in ('clay','slate','moss_tile','umber_tile','copper','reed')])
    wall = body & np.isin(ids, [INDEX[m] for m in ('lime','plaster','honey')])
    frame = body & np.isin(ids, [INDEX[m] for m in ('oak','tar','oxblood')])
    x, up, z = v[:,:3].T
    if k.trade=='blacksmith':
        # Soot on the stone stack, strongest immediately below the flue.
        stone = body & np.isin(ids,[INDEX[m] for m in ('sill','fossil','stone','quarry')])
        ash=np.clip((up[stone]-.71)*.36,0,.84)
        rgb[stone] *= 1.08-ash[:,None]*[.82,.81,.75]
    if k.trade in ('market','weigh'):
        # Keep the scalloped bays in linen and madder, not team blue.
        rgb[body & (ids==INDEX['madder'])] *= [.87,.78,.75]
        rgb[body & (ids==INDEX['linen'])] *= [1.06,1.04,.99]
        return
    normal = v[:,3:6]
    horizontal = normal[:,[0,2]]
    facet = np.argmax(abs(horizontal), axis=1)
    for axis in (0,1):
        for sign in (-1,1):
            slope = (roof & (facet==axis) & (horizontal[:,axis]*sign>.19)
                     & (normal[:,1]>.22) & (up>.58))
            if not slope.any():
                continue
            # Tangent is world up cross the outward normal, as on the keel.
            along = -z if axis==0 else x
            run = x if axis==0 else z
            uv = np.column_stack((along*sign, (run*sign-up)*.7071))[slope]
            extent = np.ptp(uv, axis=0)
            scale = np.minimum(.88/np.maximum(.001,extent), [.46,.42])
            cell = np.column_stack((ids[slope]%6, ids[slope]//6))
            margin = .44-.5*extent*scale
            shift = rng.uniform(-1.,1.,2)*margin
            v[slope,6:8] = (cell+.5+shift+(uv-uv.min(0)-.5*extent)*scale)/6
            # Sun-bleached shoulders, cooler damp skirt under the last courses.
            wet = np.clip((uv[:,1]-uv[:,1].min())/max(.01,extent[1]),0,1)**2
            rgb[slope] *= sun*(1.18-wet[:,None]*[.57,.46,.35])
    # Deep structural timber against lime, with a thin band of warmer bounce
    # above the splash line. Do not dye team cloth, flower cards or limestone.
    recess = np.clip(1-v[:,15],0,.7)
    rgb[wall] *= wash*(1.14-recess[wall,None]*[.66,.55,.38])
    rgb[frame] *= [.78,.66,.61]
    rgb[body & (ids==INDEX['cut'])] *= [1.15,.97,.77]


def loft(k, tile, run, span, turn, width):
    """Capped ridge and a projecting dormer on just the occupied slopes."""
    trade = k.trade
    if width < 1.04 or trade.startswith('hall-') or trade=='blacksmith':
        return
    cap = 'jade' if trade in ('inn','weaver') else 'oxblood'
    # The core beam is already in the roof. Roll a sheet over it and crimp
    # raised bands at the joints, below the existing swept-up endpoints.
    def crest(u, v, lift):
        x,y,z = tile(u,0)
        return (x,y-v,z+lift) if turn else (x+v,y,z+lift)
    def sheet(a,b,w,h,key):
        section=[(-w,-.012),(-w*.75,h),(w*.75,h),(w,-.012)]
        for left,right in zip(section,section[1:]):
            k.panel([crest(a,*left),crest(a,*right),crest(b,*right),crest(b,*left)],key)
    for i in range(7):
        u = -.84 + i*.24
        a,b = u+.007,u+.236
        sheet(a,b,.063,.042,cap)
        sheet(u,u+.019,.069,.048,'gold' if i%3==0 else 'cut')
    openings = {'malt':[.01], 'flax':[-.41], 'baker':[-.49,.43], 'weaver':[-.24], 'inn':[-.39]}
    for center in openings.get(trade,[]):
        # Local +u follows the ridge, +v runs downhill to the street. Set
        # the sill in the roof itself; the far end dies under the main pitch.
        u = center*run
        r = {'inn':.158, 'baker':.165, 'malt':.261}.get(trade,.19)
        front = span*.704
        bottom = tile(center,.704)[2]-.047
        sill = bottom+.087
        top = sill+.223
        def point(a,b,h):
            x,y,_ = tile((u+a)/run,(front-b)/span)
            return (x,y,h)
        def bar(a,b,w,d,key):
            k.beam(point(*a),point(*b),w,d,key)
        back = front*.94
        # +b points uphill. The front of the dormer faces downhill.
        rise = .125 if trade=='malt' else .155
        profile = [point(a,0,h) for a,h in
                   [(-r,bottom),(r,bottom),(r,top),(0,top+rise),(-r,top)]]
        k.extrude(profile[::-1],(0,back,0) if turn else (-back,0,0),'lime')
        for side in (-1,1):
            bar((r*side,-.012,bottom),(r*side,-.012,top),.049,.047,'tar')
            bar(((r+.047)*side,-.067,top-.016),(0,-.067,top+rise+.023),.058,.057,'cut')
            # Continue the host tile and ridge colours right up to the valley.
            # Let the return climb towards the ridge, not end in a flat box.
            dye='clay' if trade in ('malt','baker') else 'slate'
            q = [point(a,b,h) for a,h,b in
                 [(0,top+rise+.023,-.06),((r+.046)*side,top-.014,-.06),
                  ((r+.046)*side,top+.045,back),(0,top+rise+.082,back)]]
            k.extrude(q[::side],(0,0,.029),dye)
            # Fold a lead apron across the junction. Follow the same sampled
            # rafter as the large roof so the stepped edge sits on the tiles.
            def flashing(a,b,lift):
                h=tile((u+a)/run,(front-b)/span)[2]
                return point(a,b,h+lift)
            for f,g in [(-.05,.13),(.13,.31)]:
                a,b=side*(r-.012),side*(r+.059)
                k.panel([flashing(a,f,.056),flashing(b,f,.024),
                         flashing(b,g,.024),flashing(a,g,.056)][::side],'tar')
        bar((0,-.072,top+rise+.042),(0,back,top+rise+.101),.048,.043,'oxblood')
        bar((-r-.023,-.024,sill-.019),(r+.023,-.024,sill-.019),.076,.048,'cut')
        bar((-r,-.023,top),(r,-.023,top),.036,.042,'oak')
        bar((-r-.053,-.053,sill-.057),(r+.053,-.053,sill-.057),.096,.045,'tar')
        k.panel([point(a,-.008,h) for a,h in
                 [(-r,sill),(r,sill),(r,top),(-r,top)]],'shade')
        if trade in ('malt','baker'):
            for j in range(3):
                h = sill+.034+j*.064
                bar((-r,-.027,h),(r,-.027,h),.05,.029,'oak')
        else:
            for j in (-1,0,1):
                bar((j*r*.49,-.019,sill),(j*r*.49,-.019,top),.025,.024,'gold')
            bar((-r,-.026,top-.082),(r,-.026,top-.082),.028,.022,'cut')


def valance(k,x,w,y,z,keys):
    """Bound scallops for the bread counter; pointed tabs on dyed linen."""
    for i,key in enumerate(keys):
        x0 = x+w*(i/len(keys)-.5)
        def hem(t):
            return (x0+w*t/len(keys), y-.012, z-.074-.066*sin(t*pi))
        ts = (0,.25,.5,.75,1) if k.trade=='baker' else (0,.5,1)
        edge = [hem(t) for t in ts]
        # Fold the fabric over the rail rather than adding a separate material.
        k.panel([*edge,(edge[-1][0],y-.012,z),(x0,y-.012,z)],key)
        for a,b in zip(edge,edge[1:]):
            k.panel([a[:2]+(a[2]-.016,),b[:2]+(b[2]-.016,),b,a],'gold')


def croft_details(k,wool):
    """Clay vessels drying above the bench; a straw comb tied across the thatch."""
    if not wool:
        # Hollow-necked thrown jars, with a contrasting glazed lip.
        for x,r,key in [(.213,.092,'jade'),(.439,.111,'clay'),(.692,.083,'oxblood')]:
            profile=[(.54,0.),(1.,.69),(.94,1.02),(.49,1.33),(.57,1.51),(.05,1.42)]
            lathe(k,x,-.957,.396,[(a*r,b*r) for a,b in profile],[key,key,key,'gold','shade'],8)
        for z,depth in [(1.84,.041),(1.934,.086)]:
            k.box((.639,.289,z),(.289,.313,depth),'oxblood')
    else:
        for i in range(8):
            x = -.98+i*.274
            h = 1.814+.084*abs(x)**2
            for s in (-1,1):
                k.beam((x-.137,-.328*s,h-.227),(x+.137,-.328*s,h-.227),.043,.047,'cut')
                k.beam((x,-.34*s,h-.234),(x,.073*s,h+.073),.054,.045,'oxblood')
