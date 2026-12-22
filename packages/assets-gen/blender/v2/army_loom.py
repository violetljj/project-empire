"""Tailored garment pages. Author in linear millitile panels, never screen space.

The original team flag, normal and occlusion islands of equipment stay put.
Use one narrow strip on each existing page; preserve padding through mip 3.
"""
from pathlib import Path
from tempfile import TemporaryDirectory

import imbuf
import numpy as np


# Local dyes (unbleached wool, facing, tape). Team panels retain the shader dye.
DYES = {
    "west_europe": ((79, 57, 40), (50, 34, 27), (153, 113, 65)),
    "nordic_viking": ((69, 62, 55), (61, 32, 24), (162, 122, 78)),
    "east_asia": ((47, 59, 63), (82, 37, 24), (167, 123, 68)),
    "steppe_nomad": ((75, 50, 34), (36, 53, 53), (151, 98, 49)),
    "desert_oasis": ((128, 98, 67), (40, 59, 57), (176, 137, 78)),
    "byzantine_med": ((84, 43, 41), (44, 27, 39), (174, 122, 57)),
    "meso_sun": ((115, 79, 45), (37, 67, 59), (188, 133, 53)),
    "ironforge_guild": ((54, 58, 59), (68, 38, 26), (152, 94, 54)),
}
WIDTH = 192
HEIGHTS = dict(coat=302, sleeve=188, leg=176, leather=76, face=154,
               hand=90, mantle=170, blanket=174)


def bell(x, radius):
    return np.exp(-np.square(x / radius))


