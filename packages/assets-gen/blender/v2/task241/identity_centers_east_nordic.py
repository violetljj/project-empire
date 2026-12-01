"""The axial ward hall and the shoreline long hall."""

import math

from identity_centers_forms import blocks, gable, hip_roof, rail_grid, staircase
from identity_centers_marks import cloth
from mesh import beam, box, mesh, profile_z


def east_asia(work):
    ashlar = work.surface("stone_ashlar")
    clay = work.surface("earth_rammed")
    wall = work.surface("plaster_lime")
    oak = work.surface("wood_old_planks")
    lacquer = work.tint("Old cinnabar lacquer on timber", (.25,.076,.048), .78)
    roof = work.surface("tile_blue_gray")
    tier = work.tier

    work.pad("Ward parcel / dressed stone curb", .16, ashlar)
    hall_front = -.58
    platform = .32+.07*tier
    blocks("Raised rectangular hall plinth", (0,.37,.14),(3.15,2.44,platform-.14),
           ashlar,3)
    staircase("Axial entry steps",0,-1.91,.16,1.05,.74,platform-.16,3+tier,ashlar)
    for x in (-1.11,1.11):
        box("Paved side court", (x,-1.37,.177),(.72,.82,.032),ashlar,bevel=.007)
    box("Square trace in stone", (0,-1.50,.184),(1.05,.80,.035),ashlar,bevel=.005)
    for x in (-1.72,1.72):
        box("Orthogonal tamped ward wall", (x,.13,.31),(.13,3.37,.29),clay,bevel=.018)
        box("Dark deep coping", (x,.13,.485),(.19,3.42,.08), roof,bevel=.012)
        for y in (-1.53,1.75):
            box("Squared ward pier", (x,y,.42),(.24,.24,.51),ashlar,bevel=.02)

    body_height = .64+.06*tier
    beam_z = platform+body_height
    body_y = .54
    box("Limewashed panel infill", (0,body_y,platform+body_height/2),(2.56,1.88,body_height),
        wall,bevel=.023)
    box("Recessed entrance shadow", (0,hall_front-.025,platform+.28),(.69,.035,.54),oak,bevel=.009)
    box("Rear lintel line", (0,1.44,beam_z), (2.79,.145,.145),oak,bevel=.017)
    box("Covered colonnade lintel", (0,hall_front-.045,beam_z-.04), (2.89,.17,.165),oak,bevel=.017)
    for x in (-1.32,-.675,.675,1.32):
        for y in (hall_front-.07,1.44):
            box("Vermilion structural post", (x,y,platform+body_height/2),
                (.115,.120,body_height+.05), lacquer,bevel=.009)
            box("Stone post shoe", (x,y,platform+.049),(.175,.179,.110),ashlar,bevel=.010)
            box("Curving bracket lower step", (x,y,beam_z+.055),(.23,.24,.109),oak,bevel=.020)
            box("Outward bracket shoulder", (x,y,beam_z+.123),(.33,.33,.080),lacquer,bevel=.019)
    for x in (-.93,.93):
        box("Hall window recess",(x,-.416,platform+.37),(.44,.025,.38),oak,bevel=.008)
        if work.detailed:
            rail_grid("Square lattice", (x,-.439,platform+.37), .36,.32,lacquer,4)
    roof_floor = beam_z+.15
    hip_roof("Neutral cap-and-pan swept main roof",(0,.43),3.20,2.54,roof_floor,
             .62+.07*tier,roof,flare=.253,ridge=.73)
    ridge_top = roof_floor+.62+.07*tier
    beam("Dark ridge keeper",(-1.164,.43,ridge_top+.014),(1.164,.43,ridge_top+.014),
         .096,.085,roof,bevel=.016)
    for x in (-1.157,1.157):
        step = math.copysign(1,x)
        beam("Lifted corner return to ridge",(x,.43,ridge_top),(x+.16*step,.43,ridge_top+.124),
             .088,.081,roof,bevel=.012)
    if work.detailed:
        work.strip("Baked cap-and-pan eave", "eave_cap_and_pan", -1.32,1.32,
                   -.822,-.822,roof_floor-.048,.090)
        work.strip("Replicated key fret of governing ward", "beam_key_fret", -.61,.61,
                   -.723,-.723,beam_z-.10,.093)
        for x in (-1.36,-1.05,-.75,-.43,-.14,.14,.43,.75,1.05,1.36):
            beam("Lower cap tile ends",(x,-.829,roof_floor-.001),(x,-.711,roof_floor+.051),
                 .037,.035,roof,bevel=.006)
    if tier:
        stage = roof_floor+.34
        box("Second-story lantern", (0,.54,stage+.36),(1.47,1.31,.60),
            lacquer,bevel=.018)
        box("Lantern band of windows", (0,-.13,stage+.46),(1.27,.034,.29),oak,bevel=.010)
        hip_roof("Upper court black tile", (0,.54),1.93+.10*tier,1.78+.12*tier,stage+.70,
                 .46+.09*tier,roof,flare=.113,ridge=.47)
        cap = stage+1.16+.09*tier
        beam("Lantern ridge",(-.54,.54,cap+.015),(.54,.54,cap+.015),.082,.086,roof,bevel=.013)
        for x in (-1.45,1.45):
            if tier == 1 and x < 0:
                continue
            gate_roof = .80 if tier == 1 else 1.24
            box("Enlarged perimeter ward gates", (x,-1.25,(gate_roof+.18)/2),
                (.44,.45,gate_roof-.18),
                clay,bevel=.021)
            hip_roof("Lantern on lower ward gates",(x,-1.25),.74,.68,gate_roof,.29,
                     roof,flare=.06,ridge=.51)
    if tier == 2:
        # The rear pavilion carries two additional galleries above the main hall ridge.
        gallery_base = cap-.09
        for width, depth, level, wall_height, roof_height in (
            (1.46, 1.26, gallery_base, .39, .29),
            (.95, .86, gallery_base+.56, .29, .285),
        ):
            gallery_y = .57
            box("Axial pavilion gallery floor",(0,gallery_y,level+.055),(width*.87,depth*.87,.12),
                oak,bevel=.018)
            box("Recessed upper pavilion wall",(0,gallery_y,level+wall_height*.55),
                (width*.59,depth*.57,wall_height),wall,bevel=.013)
            for x in (-width*.33,width*.33):
                for y in (gallery_y-depth*.32,gallery_y+depth*.32):
                    box("Bearing post between pavilion eaves",(x,y,level+wall_height*.51),
                        (.084,.084,wall_height),lacquer,bevel=.009)
            box("Dark band of upper lattice windows",(0,gallery_y-depth*.29,level+wall_height*.57),
                (width*.45,.029,wall_height*.42),oak,bevel=.007)
            beam("Shadow line under the projecting pavilion eaves",
                 (-width*.41,gallery_y-depth*.32,level+wall_height-.032),
                 (width*.41,gallery_y-depth*.32,level+wall_height-.032),.078,.083,oak,bevel=.011)
            hip_roof("Swept eave of the axial pavilion",(0,gallery_y),width,depth,level+wall_height,
                     roof_height,roof,flare=.15,ridge=.53)
        crown = gallery_base+.56+.29+.285
        beam("Pavilion cap and upturned ridge",(-.24,.57,crown+.008),(.24,.57,crown+.008),
             .066,.064,roof,bevel=.011)
        for x in (-1.45,1.45):
            beam("Bridge over orthogonal passage",(x,.56,.59),(x,-1.05,.59),.105,.109,oak)
    cloth(work,(0,-.86,beam_z+.02),(.98,.73+.09*tier),oak,hint="Ward gate pennant")
    cloth(work,(1.402,.39,beam_z+.09),(1.01,.72+.09*tier),oak,
          side=True,hint="Side banner of the ward")


