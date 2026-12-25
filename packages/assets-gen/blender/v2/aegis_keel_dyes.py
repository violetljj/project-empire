"""Bridgewrights: one shared 4x4 swatch book. Values below are dry sRGB;
sun and sky come from the engine. Each swatch has its own relief and roughness.
"""
import numpy as np
from aegis_arch_surfaces import noise, random_field, surface
from aegis_arch import encode

CELL = 288
PIGMENT = {
    'shade': (42, 33, 29), 'tar': (71, 50, 36), 'oak': (122, 81, 51), 'cut': (169, 122, 79),
    'gold': (207, 145, 69), 'stone': (160, 148, 132), 'chalk': (202, 186, 153), 'plaster': (221, 200, 166),
    'clay': (168, 87, 55), 'slate': (74, 95, 107), 'jade': (84, 131, 122), 'reed': (177, 143, 88),
    'linen': (222, 200, 161), 'madder': (169, 73, 46), 'indigo': (59, 78, 115), 'team': (212, 212, 212),
}
INDEX = {name:i for i,name in enumerate(PIGMENT)}
GARDEN = {
    'leaf': (78, 103, 46), 'sage': (143, 157, 102), 'blossom': (230, 218, 178),
    'herb': (141, 103, 157), 'copper': (117, 148, 127), 'turf': (143, 146, 68),
    'sand': (180, 140, 88), 'loam': (102, 74, 47), 'straw': (211, 164, 72),
}
GARDEN.update({
    'moss_tile': (86,99,100), 'umber_tile': (131,88,62),
    'lime': (192,167,131), 'oxblood': (110,52,36), 'bluecloth': (42,66,98),
    'honey': (218,169,100),
    # Individual dressed stones, not a second brick pattern stamped on
    # every voussoir. Use spare cells of the ward sheet, leaving all UVs.
    'quarry': (194,172,138), 'sill': (151,140,116), 'fossil': (208,190,157),
})
# First unused cell in the six-column ward only. Keep all existing indices.
GARDEN['heartwood'] = (165, 116, 74)
GARDEN['verge'] = (139, 110, 79)
INDEX.update({name:i+16 for i,name in enumerate(GARDEN)})


