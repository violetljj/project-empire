"""Local roofs for the compact work yards. All coordinates in Blender metres."""
from math import cos, sin, pi
from mesh import beam, material, mesh, plain, profile_z, tube
from artisan_production_yards import block, spar

X, Y, Z = -.181, .296, .958


def slate(a):
    roof = material("tile_slate")
    ridge=Z+.539
    for x in (-.754,.391):
        verts = [(x+t,y,z) for t in (-.029,.029)
                 for y,z in ((Y-.478,Z),(Y+.478,Z),(Y,ridge-.009))]
        mesh("Whitewashed gable",verts,[(0,1,2),(5,4,3),(0,3,4,1),(1,4,5,2),(2,5,3,0)],"plaster_lime")
        side=1 if x>0 else -1
        xx=x+side*.036
        spar((xx,Y,Z),(xx,Y,ridge),a.dark,.053)
        for s in (-1,1):
            spar((xx,Y,Z+.04),(xx,Y+s*.227,Z+.25),a.oak,.043)
    for s in (-1,1):
        for row in range(5):
            lo,hi=row/5,(row+1)/5+.026
            y=Y+s*.53*(lo+hi)*.5
            height=ridge-.539*(lo+hi)*.5
            # A rain course overlaps the next and projects a fine shadow on it.
            beam("Course of split slate",(X,y-s*.059,height+.055),(X,y+s*.059,height-.044),
                 1.466,.048,roof,bevel=0)
        for x in (X-.731,X+.731):
            spar((x,Y,ridge+.024),(x,Y+s*.559,Z-.018),a.dark,.058)
        block("Fascia", (X,Y+s*.521,Z), (1.506,.055,.078),a.oak)
    block("Ridge hood",(X,Y,ridge+.041),(1.542,.133,.096),a.oak,.013)
    for s in (-1,1):
        x=X+s*.686
        spar((x,Y,ridge+.035),(x,Y,ridge+.188),a.dark,.061)
        block("Weathered cap",(x,Y,ridge+.171),(.09,.093,.039),a.brass)


def sheet(name, rows, surface, thickness):
    """A weather-tight curved canopy; row points run parallel to the ridge."""
    nx, ny = len(rows[0]), len(rows)
    size = nx * ny
    verts = [(x,y,z-d) for d in (0,thickness) for row in rows for x,y,z in row]
    faces = []
    for j in range(ny-1):
        for i in range(nx-1):
            u = j*nx+i
            quad = (u,u+1,u+nx+1,u+nx)
            faces.extend((quad,tuple(k+size for k in reversed(quad))))
    for i in range(nx-1):
        for u in (i,i+(ny-1)*nx):
            faces.append((u,u+size,u+size+1,u+1))
    for j in range(ny-1):
        for u in (j*nx,(j+1)*nx-1):
            faces.append((u,u+size,u+size+nx,u+nx))
    mesh(name,verts,faces,surface)


def pagoda(a):
    ceramic = material("tile_blue_gray")
    cinnabar = plain("Red lacquer",(.28,.054,.03),.66)
    # The ridge kinks up only at the tips; the hips sweep up more strongly.
    def point(t,v):
        return (X+t*(.601+.164*abs(v)), Y+.554*v,
                Z+.073+.364*(1-abs(v))**2+.164*t**6*(.46+.54*abs(v)))
    spans=4 if a.ore else 6
    for side in (-1,1):
        steps=[side*i/spans for i in range(spans+1)] if a.ore else [side*i/5 for i in range(6)]
        spread=[i/spans for i in range(-spans,spans+1)]
        sheet("Bowed tiles",[[point(u,v) for u in spread] for v in steps],ceramic,.052)
        for u in spread:
            line=[point(u,v) for v in steps]
            tube("Half-round pan cover",line,.029 if abs(u)==1 else .017,ceramic,sides=4 if a.ore else 5)
        eave=[point(u,side) for u in spread]
        tube("Swept bargeboard",[(x,y,z-.045) for x,y,z in eave],.034,cinnabar,sides=6)
        for x in (-.721,.35):
            block("Bracket arm", (x,Y+side*.438,.89),(.216,.239,.052),cinnabar)
            block("Gilded block",(x,Y+side*.501,.924),(.121,.111,.039),a.brass)
    tube("Tidying ridge",[(x,y,z+.029) for x,y,z in (point(i/6,0) for i in range(-6,7))],
         .045,ceramic,sides=8)
    for side in (-1,1):
        x,y,z=point(side,0)
        tube("Ridge horns",[(x-side*.111,y,z-.027),(x,y,z+.034),(x+side*.058,y,z+.124)],
             .034,a.brass,sides=7)


