"""Aegis: the timber moot hall grows into an arcaded town hall and a chartered belfry.

Rebuild only the requested desktop atlases, retaining the unpacked GLBs in scratch:
blender -b -t 2 --python-exit-code 1 -P west_civic.py -- --source-root tmp/west dark feudal castle tier1 main v2 v3 tier3
"""
from pathlib import Path
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from building_fittings import banner
from mesh import box, mesh, plain, profile_z
from task263_eco import arched_panel, archivolt, prism
from west_civic_craft import LIME, barrel, bronze, cleft_slate, gabled_hall, lights, oak, spire
from west_europe import STONE, WOOD


def market_yard(footprint):
    """Follow the recessed east bay and stair rather than laying one square display plinth."""
    w, d = (side*.5 for side in footprint)
    edge = [(-w,-1.28),(-1.71,-1.49),(-1.37,-1.53),(-1.25,-1.93),(-.78,-d),
            (.05,-1.93),(.28,-1.62),(.98,-1.52),(1.42,-1.29),(1.89,-1.23),
            (w,-.62),(1.91,.15),(1.97,.85),(1.71,1.61),(.71,1.72),(.38,d),
            (-.33,1.87),(-1.51,1.72),(-1.93,1.37),(-1.86,.14)]
    n = len(edge)
    vertices = [(x*f, y*f, z) for z, f in ((0,1),(.041,.960)) for x,y in edge]
    faces = [(j,(j+1)%n,(j+1)%n+n,j+n) for j in range(n)]
    mesh("Tapering apron of market setts",vertices,faces+[tuple(range(n))[::-1],tuple(range(n,2*n))],
         "stone_river")
    box("Plinth under the long hall",(-.62,.045,.139),(2.126,3.038,.217),STONE,bevel=.026)
    for i in range(3):
        box("Hollow-worn stair",(-.62,-1.806+i*.156,.054+i*.067),
            (1.19-.085*i,.274,.116),LIME,bevel=.017)
    for dx in (-.78,.78):
        box("Stair return",(-.62+dx,-1.525,.163),(.275,.517,.285),STONE,bevel=.024)
        box("Return cap",(-.62+dx,-1.52,.308),(.304,.545,.082),LIME)


def arcade(level, ceiling, review):
    x, y = -.62, -1.376
    box("Shadow wall behind the loggia",(x,.413,(.22+ceiling)/2),
        (1.89,2.064,ceiling-.22),STONE,bevel=.014)
    for offset in (-.891,0,.891):
        px = x+offset
        box("Stone arcade shoe",(px,y,.357),(.245,.253,.257),STONE)
        if level == 0:
            box("Mortised post",(px,y,(ceiling+.425)/2),(.157,.174,ceiling-.425),WOOD,bevel=.01)
            for sign in (-1,1):
                if offset*sign <= 0:
                    oak((px,y,ceiling-.37), (px+sign*.29,y,ceiling-.091),.084)
        else:
            spring = ceiling-.475
            box("Limestone arcade pier",(px,y,(.42+spring)/2),(.186,.227,spring-.42),LIME)
            box("Arcade abacus",(px,y,spring-.029),(.24,.285,.09),LIME,bevel=.011)
            if offset < .5:
                archivolt((px+.4455,y),(1,0),spring,.354,.113,.211,STONE,stones=11)
        if offset != 0:
            oak((px,y,ceiling-.066),(px,-.54,ceiling-.066),.13)
            oak((px,y,ceiling-.37),(px,y+.29,ceiling-.077),.088)
            oak((px,y-.038,ceiling+.117),(px,y-.33,ceiling+.117),.064)
            banner("west_europe",review,(px,y-.328,ceiling+.082),.366,.625)
    box("Carved bond beam",(x,y,ceiling-.037),(2.117,.237,.129),WOOD)
    for i in range(7):
        box("Oversailing floor joist",(x+(i-3)*.294,y-.042,ceiling-.09),
            (.087,.324,.129),WOOD,bevel=.005)
    for dx in (-.44,.44):
        arched_panel("Oak leaf door",(x+dx,-.632),(1,0),.244,.839,.267,WOOD)
        archivolt((x+dx,-.657),(1,0),.841,.263,.077,.116,LIME,stones=7)
        for z in (.39,.822):
            box("Wrought strap",(x+dx,-.663,z),(.476,.022,.041),"metal_iron",bevel=0)
        for u in (-.295,.295):
            box("Rebated door jamb",(x+dx+u,-.653,.544),(.079,.103,.63),LIME,bevel=.005)
    if level:
        for sign in (-1,1):
            s = x+sign*.934
            archivolt((s,-.99),(0,1),ceiling-.462,.304,.099,.16,STONE,stones=9)