def shore_watchtower(logs, frame, reed):
    x, y = -1.29, 1.30
    floor = 1.43
    for dx in (-.35,.35):
        for dy in (-.34,.34):
            beam("Watchtower load-bearing post",(x+dx*1.14,y+dy*1.12,.14),(x+dx,y+dy,floor+.10),
                 .127,.128,frame,bevel=.014)
    for dx in (-.35,.35):
        beam("Mortised watchtower cross brace",(x+dx,y-.34,.27),(x+dx,y+.34,floor-.06),
             .101,.099,frame,bevel=.012)
    beam("Front watchtower diagonal brace",(x-.36,y-.35,.35),(x+.35,y-.35,floor-.08),
         .105,.100,frame,bevel=.012)
    box("Planked platform on the watchtower posts",(x,y,floor),(.88,.86,.14),logs,bevel=.019)
    box("Stave lookout chamber",(x,y,floor+.39),(.67,.69,.66),logs,bevel=.021)
    box("Dark slit in the raised lookout",(x,y-.352,floor+.47),(.38,.035,.22),frame,bevel=.010)
    gable("Tall roof on the separate lookout",(x,y),1.20,1.06,floor+.70,.73,
          reed,upsweep=.17,axis="y")


def carved_dragon_head(x, y, floor, sign, surface):
    profile = ((-.45,0),(-.23,.05),(-.125,.25),(-.105,.42),(-.23,.60),
               (-.065,.54),(.038,.585),(.116,.45),(.205,.37),(.180,.295),
               (.045,.286),(.129,.241),(.146,.176),(-.007,.150),(-.077,.037))
    vertices = [(x+sign*offset,y+dy,floor+1.16*rise) for dy in (-.085,.085) for offset,rise in profile]
    size = len(profile)
    faces = [tuple(range(size))[::-1],tuple(range(size,2*size))]
    faces.extend((i,(i+1)%size,(i+1)%size+size,i+size) for i in range(size))
    mesh("Deep-carved ridge dragon and raised snout",vertices,faces,surface,bevel=.016)