def felt(a):
    # Three tensioned crescents between birch bows. Keep the rope knots at the
    # eave below the cross-pole. The red seam is sewn over the heavy felt.
    # This felt has a stitched underside. Unlike an open awning it must not
    # also receive the atlas packer's duplicate backfaces for two-sided sheets.
    roof=material("cloth_felt").copy()
    roof.name="Double-layered steppe felt"
    band=plain("Oxide embroidered edge",(.264,.071,.042),.88)
    def point(u,v):
        return (X+u*.733,Y+v*.541,Z+.352*(1-v*v)**2-.039*sin((u+1)*1.5*pi)**2+.077)
    rows=[[point(i/6,j/4) for i in range(-6,7)] for j in range(-4,5)]
    sheet("Heavy wool cover",rows,roof,.039)
    for i in range(0,13,4):
        tube("Bowed willow tie",[(x,y,z+.009) for x,y,z in (r[i] for r in rows)],
             .014,a.dark,sides=5)
    for side in (-1,1):
        for idx,width in ((0,.021),(1,.013)):
            row = rows[4+side*(4-idx)]
            tube("Embroidered edging",row,width,band,sides=6)
        post_x=X+side*.702
        spar((post_x,Y,.937),(post_x,Y,1.484),a.oak,.053)
        for s in (-1,1):
            spar((X+side*.571,Y+s*.404,.862),(X+side*.741,Y+s*.548,.109),a.flax,.024)
            block("Rope peg",(X+side*.746,Y+s*.548,.136),(.05,.053,.214),a.oak)
            spar((post_x,Y+s*.483,.975),(post_x,Y,1.356),a.plank,.027)
    tube("Tied spine",[(X-.795,Y,1.408),(X+.795,Y,1.408)],.035,a.oak,sides=9)


def oasis(a):
    clay=material("earth_rammed")
    lime=material("plaster_lime")
    block("Adobe terrace",(X,Y,1.017),(1.4,.947,.129),clay,.017)
    for sign in (-1,1):
        block("Windbreak",(X+sign*.631,Y,1.116),(.122,.958,.157),lime,.013)
        for i in range(3):
            block("Battlement",(X+sign*.632,Y+(i-1)*.40,1.217),(.139,.135,.153),clay)
        x=X+sign*.526
        block("Dressed jamb",(x,.67,.53),(.217,.258,.926),clay,.009)
        block("Capital",(x,.67,.88),(.265,.303,.127),lime)
    for i in range(7):
        block("Projecting beam", (X+(i-3)*.171,-.188,.924),(.071,.188,.076),a.dark)
    fabric=material("cloth_linen")
    # A shade raised between the two windbreaks; no false masonry dome on a shed.
    rows=[[(X+.55*i/4,Y+v,1.196+.174*(i/4)**2+.087*v) for i in range(-4,5)]
          for v in (-.4,0,.4)]
    sheet("Linen shade",rows,fabric,.019)
    for side in (-1,1):
        x=X+.547*side
        for y in (-.103,.696):
            spar((x,y,1.054),(x,y,1.467),a.oak,.043)
            block("Brass boss",(x,y,1.446),(.066,.068,.047),a.brass)
        spar((x,-.131,1.341),(x,.726,1.412),a.oak,.047)


