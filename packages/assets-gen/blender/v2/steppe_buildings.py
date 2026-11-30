"""Khanate village: low felt roofs, larch framing and raised working decks."""

from math import cos, pi, sin, tau

from building_fittings import banner, foundation
from mesh import beam, box, mesh, plain, profile_z, trim_uv, tube
from steppe_nomad import FELT, PALE_WOOD, STONE, TIMBER

STYLE = "steppe_nomad"


def dwelling(radius, center, floor, height):
    crown = floor+height
    profile_z("Dark timber ring sill",[(radius*.94,floor),(radius,floor+.115)],TIMBER,center=center,sides=20,cap=True)
    profile_z("Felt-covered lattice wall",[(radius,floor+.11),(radius,floor+height*.61)],
              FELT,center=center,sides=24)
    profile_z("Curving felt roof",[(radius*1.05,floor+height*.59),(radius*1.064,floor+height*.64),
              (radius*.86,floor+height*.78),(radius*.52,crown-.15),(radius*.21,crown)],FELT,center=center,sides=32)
    profile_z("Oil-darkened smoke crown",[(radius*.23,crown-.052),(radius*.22,crown+.026),
              (radius*.14,crown+.022),(radius*.14,crown-.053)],TIMBER,center=center,sides=22)
    band=profile_z("Larch red woven perimeter",[(radius*1.005,floor+height*.48),
                  (radius*1.003,floor+height*.57)],STYLE,center=center,sides=24)
    trim_uv(band,STYLE,"woven_diamond",closed=True)
    for i in range(12):
        a = tau*i/12
        rings = ((radius*1.068,floor+height*.63), (radius*.86+.015,floor+height*.785),
                 (radius*.53,crown-.139),(radius*.22,crown+.004))
        tube("Raised eaves seam",[(center[0]+r*cos(a),center[1]+r*sin(a),z) for r,z in rings],
             .012,PALE_WOOD,sides=5)
        if i not in (8,9,10):
            r=radius*1.013
            tube("Sewn tension seam over lower felt panels",[(center[0]+r*cos(a+k*.027),center[1]+r*sin(a+k*.027),
                 floor+height*(.13+k*.127)) for k in range(4)],.009,TIMBER,sides=5)


def doorway(x, y, floor, width, height):
    box("Dark recess under door lintel",(x,y+.02,floor+height*.5),(width,.024,height),
        plain("Shaded felt interior",(.043,.029,.02)),bevel=.005)
    for sign in (-1,1):
        box("Scarfed door jamb",(x+sign*width*.52,y,floor+height*.5),(.103,.14,height+.077),TIMBER)
    box("Deep larch header",(x,y-.025,floor+height),(width+.19,.17,.139),TIMBER,bevel=.017)
    box("Worn threshold",(x,y-.104,floor-.011),(width+.12,.20,.081),PALE_WOOD,bevel=.018)


def house(w, d, decals):
    radius = .39*min(w,d)
    dwelling(radius,(0,.105),.10,1.36)
    y=.105-radius
    doorway(0,y-.061,.17,.42,.74)
    banner(STYLE,decals,(.37,y-.144,1.13),.39,.63)


def pavilion(x, y, width, depth, eave, rise, *, cloth=FELT, sidewall=False):
    # A taut cloth saddle, segmented at the lashing points of the larch rafters.
    count = 7
    roof = []
    for i in range(count):
        s=i/(count-1)
        px=x+width*(s-.5)
        sag=.045*sin(pi*s*3)**2
        for row in (-1,0,1):
            roof.append((px,y+row*depth/2,eave+rise*(1-abs(row))-sag))
    sheet=[(3*i+j,3*i+3+j,3*i+4+j,3*i+1+j) for i in range(count-1) for j in range(2)]
    base=len(roof)
    border=[i*3 for i in range(count)]+[base-2,base-1]+[i*3+2 for i in range(count-2,-1,-1)]+[1]
    faces=sheet+[tuple(index+base for index in face[::-1]) for face in sheet]
    faces.extend((a,b,b+base,a+base) for a,b in zip(border,border[1:]+border[:1],strict=True))
    mesh("Double-faced tensioned felt roof",roof+[(px,py,pz-.024) for px,py,pz in roof],faces,cloth,smooth=False)
    for sign in (-1,1):
        py = y+sign*depth*.43
        rim=0 if sign < 0 else 2
        tube("Rolled felt roof edge",[roof[3*i+rim] for i in range(count)],.023,"cloth_wool",sides=6)
        beam("Heavy larch purlin",(x-width*.49,py,eave-.082),(x+width*.49,py,eave-.082),.076,.09,TIMBER)
        for s in (-.43,0,.43):
            px = x+width*s
            beam("Tall leather-lashed upright",(px,py,.09),(px,py,eave-.059),.102,.105,TIMBER)
            beam("Tied edge rafter",(px,y+sign*depth*.51,eave-.012),(px,y,eave+rise),.048,.057,PALE_WOOD)
            beam("Knee brace",(px,py,eave-.381),(px-width*.095,py,eave-.089),.06,.061,TIMBER)
            tube("Leather lashing around timber joint",[(px-.044,py-.068,eave-.079),(px-.049,py+.061,eave-.112),
                 (px+.054,py+.067,eave-.140),(px+.057,py-.063,eave-.162)],.012,"cloth_wool",sides=5)
    if sidewall:
        box("Dark wall trellis and felt infill",(x,y+depth*.41,(eave+.19)/2),
            (width*.88,.065,eave-.19),TIMBER)
    return y-depth*.45


