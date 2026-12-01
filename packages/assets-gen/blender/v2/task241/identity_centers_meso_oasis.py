"""The terrace sanctuary and the compact well market."""

import math

from identity_centers_forms import flat_astral_panel, rail_grid, round_lid, rounded_arch, staircase
from identity_centers_marks import cloth
from mesh import beam, box, mesh, profile_z, tube


def meso_sun(work):
    stone = work.surface("stone_limestone")
    fill = work.surface("stone_ashlar")
    reed = work.surface("thatch_reed")
    dark = work.surface("terrain_north_rock")
    ink = work.tint("Near-black ceramic wall reveal", (.038,.031,.024))
    spice = work.tint("Ocher ground pigment on dry lime",(.49,.232,.086))
    tier = work.tier
    work.pad("Low limestone precinct outline",.14,fill)
    steps = (2,3,5)[tier]
    height = (.315,.347,.368)[tier]
    for level in range(steps):
        w, d = 3.44-.447*level, 2.76-.344*level
        bottom = .14+height*level
        top = bottom+height
        box("Seated limestone terrace",(0,.32,bottom+height*.49),(w,d,height*.98),stone,
            bevel=.024)
        box("Horizontal terrace coping",(0,.32,top-.028),(w+.080,d+.065,.064),fill,
            bevel=.019)
        box("Dark battered podium edge",(0,.32,bottom+.053),(w+.02,d+.024,.088),dark,
            bevel=.013)
        if work.detailed:
            y = .32-d/2-.01
            work.strip("Recessed terrace fret", "carving_terrace_fret", -w*.47,w*.47,y,y,
                       top-.114,.069)
            for x in (-w/2+.135,w/2-.135):
                box("Deep dressed corner block",(x,y-.011,bottom+.16),(.185,.053,.236),stone,bevel=.013)
    z = .14+height*steps
    staircase("Monumental front stair",0,-1.96,.14,.81,1.68,z-.14,6+steps*2,fill)
    for x in (-.503,.503):
        beam("Broad sloping stair cheek",(x,-1.89,.23),(x,-.34,z+.06),
             .17,.15,stone,bevel=.024)
        box("Foot end dark block",(x,-1.79,.25),(.21,.30,.22),dark,bevel=.026)
    w = (1.47,1.54,1.48)[tier]
    d = (1.15,1.22,1.16)[tier]
    y = .42
    h = .61+.10*tier
    leaf_top = z+h
    box("Above-stair chamber",(0,y,z+h*.5),(w,d,h),stone,bevel=.027)
    entrance = y-d/2-.022
    box("Deep corbelled opening",(0,entrance,z+.27),(.53,.046,.55),ink,bevel=.015)
    for x in (-.36,.36):
        box("Heavily framed basalt jamb",(x,entrance-.015,z+.25),(.13,.114,.53),dark,bevel=.014)
    for ix,(width, zoff) in enumerate(((.72,.52),(.62,.575),(.47,.628))):
        box("Stepped corbel over the doorway",(0,entrance-.015,z+zoff), (width,.14,.068),
            dark if ix==0 else stone,bevel=.011)
    box("Low recessed chamber cover",(0,y,leaf_top+.072),(w+.17,d+.16,.15),fill,bevel=.027)
    if tier:
        box("Small upper shrine stage",(0,y+.11,leaf_top+.212),(w*.66,d*.62,.23),
            stone,bevel=.022)
        box("Wide sun-line parapet",(0,y+.03,leaf_top+.37),(w*.84,.28,.20),
            stone,bevel=.023)
    if tier == 2:
        box("Recessed upper crest silhouette",(0,y+.185,leaf_top+.531),(w*.57,.205,.205),
            dark,bevel=.025)
    if work.detailed:
        work.strip("Baked sun lintel", "carving_four_ray_sun",-w*.44,w*.44,
                   entrance-.081,entrance-.081,leaf_top-.13,.10)
        for x in (-w/2+.13,w/2-.13):
            box("Mineral pigment on jamb faces",(x,entrance-.033,z+.328),(.146,.029,.43),
                spice,bevel=.009)
        flat_astral_panel("Separate horizon plaque",(0,entrance-.107,leaf_top+.10),spice,
                          span=.26)
        for x in (-1.58,1.58):
            for y_off in (-1.58,-1.31):
                box("Small reed-wrapped votive pot",(x,y_off,.221),(.17,.18,.168),reed,bevel=.031)
    if tier:
        for x in (-1.51,1.51):
            box("Individual terrace entrance stone",(x,-1.53,.29),(.38,.44,.30),fill,bevel=.025)
    cloth(work,(-1.12,-.91,.91+.29*tier),(.82,.88+.10*tier),dark,
          pole=.20,hint="Colored stair pennant")
    cloth(work,(1.63,-.69,1.04+.30*tier),(.95,.95+.09*tier),dark,
          side=True,pole=.21,hint="Colored landing pennant")