def pigment(key, part, height, waist, seed):
    """Return three registered PBR tiles. Low frequency cotton folds survive RTS zoom."""
    style = next((s for s in DYES if key.endswith(s)), "meso_sun")
    cloth, lining, trim = np.asarray(DYES[style], dtype=float)
    rich = any(s in key for s in ("king_", "official", "cataphract", "paladin", "royal_"))
    iron = any(s in key for s in ("knight_", "halberdier", "cataphract", "shield_swordsman", "paladin"))
    work = any(s in key for s in ("villager", "captive", "pioneer"))
    if work:
        cloth = cloth * .68 + np.array([41., 34., 24.])
        trim = np.array([126., 93., 59.])
    j, i = np.mgrid[:height, :WIDTH]
    x = (i-95.5)/84.
    y = (height-12.-j)/(height-24.)
    u = np.abs(x)
    noise = np.random.default_rng(seed).normal(size=i.shape)
    twill = np.sin(i*1.82+j*.72)*np.sin(j*1.95) + .45*np.cos(.63*i-.8*j)
    grain = noise*.021 + .036*twill
    rgb = np.broadcast_to(cloth, (*x.shape, 3)).copy()
    rough = np.full_like(x, 221.)
    metal = np.zeros_like(x)
    bump = grain*1.3
    shade = 1.+grain
    def paint(mask, color):
        t = np.clip(mask,0.,1.)[:,:,None]
        rgb[:] = rgb*(1.-t) + np.asarray(color)*t

    if part in ("coat", "blanket", "mantle"):
        if part == "blanket":
            rgb[:] = cloth*1.18
        if part == "mantle":
            rgb[:] = lining*1.22
        seam = .065+.018*np.sin(x*5.)
        pleat = 16.*x + .6*np.sin(5.*x+y*3.) + (.4-y)*1.9
        folds = np.sin(pleat) - .48*np.sin(2.*pleat-.55)
        trough = bell(np.sin(pleat*.5+.53),.27)
        bump += .76*folds-.8*trough
        shade += .079*folds-.16*trough-.13*u**3
        if part == "coat":
            # A wrapped neckline, asymmetric riding closure, or straight tabard.
            edge = u-.38+.95*(.96-y)
            if style in ("east_asia", "steppe_nomad"):
                edge = np.minimum(.4-x-1.47*(.99-y), x+.42-1.04*(.99-y))
                edge = np.where(y<.66, x+.12+(.66-y)*1.18, edge)
            elif style in ("desert_oasis", "west_europe"):
                edge = u-.37+np.minimum(.37,1.25*(1.-y))
            elif style in ("byzantine_med", "ironforge_guild"):
                edge = u-.37+.055*np.cos(y*4.)
            elif style == "meso_sun":
                edge = np.maximum(.82-y, u-.46)
            if iron:
                # Small overlapping plates. Keep the gambeson visible below the girdle.
                course = (y-waist)*13.
                joint = np.abs(((x*7.+.5*(np.floor(course)%2))%1.)-.5)
                rim = (course+.14*joint**2)%1.
                plates = (y>waist+.03)&(y<.87)
                paint(plates, (66.,70.,69.))
                metal[plates] = 155
                rough[plates] = 151
                shade += plates*(.24*rim-.31*bell(rim,.13)-.27*bell(joint,.045))
                bump += plates*(rim-.55*bell(joint,.065))
            opening = (y>waist+.025)
            paint(opening*(abs(edge)<.082),lining)
            paint(opening*bell(abs(edge)-.066,.011),trim)
            shade -= opening*.30*bell(edge-.092,.022)
            bump += opening*.86*bell(edge,.084)
            # Tension at the belt; folds fan out below, not straight from the neck.
            tuck = y-waist-.063-.032*np.sin(3.4*x)
            shade += .16*bell(tuck,.031)-.26*bell(tuck+.028,.022)
            bump += 1.4*bell(tuck,.033)
            paint(np.abs(y-waist)<.044,(43,25,16))
            paint(bell(np.abs(y-waist)-.032,.004)*(.6+.38*np.cos(i*.93)),trim)
            buckle = np.maximum(abs(y-waist)/.03,abs(x+.06)/.117)
            paint(bell(buckle-1.,.20),trim)
            metal[buckle<1.11] = 122
            rough[buckle<1.11] = 159
            shade -= .24*bell(y-waist+.05,.015)
        if part=="mantle":
            fall = .52+.39*u-.12*np.cos(3.3*x)
            line = y-fall
            paint(line>.0,cloth*.90)
            paint(bell(line,.026),trim*.76)
            paint(bell(line-.066,.019)*(.56+.39*np.cos(i*.83)),trim)
            shade -= .36*bell(line+.048,.045)
            bump += .92*bell(line,.046)
            pin=np.hypot(x*1.3,y-.41)
            paint(bell(pin-.065,.018),(171,121,58))
            metal[pin<.076]=174
            rough[pin<.076]=140.
        # Turned hem, double braid on ceremonial dress, restrained on workwear.
        paint(y<seam+.038,lining)
        paint(bell(y-seam-.033,.007),trim)
        paint(bell(y-seam+.015,.009)*(.6+.35*np.cos(i*.63)),trim)
        if rich or part == "blanket":
            paint(bell(y-seam-.03*np.abs(np.sin(x*21.)),.011),trim)
        bump += .86*bell(y-seam,.044)
        shade -= .22*bell(y-seam-.056,.013)

    if part in ("leg","sleeve"):
        leg = part=="leg"
        if leg:
            rgb[:] = cloth*.26 + np.array([34.,29.,24.])
        elif iron:
            rgb[:] = (55.,46.,39.)
        else:
            rgb[:] = cloth*.79 + lining*.27
        elbow = .48 if leg else .405
        crease = y-elbow+.052*np.sin(x*2.6+.8)
        fold = .17*np.sin(64.*crease+2*np.cos(x*3.1))*bell(crease,.174)
        shade += fold-.20*bell(crease,.027) + .073*np.sin(x*12.+y*3.2)
        bump += 5.*fold+.42*np.sin(x*12.+y*3.2)
        cuff = .258 if leg else (.36 if iron else .165)
        paint(y<cuff,(49.,30.,19.) if not iron else (46.,38.,30.))
        rough[y<cuff] = 181.
        paint(bell(y-cuff+.02,.009),trim*.77)
        paint(bell(y-cuff+.115,.014),lining*.76)
        paint(bell(y-cuff-.043,.013),cloth*1.27)
        bump += .75*bell(y-cuff,.028)
        shade -= .29*bell(y-cuff-.016,.014)
    if part=="leather":
        rgb[:] = (53.,29.,16.)
        rough[:] = 167.
        paint(bell(abs(y-.5)-.35,.036)*(.60+.40*np.cos(i*1.23)),trim)
        paint(bell(np.maximum(u/.13,abs(y-.5)/.42)-1.,.16),trim)
        shade += .16*np.sin(3.14*y)-.2
        bump += .65*bell(abs(y-.5)-.40,.043)
    if part=="face":
        # A miniature portrait: dark lids, no bright white dots. Coordinates
        # refer to the nasal tip and brow, not the top of the helmet.
        x,y=x*51.,(y-.5)*103.
        u=np.abs(x)
        skin = np.asarray((162.,110.,84.))
        rgb[:] = skin
        rough[:] = 199.
        eye = y-8.3-.07*(u-13.)
        lid = bell(eye,1.62)*bell(u-12.,6.7)
        orbit = bell(eye,5.5)*bell(u-13.,9.)
        brow = bell(eye-4.+.043*(u-13.)**2,1.78)*bell(u-13.,8.4)
        lip = bell(y+10.7+.015*x*x,1.02)*bell(x,8.7)
        shade += .15*bell(x,4.)*bell(y-2.,9.)-.26*orbit-.21*bell(y+17.,9.)
        shade += .19*bell(u-16.,7.)*bell(y+1.,5.)
        paint(bell(y+4.,5.)*bell(u-17.,8.)*.34,(169.,72.,49.))
        paint(lid*1.55+brow*1.2,(42.,24.,19.))
        paint(lip+bell(y+2.,1.)*bell(u-3.1,1.7),(78.,36.,25.))
        bump = -.68*orbit+.39*brow-.35*lip
    if part=="hand":
        rgb[:] = (151.,97.,70.) if work or not iron else (62.,41.,27.)
        rough[:] = 194.
        crease = np.cos(25.*x+1.3*y)
        shade += (.07*crease-.16*bell(crease+1.,.24))*bell(y-.32,.28)
        bump += .21*crease
        paint(y>.86,lining)
    rgba = np.full((*x.shape,4),255,dtype=np.uint8)
    rgba[:,:,:3] = np.clip(rgb*shade[:,:,None],8.,230.)
    orm = np.full_like(rgba,255)
    orm[:,:,1] = np.clip(rough+4*noise,94.,244.)
    orm[:,:,2] = metal
    normal = np.full_like(rgba,255)
    dy,dx=np.gradient(bump)
    vec=np.stack((-dx,dy,np.ones_like(dx)),axis=2)
    normal[:,:,:3] = 127.5*(1.+vec/np.linalg.norm(vec,axis=2,keepdims=True))
    return {"base":rgba,"normal":normal,"orm":orm}