def barracks(w, d, decals):
    box("Long dark drill deck",(0,0,.17),(w*.91,d*.75,.18),TIMBER,bevel=.018)
    y=pavilion(0,.25,w*.93,d*.66,1.99,.37,sidewall=True)
    for x in (-.83,.78):
        beam("Ash bows duty rack",(x-.27,y+.08,.65),(x+.32,y+.08,.65),.083,.073,PALE_WOOD)
        for i in range(3):
            a=x+(i-1)*.15
            tube("Braced recurve bow",[(a-.075,y+.02,.27),(a+.078,y-.036,.46),
                 (a+.084,y-.041,.84),(a-.063,y+.02,1.00)],.016,PALE_WOOD,sides=5)
    banner(STYLE,decals,(0,y-.067,1.99),.67,.77)


def lumber_camp(w, d, decals):
    y=pavilion(.03,.32,w*.83,d*.60,1.18,.32)
    for i in range(5):
        x=-.66+i*.283
        beam("Larch log visibly stacked",(x,-.75,.20),(x,.68,.22),.197,.20,"wood_bark",bevel=.036)
    beam("Split sawbuck",(-.66,-.50,.50),(.67,-.49,.57),.098,.11,PALE_WOOD)
    for x in (-.52,.53):
        beam("Tied trestle A-post",(x,-.64,.13),(x,-.46,.62),.061,.076,TIMBER)
        beam("Tied trestle A-post",(x,-.30,.13),(x,-.46,.62),.061,.076,TIMBER)
    banner(STYLE,decals,(.24,y-.096,1.27),.46,.52)


def mining_camp(w, d, decals):
    y=pavilion(.21,.30,w*.66,d*.55,1.30,.30,cloth="cloth_linen")
    for i in range(3):
        x=-.60+i*.38
        profile_z("Woven ore basket",[(.105,.095),(.17,.14),(.181,.34),(.17,.41)],
                  "thatch_reed",center=(x,-.58),sides=14)
        profile_z("Ore fill",[(.168,.36),(.12,.445),(.036,.48)],STONE,center=(x,-.58),sides=9,cap=True)
    beam("Sluice-like washing trough",(-.53,.55,.76),(-.48,-.24,.42),.29,.10,PALE_WOOD)
    beam("Washing trough larch horse",(-.52,.39,.10),(-.52,.39,.73),.123,.103,TIMBER)
    banner(STYLE,decals,(-.57,y-.10,1.40),.44,.61,floor=.09)


def mill(w, d, decals):
    # Open pivot mill on a shallow deck, grain baskets under the single felt cap.
    cx,cy=.03,.23
    box("Low larch grinding platform",(0,0,.21),(w*.79,d*.81,.30),TIMBER,bevel=.028)
    profile_z("Quern bed",[(.32,.36),(.35,.40),(.345,.48),(.30,.51)],STONE,center=(cx,-.48),sides=18,cap=True)
    profile_z("Rotary millstone",[(.31,.50),(.32,.55),(.30,.63),(.27,.68)],"stone_ashlar",
              center=(cx,-.48),sides=18,cap=True)
    beam("Millstone cranked wood lever",(cx,-.48,.684),(.56,-.48,.90),.055,.066,TIMBER)
    for x in (-.57,.63):
        for y in (-.38,.69):
            beam("Granary canopy support",(x,y,.35),(x,y,1.51),.095,.092,TIMBER)
    profile_z("Low grain mill canopy",[(.736,1.45),(.744,1.50),(.59,1.64),(.26,1.82),(.09,1.85)],
              FELT,center=(cx,cy),sides=28,cap=True)
    banner(STYLE,decals,(0,-.54,1.50),.48,.56)


