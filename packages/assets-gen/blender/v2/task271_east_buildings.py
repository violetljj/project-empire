"""Xuanyao ward threshold and a commoner's tile house. The street faces -Y."""

from building_fittings import foundation
from mesh import beam, box, mesh, plain, profile_z, tube
from task241.identity_centers_forms import gable
from task271_east_roofs import cover


from task271_east_joinery import EARTH, LIME, STONE, TILE, WOOD, block, bracket, flag, lacquer, lattice, post


def ward_gate(footprint, work):
    """A through gate, not a solid gatehouse. The 4×2 envelope is art, not collision."""
    paint = lacquer()
    half = footprint[0]/2
    foundation("Worn flush stone threshold", footprint, .058, STONE)
    for side in (-1, 1):
        # Battered earth cheeks end at the adjoining ward wall, not at the road centre.
        center = side*(half+.81)/2
        span = half-.81
        block("Splayed masonry cheek footing", (center,0,.173), (span,.98,.23), STONE)
        block("Thin rubble damp course", (center,0,.325), (span-.04,.89,.085), STONE)
        block("Compacted ward wall", (center,0,.775), (span-.11,.77,.82), EARTH)
        block("Lime wash along wall top", (center,0,1.186), (span-.10,.81,.075), LIME)
        gable("Low tiled coping over joined ward wall", (center,0),
              span-.016,.99,1.196,.235,TILE)
        for y in (-.36,.36):
            block("Dressed corner quoin", (side*.90,y,.74), (.17,.18,.92), STONE)

        # Both doors are folded back against the jambs; the centre remains open through the depth.
        block("Open oak door leaf", (side*.794,.035,.875), (.074,1.05,1.45), WOOD)
        for z in (.35,.86,1.43):
            block("Strap across folded door", (side*.747,.045,z), (.030,.99,.057), paint)
        for y in (-.58,.58):
            x = side*.91
            post(x,y,.057,2.018,.126,paint)
            bracket(x,y,1.826,1 if y>0 else -1,paint)
        block("Deep transverse side tie", (side*.91,0,1.89), (.17,1.32,.19), paint)
        flag(work, side*1.425,-.69,1.63,.56,.81,WOOD,foot=.061)

    for y in (-.58,.58):
        block("Broad load-bearing lintel", (0,y,1.88), (2.17,.20,.23), paint)
        block("Dark keyed lintel below blue tiles", (0,y,2.152), (2.67,.16,.103), WOOD)
        for x in (-.53,0,.53):
            block("Intermediate eave bearing", (x,y,2.045), (.16,.24,.105), paint)
    block("Portal coffer beneath the roof", (0,0,2.183), (2.54,1.32,.105), WOOD)
    roof_w, roof_d, base, rise = 2.99, 1.85, 2.202, .624
    cover("Swept hip over the axial gateway",work,0,0,roof_w,roof_d,base,rise,
          hip=.47,up=.27,crown=.27)
    block("Gate plaque in old wood", (0,-.690,1.921), (.60,.063,.187), WOOD)
    for x in (-.226,0,.226):
        block("Three gilt rail pins on the plaque", (x,-.726,1.917),
              (.030,.010,.047), plain("Aged brass joinery", (.45,.27,.092),.52,.47))


def domestic_roof(cx, cy, work):
    # Leave air under the bargeboards: the plaster gable is set back from the tile overhang.
    cover("Domestic row of grey tube tiles",work,cx,cy,1.61,1.49,.882,.448,
          hip=1,up=.12,crown=.115)

    for side in (-1,1):
        x = cx+side*.703
        end = [(x,cy+dy,z) for dy,z in ((-.485,.886),(-.485,.983),(-.25,1.097),
                                        (0,1.294),(.25,1.097),(.485,.983),(.485,.886))]
        inner = [(vx-side*.043,vy,vz) for vx,vy,vz in end]
        n=len(end)
        faces = [tuple(range(n)),tuple(range(n,2*n))[::-1]]
        faces.extend((j,(j+1)%n,(j+1)%n+n,j+n) for j in range(n))
        mesh("Recessed limewashed gable end",end+inner,faces,LIME)
        block("Gable king stud", (x+side*.023,cy,1.069),(.050,.053,.361),WOOD)
        for sign in (-1,1):
            beam("End truss strut", (x+side*.025,cy+.437*sign,.906),
                 (x+side*.025,cy+.136*sign,1.184),.036,.042,WOOD,bevel=0)