def castle_palisade(logs, frame):
    # The entry gap faces the shore. Squared rails tie the sharpened staves together.
    segments = (((-1.80,-1.79),(-.78,-1.79)), ((.77,-1.79),(1.80,-1.79)),
                ((-1.86,-1.72),(-1.86,1.74)), ((1.86,-1.72),(1.86,1.74)),
                ((-1.80,1.82),(1.80,1.82)))
    for start, end in segments:
        length = math.dist(start,end)
        count = math.ceil(length/.195)
        for i in range(count+1):
            t = i/count
            x,y = (a+t*(b-a) for a,b in zip(start,end,strict=True))
            height = .76+(.0,.07,-.035,.04)[i%4]
            profile_z("Ring of hewn palisade uprights",[(.086,.12),(.093,.33),(.080,height-.14),
                      (.016,height)],logs,center=(x,y),sides=6,cap=True)
        beam("Palisade transverse brace",(*start,.39),(*end,.39),.116,.102,frame,bevel=.012)


def nordic_viking(work):
    stone = work.surface("stone_rough")
    logs = work.surface("wood_old_planks")
    frame = work.surface("wood_bark")
    reed = work.surface("wood_shingles")
    turf = work.surface("terrain_grass")
    iron = work.surface("metal_iron")
    tier = work.tier

    work.pad("Low shore stones and footpaths", .12, work.surface("terrain_talus"))
    floor, body = .27, (.60,.854,1.0)[tier]
    box("Uneven split granite plinth",(0,.41,.19),(3.45,1.77,.17),stone,bevel=.026)
    box("Plank service wharf",(.30,-.99,.156),(2.88,.78,.084),logs,bevel=.019)
    for x,z in ((-1.08,.165),(-.83,.17),(-.56,.165),(-.31,.16),(-.04,.165),
                (.24,.17),(.51,.16),(.79,.17),(1.06,.162),(1.32,.167),(1.59,.17)):
        box("Wharf boards", (x,-.99,z),(.238,.82,.094),logs,bevel=.009)
    box("Stave lodge long facade",(-.08,.43,floor+body/2),(3.05,1.53,body),
        logs,bevel=.025)
    for y in (-.36,1.22):
        box("Longhouse sills",(-.08,y,floor+.083),(3.20,.124,.126),frame,bevel=.015)
        box("Strong timber top beam",(-.08,y,floor+body-.049),(3.22,.122,.126),frame,bevel=.015)
        for x in (-1.57,-1.07,-.51,.04,.56,1.08,1.47):
            box("Tapered stave hall posts",(x,y,floor+body/2),(.101,.113,body+.09),frame,bevel=.012)
    box("Deep, offset longhouse entrance",(.83,-.387,floor+.265),(.63,.043,.57),
        work.tint("Soot-dark door reveal",(.028,.023,.017)),bevel=.011)
    box("Low storm threshold",(.83,-.45,.297),(.73,.29,.094),stone,bevel=.017)
    for x in (-1.09,-.58,-.08):
        box("Small longitudinal shutter", (x,-.368,floor+.40),(.29,.055,.19),reed,bevel=.009)
    base = floor+body-.022
    rise = (.84,.987,1.27)[tier]
    gable("Black cleft riven roof deck",(-.08,.43),3.49,2.04,base,rise,reed,upsweep=.16)
    gable("Weathered shallow turf blanket",(-.08,.43),3.18,1.79,base+.095,rise-.022,turf,upsweep=.13)
    for x in (-1.79,1.63):
        for sign in (-1,1):
            beam("Crossed wind bargeboards", (x,.43+sign*.96,base-.035),
                 (x,.43-sign*.17,base+rise+.33), .080,.082,frame,bevel=.012)
    beam("Tapered ridge log",(-1.81,.43,base+rise+.184),(1.66,.43,base+rise+.161),
         .094,.084,frame,bevel=.012)
    if work.detailed:
        work.strip("Deep-scored wolf-jaw on hall beam","carving_wolf_jaw",-1.47,1.38,
                   -.425,-.425,base-.16,.10)
        for x in (-1.20,-.88,-.42,-.07,.32,1.15):
            width = .105
            side = profile_z("Set-out shield on wall rack",[(width,0),(width,.037)],iron,
                             center=(0,0),sides=12,cap=True)
            for v in side.data.vertices:
                p = v.co.copy()
                v.co = (x+p.x,-.402-p.z,floor+.35+p.y)
    if tier == 1:
        shore_watchtower(logs,frame,reed)
    if tier == 2:
        castle_palisade(logs,frame)
        for sign in (-1,1):
            carved_dragon_head(1.74*sign,.43,base+rise+.148,sign,frame)
        box("Rear hall annex",(-.91,1.38,.59),(1.18,.81,.78),logs,bevel=.019)
        gable("Smaller perpendicular roof at lee side",(-.91,1.26),1.22,1.32,.91,.62,
              reed,upsweep=.11,axis="y")
        for x in (-1.42,-.40):
            beam("Open quay porch post",(x,-1.59,.14),(x,-1.59,.90),
                 .11,.105,frame,bevel=.012)
        gable("Wide turf porch above the wharf from the front",(-.912,-.93),1.42,1.17,
              .93,.47,turf,upsweep=.13,axis="y")
        beam("Tension brace to porch foot",(-1.53,-.39,base-.06),(-1.78,-.89,.28),
             .079,.077,frame,bevel=.008)
    cloth(work,(-.65,-.715,base+.34),(.98,.76+.10*tier),frame,pole=.21,hint="Old sail hall flag")
    cloth(work,(1.68,.51,base+.37),(.88,.89+.06*tier),frame,
          side=True,hint="Shore side sail banner")
