"""Region-specific merchant architecture. Roofs include their own verge,
ridge and drying apertures; dimensions below include the weather overhang.
"""
from math import cos, sin, tau

from artisan_production_roofs import sheet
from artisan_production_yards import block, spar
from mesh import material, mesh, profile_z, tube


def gable(a,x,y,z,w,d,h):
    north = a.style=="nordic_viking"
    cover = material("terrain_steppe_turf" if north else "tile_slate")
    for side in (-1,1):
        u=x+side*(w/2-.136)
        verts=[(u+t,v,s) for t in (-.049,.049) for v,s in
               ((y-d/2+.088,z-.058),(y+d/2-.088,z-.058),(y,z+h-.039))]
        mesh("Timber gable",verts,[(0,1,2),(3,4,5),(0,3,4,1),(1,4,5,2),(2,5,3,0)],a.wall)
        p=u+side*.054
        spar((p,y,z-.025),(p,y,z+h),a.dark,.052)
        for sign in (-1,1):
            spar((p,y,z+.025),(p,y+sign*d*.231,z+h*.46),a.oak,.048)
        for i in range(4):
            s,t=i*.25,i*.25+.273
            def at(v):
                # A slight kick at the lower edge sheds rain onto the
                # next course without two shingle faces sharing a plane.
                lap = .033*(v-s)/(t-s)
                return (x,y+side*v*d*.49,z+h*(1-v)+.012+lap)
            spar(at(s),at(t),cover,w,.094 if north else .063)
        block("Dark barge beam",(x,y+side*d*.487,z-.022),(w+.013,.074,.097),a.dark)
        for sign in (-1,1):
            p=x+sign*w*.49
            top=.112 if north else .01
            spar((p,y-side*top,z+h+top+.052),(p,y+side*d*.52,z-.037),a.oak,.079)
            if north:
                spar((p,y-side*.086,z+h+.143),(p,y-side*.197,z+h+.155),a.dark,.065)
    block("Ridge hood",(x,y,z+h+.044),(w+.073,.121,.107),a.dark)
    for side in (-1,1):
        block("Ridge peg",(x+side*w*.422,y,z+h+.11),(.063,.077,.182),a.oak)
    if not north:
        # The counting loft looks into the courtyard from a transverse gable.
        front=y-d*.461
        top=z+h*.876
        half=w*.165
        depth=d*.414
        verts=[(x+dx,v,s) for v in (front,front+depth) for dx,s in
               ((-half,z-.032),(half,z-.032),(half,z+.236),(0,top),(-half,z+.236))]
        faces=[tuple(range(5)),tuple(range(5,10))]
        faces.extend((i,(i+1)%5,5+(i+1)%5,5+i) for i in range(5))
        mesh("Counting loft",verts,faces,a.lime)
        for side in (-1,1):
            spar((x,front+depth*.5,top+.038),(x+side*half*1.17,front+depth*.5,z+.19),
                 cover,depth+.142,.074)
            spar((x,front-.077,top+.045),(x+side*half*1.178,front-.077,z+.174),a.dark,.052)
            block("Carved shutter",(x+side*half*.251,front-.019,z+.155),
                  (half*.419,.052,.234),a.oak)
        block("Sill",(x,front-.046,z+.025),(half*1.86,.116,.058),a.dark)
        spar((x,front-.056,z+.019),(x,front-.056,top),a.dark,.043)


def hip(a,x,y,z,w,d,h,roof,peak=.56):
    rings=((1,0),(1,.079),(peak,h))
    v=[(x+u*w*.5*r,y+t*d*.5*r,z+dz) for r,dz in rings
       for u,t in ((-1,-1),(1,-1),(1,1),(-1,1))]
    f=[tuple(range(4)),tuple(range(8,12))]
    f.extend((i*4+j,i*4+(j+1)%4,i*4+4+(j+1)%4,i*4+4+j) for i in range(2) for j in range(4))
    mesh("Hipped market roof",v,f,roof)
    for j in range(4):
        spar(v[4+j],v[8+j],roof,.066)
    return v


def jade(a,x,y,z,w,d,h):
    tile = material("tile_blue_gray")
    def point(u,v):
        return (x+u*w*(.376+.122*abs(v)),y+v*d*.5,
                z+h*(.138+.705*(1-abs(v))**2+.255*u**6))
    for sign in (-1,1):
        vs = [sign*i/4 for i in range(5)]
        us = [j/4 for j in range(-4,5)]
        sheet("Two eaves with lifted corners",[[point(u,v) for u in us] for v in vs],tile,.073)
        for u in us[::2]:
            tube("Glazed roll", [point(u,v) for v in vs], .041 if abs(u)==1 else .019,
                 tile,sides=5)
        block("Painted lintel",(x,y+sign*d*.417,z+.016),(w*.927,.078,.105),a.red)
        p=x+sign*w*.382
        v=[(p+sign*r,y+t*d*.394,z+u*h) for r in (-.033,.03)
           for t,u in ((-1,0),(1,0),(0,.883))]
        mesh("Canted gable",v,[(0,1,2),(3,4,5),(0,3,4,1),(1,4,5,2),(2,5,3,0)],a.wall)
        for side in (-1,1):
            spar((p,y,z+h*.783),(p,y+side*d*.404,z+.02),a.red,.052)
    tube("High ceramic spine",[point(i/5,0) for i in range(-5,6)],.058,tile,sides=7)
    for side in (-1,1):
        edge=point(side,0)
        tube("Eave beast", [edge,(edge[0]+side*.095,y,edge[2]+.052),
             (edge[0]+side*.121,y,edge[2]+.134)],.053,tile,sides=6)