def house(footprint, work):
    """A shallow common dwelling and daily work yard, lower than the ceremonial gate."""
    paint = lacquer()
    foundation("Tamped two-tile house lot",footprint,.052,EARTH)
    cx,cy = -.055,.245
    block("Fieldstone domestic sill", (cx,cy,.132), (1.49,1.11,.18), STONE)
    block("Limewashed infill between wood frames", (cx,cy,.558), (1.415,.97,.704), LIME)
    for x in (-.741,.006,.635):
        for y in (-.247,.729):
            block("Painted half-timber upright", (x,y,.562), (.064,.071,.711), paint)
    for z in (.30,.862):
        block("Continuous front rail", (cx,-.265,z), (1.461,.061,.061), WOOD)
        block("Continuous end rail", (.660,cy,z), (.055,1.00,.061), WOOD)
    # Give the front two bays different use: a deep double door and a lattice window.
    block("Shadow inside door frame",(.294,-.277,.490),(.476,.077,.577),WOOD)
    block("Inset two-leaf front door",(.294,-.315,.477),(.390,.049,.484),paint)
    block("Door meeting stile",(.294,-.346,.480),(.018,.017,.490),WOOD)
    block("Dark worn door lintel",(.294,-.333,.782),(.518,.103,.069),WOOD)
    lattice(-.370,-.272,.447,.487,.29)
    lattice(.664,.31,.444,.508,.28,side=True)
    for x in (-.704,.633):
        post(x,-.453,.051,.874,.05,paint)
    block("Veranda sill", (cx,-.365,.136), (1.442,.356,.122), STONE)
    block("Sunken threshold step", (.287,-.579,.090), (.64,.18,.070), STONE)
    domestic_roof(cx,cy,work)
    for side in (-1,1):
        x = cx+side*.802
        for fy in (-1,1):
            curve=[]
            for t in (0,.27,.56,.79,1):
                z=.882+.448*(.2*t+.8*t**1.55)+.12*(1-t)**1.45
                curve.append((x,cy+fy*.745*(1-t),z-.041))
            for a,b in zip(curve,curve[1:]):
                beam("Raked bargeboard return",a,b,.046,.041,WOOD,bevel=0)
    for x in (-.780,-.589,-.394,-.198,.001,.194,.391,.584,.722):
        tube("Domestic eave drip", [(x,-.463,.901),(x,-.519,.871)], .022,TILE,sides=6)

    beam("Oak cleat for the street-facing house standard",(.635,-.394,.883),
         (.635,-.624,.913),.050,.057,WOOD,bevel=0)
    flag(work,.546,-.626,.889,.408,.438,WOOD)
    # Door court: a stepped route to the street, a storage crock, and a split firewood stack.
    for x,y,w in ((.317,-.747,.415),(.268,-.897,.45)):
        block("Old lane paving", (x,y,.063), (w,.128,.027), STONE)
    for x,y,scale in ((.734,-.502,1.),(.808,-.714,.68)):
        rings=[(.078,.055),(.106,.097),(.120,.186),(.096,.259),(.066,.277),(.074,.296),(.059,.306)]
        profile_z("Covered grain crock", [(r*scale,.052+(z-.052)*scale) for r,z in rings],
                  EARTH,center=(x,y),sides=12,cap=True)
        profile_z("Inset crock lid",[(.059*scale,.052+.253*scale),(.049*scale,.052+.265*scale)],
                  WOOD,center=(x,y),sides=10,cap=True)
    for i in range(4):
        x=-.777+.064*i
        beam("Split fuel billet under the eave",(x,-.85,.107),(x+.009,-.65,.118),.059,.065,WOOD,bevel=0)
    beam("Top course of split firewood",(-.733,-.856,.157),(-.73,-.65,.160),.068,.069,WOOD,bevel=0)


# The shared building entry dispatches by logical key; keep town planning, industry and
# ceremonial architecture in separate workshops, loaded only when their entry is requested.
def __getattr__(name):
    from importlib import import_module
    workshops = {
        "towns": "house_tier1 house_tier3 house_v2 house_v3 town_center_dark town_center_feudal town_center_castle",
        "economy": "farm lumber_camp mining_camp mill granary market ward_workshop guild_hall",
        "military": "barracks archery_range stable war_camp ward_drill ward_arsenal blacksmith siege_workshop",
        "defenses": "palisade_wall palisade_gate stone_wall stone_gate outpost watch_tower field_stakes keep_tower",
        "landmarks": "imperial_academy monastery university pagoda_beacon wonder treasury_vault castle",
        "water": "dock harbor_fort arsenal stone_bastion ward_complete ward_incomplete",
    }
    for module, keys in workshops.items():
        if name in keys.split():
            return getattr(import_module("task271_east_"+module), name)
    raise AttributeError(name)