def swatch(name, size=CELL, weathered=False):
    y,x = np.mgrid[:size,:size].astype(float)
    grain = random_field(x,y)
    speck = noise(x*.44, y*.44)
    stain = noise(x*.035, y*.035)
    patina = noise(x*.011, y*.014)
    dust = .11*stain + .06*speck + .10*grain + .11*patina
    tint = np.array(GARDEN[name] if name in GARDEN else PIGMENT[name], dtype=float)
    metallic = 0.
    shade = 1+dust
    relief = .23*speck+.14*grain
    rough = 218
    ao = np.ones_like(x)
    if name in ('oak','cut','tar','shade','oxblood'):
        # Split, greyed and slowly twisting fibres. No painted planks across beams.
        ring = y + 7*noise(x*.026,y*.042) + 1.8*np.sin(.37*y+.033*x)
        long = noise(x/42, ring*.64)
        split = np.maximum(0, noise(x/29,ring/4)-.226)*3.8
        shade = shade + .24*long - split*.30 + .12*noise(x*.019,y*.1)
        relief += .48*long - .6*split
        rough = 198-23*long
    elif name in ('quarry','sill','fossil'):
        # Fossil inclusions, fractured bedding and the darker patches left
        # by capillary water. Keep the grain broad enough to survive mip 2.
        bed=y+4.7*stain+1.9*speck+7.6*patina+.13*x
        strata=noise(x/33,bed/4.6)
        shell=noise((x+6*patina)/6.8,bed/5.1)
        chip=np.clip((.76*shell+.48*speck+.43*grain-.276)*5,0,1)
        iron=np.clip((stain+.56*shell+.38*patina-.17)*2.9,0,1)
        pits=np.clip((-shell-.68*grain-.37)*3.7,0,1)
        flint=np.clip((abs(strata)-.302)*8,0,1)
        shade=1.02+.32*stain+.21*shell+.28*strata+.16*grain-.29*chip-.21*pits-.12*flint
        tint=tint+iron[:,:,None]*[12,-7,-23]+patina[:,:,None]*[22,9,-14]
        if name=='sill':
            wick=np.clip((.38+patina+.4*speck-.5*stain)*1.25,0,1)
            tint-=wick[:,:,None]*[32,19,30]
        relief=.41*shell+.37*strata-.47*chip-.36*pits-.16*flint+.14*speck
        ao=1.-.2*chip-.16*pits-.08*flint
        rough=238+13*stain+8*chip-9*iron
    elif name in ('stone','chalk','plaster','lime','honey'):
        kind = {'chalk':'white','stone':'ashlar','plaster':'plaster','lime':'plaster','honey':'plaster'}[name]
        _,tone,bump,rough = surface(kind,size,size,20 if name=='stone' else 32)
        shade = .26*shade + .74*tone
        relief += bump*.70
        if kind=='plaster':
            flakes = np.clip((stain+.38*speck+.48*patina-.32)*3.5,0,1)
            shade -= .29*flakes
            relief -= .48*flakes
        else:
            shade += .09*noise(x/6,y/5)
        tint = tint + (stain+patina)[:,:,None]*[11,4,-9]
    elif name in ('clay','slate','copper','moss_tile','umber_tile'):
        # Scalloped butt edges, staggered courses; lichen collects on the lowest lip.
        v = (y + .78*stain + .4*speck)/13.6
        r = np.floor(v)
        u = x/18 + .5*r + random_field(r,4)*.23 + .04*stain
        bow = np.sqrt(1-np.square((u%1-.5)*1.87))
        w = v%1 - (.53 if name!='clay' else .23)*(bow-.58)
        # At a change of course the overlap belongs to the previous row.
        alt = u + np.floor(w)*.5
        variation = random_field(np.floor(alt),r+np.floor(w))
        cut = np.minimum(w%1,(1-w)%1)
        lip = np.minimum(cut,np.minimum(alt%1,1-alt%1))
        crack = np.clip(1.-lip*10,0,1)
        moss = np.clip((stain+.44*speck+.35*patina-.22)*2.5,0,1)
        shade += .42*variation + .23*(w%1-.52) - .4*crack + .18*moss
        relief += .8*(w%1)-.70*crack
        tint = tint + moss[:,:,None]*[30,24,1]+variation[:,:,None]*[12,-1,-16]
        ao -= .24*crack
        rough = 191+27*moss
        if weathered:
            # Warm replacement tiles embedded in the blue-grey roof. Large
            # lichen specks at joints read even when the roof is 45 px wide.
            ochre=random_field(np.floor(alt)+71,r+np.floor(w))
            repairs=(ochre>.462) | ((ochre>.365)&(patina>.16))
            tone=[61,33,-13] if name in ('slate','moss_tile','copper') else [38,30,15]
            tint=tint+repairs[:,:,None]*tone*.88
            lich=np.clip((noise(x*.14,y*.16)+.64*speck+.83*stain+.8*patina-
                          (.395 if name=='moss_tile' else .59))*5.,0,1)
            if name in ('slate','copper','moss_tile'):
                tint=tint-moss[:,:,None]*[21,15,0]
                shade-=.14*moss
            if name=='umber_tile':
                tint=tint-[12,8,5]
            tint=tint*(1.-.65*lich[:,:,None])+np.array([152,140,72])*.65*lich[:,:,None]
            rim=np.clip(1.-abs(w%1-.869)*12,0,1)
            shade+=.225*variation+.17*rim-.15*crack
            relief+=.39*rim+.29*lich
            ao-=.18*crack
    elif name in ('gold','jade'):
        verdigris = np.clip((patina+stain+.5*speck-.25)*3.4,0,1)
        tint = tint+(np.array([88,126,111])-tint)*verdigris[:,:,None]
        metallic = (157 if name=='gold' else 86)*(1-verdigris*.81)
        rough = 116+88*verdigris+21*stain
        relief *= .43
        shade += .10*noise(x/19,y/2)
    elif name in ('leaf','sage','blossom','herb','turf','sand','loam','straw'):
        shade += .35*noise(x*.09,y*.10)+.28*speck+.28*grain
        tint = tint + (stain+patina)[:,:,None]*[22,10,-13]
        rough = 236
    elif name=='reed':
        _,shade,relief,rough = surface('reed',size,size,43)
    else:
        warp = noise(x/2,y/27)
        weft = noise(x/23,y/2)
        seam = abs(((x+1.4*stain)/74)%1-.5)
        worn = np.clip((.037-seam)*30,0,1)
        shade += .09*warp+.06*weft-.17*worn+.085*np.sin(x*.13+stain)
        relief += .24*warp+.23*weft+.48*worn
        rough = 232
    if weathered:
        if name in ('lime','plaster','honey','stone','chalk'):
            leak=noise((x+.8*speck)*.118,y*.014)
            runoff=np.clip((leak+stain+.43*patina-.276)*2.15,0,1)
            tint=tint-runoff[:,:,None]*[29,33,30]
            shade+=.12*speck+.19*patina+.11*stain
            relief*=1.29
        elif name in ('oak','cut','tar','oxblood'):
            shade+=.33*long+.24*noise(x*.009,y*.068)-.15*split
            tint=tint+stain[:,:,None]*[20,20,16]
        elif name=='reed':
            shade=shade*(.855+.31*patina+.19*stain)
        elif name in ('sand','turf'):
            shade+=.38*patina+.23*stain
    albedo = tint*shade[:,:,None]
    dy,dx = np.gradient(relief)
    n = np.stack((-dx,dy,np.ones_like(dx)),axis=-1)
    normal = n/np.linalg.norm(n,axis=2,keepdims=True)*127.5+127.5
    orm = np.stack([ao*255,rough+grain*11,metallic+0*x],axis=-1)
    return albedo,normal,orm


def atlas(scratch, columns=4):
    # Denser swatch packing rather than a larger allocation for the town.
    cell = 240 if columns==6 else CELL
    if columns == 6:
        from boroughs import guild_fabric
    maps = np.full((3,cell*columns,cell*columns,4),255,dtype=np.uint8)
    for name,index in list(INDEX.items())[:columns**2]:
        y,x = divmod(index,columns)
        if name == 'verge':
            from ford_verge import paving
            patch = paving(cell)
        elif columns == 6 and name in guild_fabric.FINISHES:
            pigment = np.array(GARDEN[name] if name in GARDEN else PIGMENT[name])
            patch = guild_fabric.finish(name, pigment, cell)
        else:
            patch = swatch(name,cell,columns==6)
        maps[:,y*cell:(y+1)*cell,x*cell:(x+1)*cell,:3] = np.clip(patch,0,255)
    # Blender's imbuf uses a lower-left origin; encode() accepts top-down rows.
    return [encode(m,scratch) for m in maps]