def weave(g,key,panels,uv,work,waist):
    tiles=[]
    offset=0
    for index,(name,height) in enumerate(HEIGHTS.items()):
        if not panels.get(name):
            continue
        pages=pigment(key,name,height,waist,index)
        tiles.append((name,offset,height,pages))
        offset+=height
    changes={}
    with TemporaryDirectory(dir=work) as temp:
        path=Path(temp)/"loom.png"
        for im in g.document["images"]:
            page=im["name"].removeprefix("VAT atlas ")
            if page=="ao":
                continue
            view=im["bufferView"]
            path.write_bytes(g.view(view))
            old=imbuf.load(str(path))
            w,h=old.size
            if offset>h or w+WIDTH>2048:
                raise ValueError(f"{key}: atlas budget")
            new=imbuf.new((w+WIDTH,h),planes=32)
            try:
                with old.with_buffer() as src,new.with_buffer(write=True) as dst:
                    dst=np.asarray(dst)[::-1]
                    dst[:,:w]=np.asarray(src)[::-1]
                    dst[:,w:]=dst[:,w-1:w]
                    for name,top,height,pages in tiles:
                        dst[top:top+height,w:]=pages[page]
                imbuf.write(new,filepath=str(path))
                changes[view]=path.read_bytes()
            finally:
                old.free()
                new.free()
            if page=="base":
                uv[:,0]*=w/(w+WIDTH)
                for name,top,height,_ in tiles:
                    for ids,st in panels[name]:
                        uv[ids]=(np.clip(st,0.,1.)*[WIDTH-24,height-24]+[w+12,top+12])/[w+WIDTH,h]
    return changes