def ringing_tower(x, y, floor, level):
    stone = level > 0
    half = (.347,.407,.432)[level]
    height = (.595,.754,.839)[level]
    span = half*2
    box("Belfry trunk", (x,y,(floor+1.18)/2), (span,span,floor-1.18),
        STONE if stone else WOOD, bevel=.016)
    box("Cantilevered ringing floor", (x,y,floor), (span+.155,span+.155,.121),
        LIME if stone else WOOD,bevel=.014)
    if stone:
        for sx in (-1,1):
            for sy in (-1,1):
                for q in range(3):
                    box("Stepped corner quoin",(x+sx*(half-.04),y+sy*(half-.04),floor-.17-q*.18),
                        (.149,.146,.141),LIME,bevel=.011)
        lights(x+half+.013,y,floor-.556,.335,.074,flank=True)
    # The supporting bays are open on four sides, with a continuous headstock and bell.
    pier = half-.038
    crown = floor+height
    for sx in (-1,1):
        for sy in (-1,1):
            a, b = x+sx*pier, y+sy*pier
            box("Belfry jamb",(a,b,floor+height/2),(.121,.121,height),STONE if stone else WOOD,bevel=.009)
            if stone:
                box("Gallery capital",(a,b,crown-.263),(.153,.15,.066),LIME,bevel=.006)
            else:
                oak((a,b,crown-.238),(a-.19*sx,b,crown-.043),.048)
                oak((a,b,crown-.238),(a,b-.19*sy,crown-.043),.048)
    if stone:
        for side in (-1,1):
            for dx,dy in ((1,0),(0,1)):
                archivolt((x+side*dy*pier,y+side*dx*pier),(dx,dy),
                          crown-.348,pier-.064,.069,.115,LIME,stones=9)
    box("Meeting belfry plates",(x,y,crown),(span+.147,span+.147,.115),WOOD,bevel=.009)
    # Swing clear of the two corner posts in the diagonal play camera.
    ox, oy = x-.118, y-.079
    oak((x-half,oy,crown-.106),(x+half,oy,crown-.106),.087)
    z = floor+.119
    profile_z("Recurved bell lip",[(.035,z+.031),(.184,z+.031),(.202,z),(.224,z+.012),
              (.227,z+.04),(.183,z+.081),(.143,z+.169),(.121,z+.28),(.071,z+.322),(.049,crown-.117)],
              bronze(), center=(ox,oy), sides=18, cap=True)
    profile_z("Clapper",[(.019,z+.035),(.04,z-.019),(.03,z-.048)],bronze(),
              center=(ox,oy),sides=10,cap=True)
    spire(x,y,crown+.049,span+.376,(.42,.634,.86)[level])
    if level == 2:
        # A two-tailed civic pennon above the watch, visible even behind the nearer gable.
        from building_fittings import team_cloth
        top = crown+1.458
        oak((x,y,crown+.96),(x,y,top+.035),.032,surface=bronze())
        points = [(x+u,y+.36*u+v,z) for u,v,z in (
            (0,0,top),(.26,-.038,top+.019),(.566,0,top-.046),(.344,-.029,top-.129),
            (.539,0,top-.243),(.26,-.038,top-.192),(0,0,top-.211))]
        mesh("Forked pennon over the charter hall",points,[(0,1,5,6),(1,2,3,5),(3,4,5)],team_cloth())


def annex(level, review, east_eave):
    x, y, w, d = 1.0,.276,1.361,2.278
    front = y-d/2
    box("Ashlar undercroft",(x,y,.39),(w+.056,d+.038,.731),STONE,bevel=.022)
    gabled_hall(x,y,w,d,.718,east_eave,.686,wall=STONE if level == 2 else "plaster_lime")
    for off in (-.55,0,.55):
        py = y+off*1.88
        box("East wall uprights",(x+w/2,py,(.692+east_eave)/2),
            (.126,.099,east_eave-.692),WOOD,bevel=.007)
    for off in (-.50,.50):
        lights(x+w/2+.024,y+off,.855,.366,.096,flank=True)
    lights(x,front-.021,.860,.409,.092)
    box("Rain hood above the market stall",(x,front-.193,.753),(1.236,.439,.077),WOOD,bevel=.011)
    for off in (-.532,.532):
        oak((x+off,front-.332,.05),(x+off,front-.332,.755),.078)
    barrel(.634,-1.311,.035,.144)
    barrel(.962,-1.244,.035,.115)
    barrel(1.29,-1.107,.035,.133)
    if level == 2:
        oak((x,front,east_eave+.437),(x,front-.105,east_eave+.437),.037)
        banner("west_europe",review,(x,front-.093,east_eave+.413),.282,.375)