def vault(a):
    tile=material("tile_terracotta")
    chalk=material("stone_limestone")
    def curve(x,idx):
        t=pi*idx/12
        return (x,Y+.522*cos(t),Z+.038+.416*sin(t))
    sheet("Barrel vault",[[curve(x,i) for x in (X-.692,X+.692)] for i in range(13)],tile,.081)
    for x in (X-.689,X-.33,X+.003,X+.348,X+.687):
        row=[curve(x,i) for i in range(13)]
        tube("Masonry arch rib",row,.037,chalk,sides=6)
    for s in (-1,1):
        x=X+.531*s
        # A pair of masonry piers under the springers, with brick banding.
        for y in (-.095,.694):
            block("Springer pier",(x,y,.524),(.185,.161,.924),chalk,.009)
            for z in (.30,.754,.786):
                block("Brick band",(x,y,z),(.20,.176,.024),tile)
            block("Capital",(x,y,.892),(.226,.226,.087),chalk)
        for i in range(6):
            block("Corbel",(X+(i-2.5)*.228,Y+s*.505,.905),(.09,.122,.108),chalk)
        block("Coping",(X,Y+s*.501,.976),(1.48,.108,.076),chalk)
    tube("Terracotta ridge",[(X-.734,Y,1.439),(X+.734,Y,1.439)],.04,tile,sides=8)


def stave(a):
    shingle=material("wood_shingles")
    turf=material("terrain_north_rock" if a.ore else "terrain_steppe_turf")
    for side in (-1,1):
        # Thick split shingles keep the timber dry beneath the mossy sod.
        rows=[[(X+.762*s,Y+side*d,Z+h) for s in (-1,1)]
              for d,h in ((0,.534),(.18,.31),(.5,.062),(.575,.022))]
        sheet("Riven shakes",rows,shingle,.088)
        blanket=[[(X+.159*i,Y+side*d,Z+h+.027*sin(7*d+i*.97))
                  for i in range(-4,5)] for d,h in ((0,.585),(.18,.375),(.38,.228),(.497,.128))]
        sheet("Birch-bark and turf",blanket,turf,.091)
        spar((X-.752,Y+side*.545,Z+.05),(X+.752,Y+side*.545,Z+.05),a.oak,.082)
        # Paired crossed wind boards with a recurved end. The profile is mirrored
        # around each gable, not the same projection painted on two walls.
        x=X+side*.744
        for t in (-1,1):
            strand=[(x,Y+t*dy,Z+h) for dy,h in
                    ((.596,-.063),(.308,.174),(-.136,.702),(-.182,.751),(-.207,.789))]
            for p,q in zip(strand,strand[1:]):
                spar(p,q,a.oak,.069)
            tube("Carved crest",[(x,Y-.193*t,Z+.75),(x,Y-.173*t,Z+.807),
                                 (x,Y-.116*t,Z+.801)],.022,a.brass,sides=6)
            spar((x-side*.046,Y,Z+.045),(x-side*.046,Y+t*.251,Z+.231),a.oak,.055)
        tube("Round gable clasp",[(x-.045,Y,Z+.542),(x+.045,Y,Z+.542)],.061,a.brass)
    tube("Ridgepole",[(X-.774,Y,Z+.592),(X+.774,Y,Z+.592)],.063,a.dark,sides=9)
    for x in (X-.55,X-.206,X+.206,X+.55):
        tube("Willow clips",[(x,Y-.084,Z+.456),(x,Y-.071,Z+.643),(x,Y+.07,Z+.642),
                             (x,Y+.09,Z+.443)],.017,a.flax,sides=5)