def wall_windcatcher(work, center, floor, high, mat, trim, cutout, roof):
    x, y = center
    w=.46
    solid=high-.32
    box("Windcatcher masonry shaft",(x,y,(solid+floor)/2),(w,w,solid-floor),
        mat,bevel=.025)
    box("Ventilated tower cap",(x,y,high+.031),(.57,.57,.096),roof,bevel=.018)
    for dx,dy in ((-1,-1),(1,-1),(-1,1),(1,1)):
        box("True open windward post",(x+.175*dx,y+.176*dy,high-.162),(.103,.098,.329),
            mat,bevel=.013)
    box("Deep stone baffle behind the real wind opening",(x-.069,y+.067,high-.186),
        (.084,.130,.256),cutout,bevel=.011)
    if work.detailed:
        rail_grid("Carved wind slit",(x,y-w*.577,high-.19),.243,.234,trim,2)
        rail_grid("East wind slit",(x+w*.576,y,high-.19),.23,.233,trim,2,side=True)


def desert_oasis(work):
    earth = work.surface("earth_rammed")
    sand = work.surface("terrain_sand")
    lime = work.surface("plaster_lime")
    cedar = work.surface("wood_old_planks")
    stone = work.surface("stone_limestone")
    felt = work.surface("cloth_felt")
    shadow = work.tint("Deep shaded trade doorway", (.041,.027,.016))
    glaze = work.tint("Well water dark blue-green", (.031,.077,.074),.27,.08)
    tier=work.tier

    work.pad("Loose arcade yard and well paths",.105,sand)
    cx, cy = -.60, .695
    base, h = .12,.76+.07*tier
    w,d=2.04,1.76
    box("Main whitewashed caravan block",(cx,cy,base+h*.5),(w,d,h),
        earth,bevel=.038)
    box("White drip edge",(cx,cy,base+h), (w+.14,d+.11,.138),lime,bevel=.021)
    cap = base+h+.075
    round_lid("Soft, low limewashed main cap",(cx,cy),.676,cap,.305+.04*tier,lime,sides=34)
    front=cy-d*.5-.026
    for x in (-1.18,-.63,-.09):
        box("Shadow behind stone arcade",(x,front+.005,base+.305),(.377,.027,.607),
            shadow,bevel=.013)
        rounded_arch("Caravan horseshoe arch", (x,front-.058,base),.36,.37,.076,.11,
                     stone,n=7 if work.detailed else 5)
    well_at=(.08,-.91)
    low=.109
    profile_z("Squared well apron",[(.48,low),(.48,low+.067)],stone,center=well_at,sides=12,cap=True)
    profile_z("Round deep well body",[(.345,low+.058),(.343,.42),(.306,.42),(.306,.19)],
              stone,center=well_at,sides=18)
    profile_z("Deep water visible from above",[(.308,.19),(.308,.198)],glaze,
              center=well_at,sides=20,cap=True)
    if work.detailed:
        for x in (-.31,.47):
            beam("Weathered well sweep upright",(x,-.91,.12),(x,-.91,.80),.071,.078,cedar,bevel=.007)
        tube("Wooden well axle",[(-.36,-.91,.76),(.51,-.91,.76)],.037,cedar,sides=8)
        tube("Lowered hemp line",[(.07,-.91,.77),(.07,-.91,.49),(.08,-.91,.34)],.010,cedar,sides=5)
    wall_windcatcher(work,(1.22,1.27),.13,(1.76,2.427,2.755)[tier],earth,cedar,shadow,lime)
    if tier:
        annex_x,annex_y=1.178,-.526
        base_top = .865+.12*tier
        box("Trade room builds up across the open well court",(annex_x,annex_y,(base_top+.12)/2),
            (.974,1.49,base_top-.12),earth,bevel=.032)
        box("Lime shelf at annex eaves",(annex_x,annex_y,base_top),(1.06,1.56,.107),lime,bevel=.023)
        round_lid("Side dome over the enlarged trading wing",(annex_x,annex_y),.473,base_top+.055,.31+.06*tier,lime,
                  sides=28)
        gate_front=annex_y-.772
        rounded_arch("Outer door to the market",(annex_x,gate_front,.12),.42,.47,.087,.09,stone)
        box("Cool recess below the new vault",(annex_x,gate_front+.018,.427),(.397,.028,.62),
            shadow,bevel=.011)
    if tier == 2:
        wall_windcatcher(work,(-1.25,.88),cap-.07,1.99,lime,cedar,shadow,lime)
        box("Second ring of low perimeter adobe",(1.48,-.47,.232),(.26,1.65,.235),earth,bevel=.024)
        for x in (-1.55,-1.15,-.74,-.34,.05):
            box("Stepped parapet crown",(x,1.53,cap+.14),(.20,.12,.228),earth,bevel=.016)
    shade_x, shade_y = -1.18,-.93
    for x in (-1.73,-.64):
        for y in (-1.38,-.55):
            beam("Awning's cedar support",(x,y,.11),(x,y,.94+.05*tier),.075,.075,cedar,bevel=.009)
    for x in (-1.74,-.63):
        beam("Taut neutral awning lashing",(x,-1.44,.89+.05*tier),
             (x,-.51,1.02+.05*tier),.050,.055,cedar,bevel=.008)
    rows, cols = 5, 9
    verts = []
    for j in range(rows):
        for i in range(cols):
            u=i/(cols-1)
            v=j/(rows-1)
            sag=.084*math.sin(math.pi*u)*math.sin(math.pi*v)
            verts.append((shade_x+(u-.5)*1.15,shade_y+(v-.5)*.94,.94+.05*tier+.12*v-sag))
    faces=[(j*cols+i,j*cols+i+1,(j+1)*cols+i+1,(j+1)*cols+i)
           for i in range(cols-1) for j in range(rows-1)]
    mesh("Unpainted linen awning over trading ledge",verts,faces,felt,smooth=True)
    cloth(work,(-1.21,-1.505,.925+.05*tier),(.94,.69+.03*tier),cedar,hint="Trade stall team drape")
    cloth(work,(1.76,-.325,1.18+.10*tier),(.92,.85),cedar,side=True,pole=.14,hint="Well merchant's ledger flag")
    if work.detailed:
        work.strip("Oasis rosette band","carving_oasis_rosette",-1.46,.19,
                   front-.122,front-.122,cap-.102,.090)
        for x,y in ((-1.55,-.38),(.49,-.50),(-1.76,1.62),(1.49,-1.53)):
            profile_z("Stacked matte caravan jars",[(.092,.115),(.127,.15),(.106,.31),(.054,.34),
                      (.067,.39)],earth,center=(x,y),sides=10,cap=True)