def dormer(eave):
    """A transverse gable over the counting room; the cheeks disappear into the pitch."""
    x, y, half = -.267, -.901, .254
    sill = eave+.145
    top = sill+.381
    profile = [(-half,sill-.092),(half,sill-.092),(half,top),(0,top+.231),(-half,top)]
    prism("Projecting dormer cheeks",profile,(x,y),(0,1),.765,"plaster_lime")
    end = x+.389
    lights(end+.014,y,sill+.052,.243,.095,flank=True,count=1)
    for side in (-1,1):
        ey = y+side*half
        oak((end,ey,sill-.04),(end,ey,top),.049)
        oak((end+.054,ey+.047*side,top-.028),(end+.054,y,top+.235),.055)
    prism("Slate weathering over the dormer",
          [(-.313,top-.053),(0,top+.221),(.313,top-.053),(.313,top+.021),
           (0,top+.294),(-.313,top+.021)],(x,y),(0,1),.876,"tile_slate")
    oak((end,y-half,top),(end,y+half,top),.055)


def hall(footprint, review, level):
    cleft_slate()
    market_yard(footprint)
    ceiling = (1.224,1.351,1.502)[level]
    eave = (1.81,2.028,2.287)[level]
    rise = (.865,.922,.979)[level]
    arcade(level,ceiling,review)
    x = -.62
    front = gabled_hall(x,.035,1.929,2.958,ceiling,eave,rise,courses=10)
    for side in (-1,1):
        for offset in (-1.27,-.44,.42,1.282):
            a=x+side*.972
            box("Oak bay post",(a,offset,(ceiling+eave)/2),
                (.094,.083,eave-ceiling),WOOD,bevel=.004)
        for off in (-.85,0,.854):
            oak((a,off-.34,ceiling+.01),(a,off+.34,eave-.042),.068)
        oak((a,-1.403,eave-.025),(a,1.49,eave-.025),.079)
    lights(x,front-.027,ceiling+.111,eave-ceiling-.225,.109,count=3)
    if level:
        dormer(eave)
        for i in (-1,1):
            lights(x+.147*i,front-.034,eave+.085,.313,.076,count=1)
    annex(level,review,(1.53,1.718,1.873)[level])
    ringing_tower(.931,.902,(2.423,2.859,3.245)[level],level)
    # Hearth chimney and the rear stair respond to the added upper storey.
    if level < 2:
        top = eave+.786
        box("Kitchen stack",(-1.249,.948,(top+1.45)/2),(.302,.313,top-1.45),STONE,bevel=.015)
        box("Hearth weather cap",(-1.249,.948,top),(.383,.395,.107),LIME,bevel=.016)
        box("Soot in flue",(-1.249,.948,top+.055),(.159,.161,.015),
            plain("Soot",(.063,.043,.028)),bevel=0)
    else:
        a,b=-1.411,1.182
        profile_z("Octagonal stair turret",[(.475,.061),(.480,.344),(.432,.398),(.432,2.967),
                  (.473,3.062),(.478,3.181)],STONE,center=(a,b),sides=8,cap=True)
        for z in (.445,1.811,3.104):
            profile_z("Stair stringcourse",[(.492,z),(.493,z+.079)],LIME,center=(a,b),sides=8,cap=True)
        spire(a,b,3.14,1.031,.734,octagonal=True)


def dark(footprint, review):
    hall(footprint, review, 0)


def feudal(footprint, review):
    hall(footprint, review, 1)


def castle(footprint, review):
    hall(footprint, review, 2)


if __name__ == "__main__":
    import argparse
    import json
    from tempfile import TemporaryDirectory
    from build_slice_atlases import ATLAS, WORKSHOPS, build

    # The original two Blackwood sets still live in the v2 content manifest.
    entries = json.loads((HERE.parents[2]/"client/public/assets/models/v2/manifest.json").read_text("utf8"))
    originals = [*entries["models"], *json.loads((ATLAS/"manifest.json").read_text("utf8"))]
    model = {}
    for m in originals:
        if m["archStyle"] != "west_europe":
            continue
        if m["logicalKey"] == "town_center":
            model[m["age"]] = ("west_civic",m)
        elif m["logicalKey"] == "house":
            model[m["id"].removeprefix("v2_house_west_europe").lstrip("_") or "main"] = ("west_cottages",m)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("variants", choices=sorted(model), nargs="+")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    source = args.source_root.resolve()
    source.mkdir(exist_ok=True, parents=True)
    for variant in args.variants:
        module, entry = model[variant]
        WORKSHOPS[entry["id"]] = (module, variant)
        # Four full maps (including the isolated window glow). Scale for the lot:
        # village and hall sets together use no more texels than the old three-map sets.
        density = .14 if entry["logicalKey"] == "town_center" else .11
        with TemporaryDirectory(dir=source) as work:
            build(entry, source, Path(work), density=density)