def solar(a):
    reed=material("thatch_reed")
    chalk=material("plaster_lime")
    paint=plain("Baked sienna wash",(.36,.09,.037),.84)
    for side in (-1,1):
        rows=[[(X+u,Y+side*d,Z+h) for u in (-w,w)]
              for d,w,h in ((0,.525,.537),(.369,.686,.213),(.602,.766,.046))]
        sheet("Hipped sheets of palm",rows,reed,.087)
        # End hipping continues the two long slopes down over the windbreak.
        ring=[(X+side*w,Y+v*d,Z+h) for d,w,h in
              ((.005,.524,.536),(.368,.686,.21),(.605,.766,.046)) for v in (-1,1)]
        sheet("Hipped thatch return",[ring[:2],ring[2:4],ring[4:]],reed,.087)
        for y in (-.092,.686):
            x=X+side*.527
            block("Battered lime pier",(x,y,.467),(.178,.169,.80),chalk,.011)
            block("Stone foot",(x,y,.173),(.223,.22,.237),a.foot)
            for h in (.318,.768):
                block("Oxide border",(x,y,h),(.195,.181,.047),paint)
        block("Stepped lintel",(X,Y+side*.515,.906),(1.20,.112,.126),chalk)
        for i in range(6):
            x=X+(i-2.5)*.181
            block("Stepped fret",(x,Y+side*.573,.905),(.162,.014,.049),paint)
            block("Stepped fret return",(x-.049,Y+side*.573,.939),(.062,.014,.041),paint)
        for i in range(-8,9):
            x=X+i*.084
            spar((x*.869-.026,Y+side*.328,Z+.257),(x,Y+side*(.619+.03*sin(i*14)),Z-.015),
                 a.flax if i%3==1 else reed,.032)
        for v in (.27,.47):
            h=.557-v*.844
            spar((X-.629,Y+side*v,Z+h),(X+.629,Y+side*v,Z+h),a.oak,.038)
    tube("Bundle along the hip",[(X-.609,Y,Z+.551),(X+.609,Y,Z+.551)],.069,reed,sides=9)
    for x in (X-.502,X-.226,X+.226,X+.502):
        tube("Ridge strap",[(x,Y-.074,Z+.49),(x,Y-.068,Z+.606),(x,Y,Z+.633),
                            (x,Y+.068,Z+.606),(x,Y+.074,Z+.49)],.017,a.dark,sides=5)


def sawtooth(a):
    from task280_iron_materials import guild_surface
    brick=guild_surface("brick",a.work)
    seam=guild_surface("rust_sheet",a.work)
    glass=plain("Honey glass",(.473,.209,.052),.52,.068)
    for i in range(2):
        y=Y-.534+i*.528
        z=Z+.331+i*.163
        sheet("Sheet-iron light scoop",[[(X+u,y+v,h) for u in (-.716,.716)]
                                      for v,h in ((0,z),(.565,Z+.092))],seam,.067)
        block("Transom",(X,y+.046,Z+(z-Z)*.5),(1.321,.055,z-Z),a.dark)
        block("Ribbed factory glass",(X,y+.013,Z+(z-Z)*.5),(1.252,.028,z-Z-.155),glass)
        for j in range(-4,5):
            x=X+.152*j
            spar((x,y-.004,Z+.033),(x,y-.004,z-.032),a.iron,.026)
            spar((x,y-.014,z+.008),(x,y+.565,Z+.107),a.iron,.021)
        for s in (-1,1):
            x=X+.671*s
            vertices=[(x+dx,y+v,h) for dx in (-.034,.034)
                      for v,h in ((0,Z+.004),(0,z-.027),(.546,Z+.022))]
            mesh("Brick gable",vertices,[(0,1,2),(3,5,4),(0,3,4,1),(1,4,5,2),(2,5,3,0)],brick)
            spar((x,y-.042,z+.006),(x,y+.584,Z+.104),a.iron,.064)
    for y in (-.115,.708):
        x=X-.578
        block("Brick pier",(x,y,.521),(.176,.185,.916),brick,.008)
        block("Black iron wall plate",(x,y,.856),(.225,.226,.087),a.iron)
    # Square stacked air vent with visible throat, not a constantly lit furnace.
    x,y=X-.431,Y+.319
    block("Brick air intake",(x,y,1.257),(.244,.222,.751),brick,.01)
    block("Vent cap",(x,y,1.608),(.314,.285,.079),a.iron,.005)
    for s in (-1,1):
        block("Open vent end",(x+s*.099,y,1.715),(.041,.202,.165),a.iron)
        block("Vent band",(x,y,1.694+s*.041),(.176,.211,.027),a.oak)
    block("Rain hood",(x,y,1.807),(.312,.292,.062),seam,.008)


def canopy(a):
    roof = {"west_europe":slate,"east_asia":pagoda,"steppe_nomad":felt,
            "desert_oasis":oasis,"byzantine_med":vault,"nordic_viking":stave,
            "meso_sun":solar,"ironforge_guild":sawtooth}
    roof[a.style](a)