def roof_dome(a,x,y,z,r,surface):
    profile_z("Plastered dome",[(r*k,z+j*r) for k,j in ((.93,-.13),(1,.036),
              (1,.163),(.919,.48),(.71,.79),(.375,.996),(.064,1.084))],
              surface,center=(x,y),sides=16,cap=True)
    profile_z("Dome finial",[(r*k,z+j*r) for k,j in ((.121,1.03),(.093,1.16),(.006,1.32))],
              a.brass,center=(x,y),sides=8,cap=True)


def kasbah(a,x,y,z,w,d,h):
    block("Earth roof",(x,y,z+.066),(w,d,.147),a.sand,.017)
    for side in (-1,1):
        block("Outer wall",(x+side*(w/2-.06),y,z+.174),(.114,d,.192),a.lime)
        for i in range(4):
            block("Parapet tooth",(x+side*(w/2-.06),y+(i-1.5)*d*.276,z+.309),
                  (.114,d*.131,.118),a.sand)
        block("Low parapet",(x,y+side*(d/2-.071),z+.158),(w-.163,.097,.117),a.lime)
    for i in range(9):
        block("Cedar rafter",(x+(i-4)*w*.10,y-d*.468,z+.03),(.077,.202,.071),a.dark)
    roof_dome(a,x-w*.159,y,z+.146,d*.419,a.lime)
    roof_dome(a,x+w*.219,y,z+.143,d*.269,a.lime)


def mediterranean(a,x,y,z,w,d,h):
    tile=material("tile_terracotta")
    hip(a,x,y,z,w,d,h*.674,tile,.312)
    for side in (-1,1):
        block("Tiled cornice",(x,y+side*(d*.5-.047),z+.058),(w+.03,.109,.085),tile)
        for i in range(9):
            block("Stone dentil",(x+(i-4)*w*.109,y+side*d*.435,z-.049),(.109,.107,.122),a.lime)
    # A pale clerestory admits light into the deeper space beneath the hip.
    u=z+h*.581
    block("White roof lantern",(x,y,u+.132),(w*.287,d*.267,.31),a.stone)
    for side in (-1,1):
        for i in (-1,0,1):
            p=x+i*w*.081
            block("Tall vent",(p,y+side*d*.132,u+.176),(w*.043,.034,.162),a.shade)
    hip(a,x,y,u+.264,w*.387,d*.438,h*.277,tile,.343)
    tube("Clay ridge",[(x-w*.107,y,u+.264+h*.277),(x+w*.107,y,u+.264+h*.277)],.045,tile,sides=7)


def thatch(a,x,y,z,w,d,h):
    block("Limestone cornice",(x,y,z+.062),(w*.959,d*.945,.155),a.stone)
    for sign in (-1,1):
        for dz,mat in ((.012,a.red),(.134,a.ceramic)):
            block("Painted binding",(x,y+sign*d*.469,z+dz),(w*.961,.046,.059),mat)
    # Thick, overlapping hipped courses and a rounded bound reed ridge.
    for i in range(3):
        width=w*(1-i*.14)
        depth=d*(1-i*.246)
        v=[(x+t*uw*.5,y+s*ud*.5,z+.14+dz+h*i*.227)
           for uw,ud,dz in ((width,depth,0),(width,depth,.059),
                             (width-.164*w,depth-.311*d,h*.26+.049))
           for t,s in ((-1,-1),(1,-1),(1,1),(-1,1))]
        f=[tuple(range(4)),tuple(range(8,12))]
        f.extend((4*i+j,4*i+(j+1)%4,4*i+4+(j+1)%4,4*i+4+j) for i in (0,1) for j in range(4))
        mesh("Dressed ends of the reed",v,f,a.thatch)
    top=z+.189+h*.711
    tube("Bundle of palm fibre",[(x-w*.29,y,top),(x+w*.29,y,top)],d*.116,a.thatch,sides=10)
    for i in (-2,-1,0,1,2):
        p=x+i*w*.124
        tube("Cordage",[(p-.018,y,top),(p+.018,y,top)],d*.121,a.oak,sides=10)


def copper(a,x,y,z,w,d,h):
    from task280_iron_materials import guild_surface
    metal=guild_surface("sheet",a.work)
    verdigris=guild_surface("verdigris",a.work)
    hip(a,x,y,z,w,d,h*.43,metal,.581)
    for side in (-1,1):
        for i in range(-3,4):
            p=i*w*.115
            spar((x+p,y+side*d*.506,z+.073),(x+p*.581,y+side*d*.293,z+h*.447),a.iron,.031)
    r=min(w*.18,d*.391)
    top=z+h*.43
    profile_z("Octagonal cupola",[(r*.828,top-.073),(r,top+.069),(r*.891,top+.123),
              (r*.891,top+h*.667)],a.wall,center=(x,y),sides=8,cap=True)
    for i in range(8):
        p=x+.87*r*cos(tau*i/8)
        q=y+.87*r*sin(tau*i/8)
        spar((p,q,top+.042),(p,q,top+h*.712),a.iron,.067)
    top+=h*.648
    profile_z("Folded copper cap",[(r*1.296,top),(r*1.362,top+.077),
              (r*.781,top+.175),(r*.431,top+.276),(.042,top+.441)],verdigris,
              center=(x,y),sides=8,cap=True)
    profile_z("Cast ball",[(.037,top+.413),(.077,top+.491),(.009,top+.583)],
              a.brass,center=(x,y),sides=8,cap=True)


def roof(a,x,y,z,w,d,h):
    {"west_europe":gable,"nordic_viking":gable,"east_asia":jade,"desert_oasis":kasbah,
     "meso_sun":thatch,"ironforge_guild":copper,"byzantine_med":mediterranean}[a.style](a,x,y,z,w,d,h)