def watch_tower(w, d, decals):
    for x in (-.38,.38):
        for y in (-.36,.36):
            beam("Battered larch tower leg",(x,y,.095),(x*.72,y*.72,2.33),.117,.115,TIMBER)
    for sign in (-1,1):
        beam("Cross-lashed tower leg",(-.35,sign*.34,.28),(.29,sign*.27,1.85),.071,.065,PALE_WOOD)
        beam("Cross-lashed tower leg",(.35,sign*.34,.28),(-.29,sign*.27,1.85),.071,.065,PALE_WOOD)
    box("Raised shooting deck",(0,0,1.89),(w*.89,d*.85,.14),TIMBER)
    for sign in (-1,1):
        box("Shooting gallery screen",(sign*.35,0,2.15),(.066,.78,.46),TIMBER,bevel=.006)
    profile_z("Octagonal felt watch cap",[(.477,2.38),(.483,2.429),(.34,2.58),(.09,2.79)],
              FELT,sides=8,cap=True)
    banner(STYLE,decals,(0,-.39,2.39),.47,.66)


def market(w, d, decals):
    for x,y,r in ((-.80,.61,.55),(.75,.48,.61),(.63,-.87,.43)):
        pavilion(x,y,2*r,.87,1.28,.19,cloth="cloth_linen")
        box("Woven good display mat",(x,y-.28,.102),(r*1.85,.48,.03),"thatch_reed",bevel=.007)
        for i in range(3):
            profile_z("Ceramic trade cargo",[(.068,.125),(.105,.19),(.089,.31),(.052,.365),(.061,.386)],
                      "tile_terracotta",center=(x+(i-1)*r*.55,y-.25-.07*(i%2)),sides=11,cap=True)
    banner(STYLE,decals,(-.72,-.46,1.80),.62,.71,floor=.083)


def stable(w, d, decals):
    y=pavilion(0,.30,w*.90,d*.71,1.68,.44,sidewall=True)
    for x in (-.84,0,.84):
        for shift in (-.36,.36):
            beam("Pony stall divide",(x+shift,y+.19,.42),(x+shift,y+1.06,.42),.066,.091,TIMBER,bevel=.006)
            beam("Upright stake with rail tenon",(x+shift,y+.38,.091),(x+shift,y+.38,.76),.075,.074,TIMBER)
        box("Low pony feed bin",(x,y+.23,.325),(.48,.32,.26),PALE_WOOD)
        box("Coarse winter fodder",(x,y+.23,.448),(.43,.27,.067),"thatch_straw",bevel=.024)
    banner(STYLE,decals,(0,y-.11,1.68),.62,.61)


def stone_wall(w, d, decals):
    box("Battered rubble steppe wall",(0,0,.48),(w,d*.74,.88),STONE,bevel=.04)
    box("Dark split-log parapet base",(0,0,.94),(w,d*.69,.158),TIMBER,bevel=.014)
    for i in range(4):
        x=w*((i+.5)/4-.5)
        beam("Parapet uprights",(x,-.235,.95),(x,-.235,1.22+(i%2)*.07),.107,.109,TIMBER)
    banner(STYLE,decals,(0,-.318,1.207),.40,.53)


def stone_gate(w, d, decals):
    for sign in (-1,1):
        x=sign*w*.393
        box("Rammed earth gate cheek",(x,0,.39),(w*.21,d*.80,.68),STONE,bevel=.024)
        beam("Charred larch gate post",(x,0,.39),(x,0,1.48),.136,.139,TIMBER,bevel=.012)
        beam("Canted gate bracket",(x,0,.98),(sign*.212,0,1.47),.087,.094,PALE_WOOD)
    box("Tied gateway purlin",(0,0,1.46),(w,.23,.13),TIMBER,bevel=.014)
    box("Tamped earth wicket",(0,-.061,.55),(.658,.067,.86),PALE_WOOD,bevel=.015)
    beam("Wicket diagonal brace",(-.29,-.103,.21),(.29,-.103,.88),.052,.064,TIMBER)
    banner(STYLE,decals,(0,-.19,1.48),.50,.54)


def build(logical, footprint, decals):
    foundation("Grounded rammed clay lot",footprint,.09,"earth_rammed")
    globals()[logical](*footprint,decals)
