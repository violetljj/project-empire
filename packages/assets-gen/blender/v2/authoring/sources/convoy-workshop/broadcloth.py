"""Matched albedo, roughness, metal and tangent relief for caravan and ferry trim."""
from functools import lru_cache
from math import tau
import numpy as np
from PIL import Image

# Enamel, selvedge and additional dye for transport markers.
PALETTE = {
    "west_europe": ((132, 46, 35), (234, 180, 100), (53, 72, 93)),
    "byzantine_med": ((112, 39, 58), (255, 195, 109), (52, 91, 94)),
    "steppe_nomad": ((41, 102, 112), (223, 191, 130), (140, 58, 40)),
    "east_asia": ((140, 47, 32), (255, 196, 103), (42, 103, 96)),
    "desert_oasis": ((45, 125, 127), (235, 188, 102), (128, 58, 48)),
    "nordic_viking": ((44, 76, 91), (234, 171, 99), (149, 55, 26)),
    "meso_sun": ((34, 127, 109), (250, 183, 64), (165, 67, 32)),
    "ironforge_guild": ((64, 76, 81), (215, 132, 65), (130, 60, 36)),
}


def grain_map(index, culture):
    size = 1024 if index==0 else 512
    rng = np.random.default_rng(12379 + index)
    v,u = (np.indices((size,size),dtype=np.float32)+.5)/size

    def cloud(xn,yn):
        samples=rng.standard_normal((yn,xn)).astype('f')
        return np.array(Image.fromarray(samples).resize((size,size), Image.Resampling.BICUBIC))

    def blend(x, y, mask):
        return np.asarray(x) + (np.asarray(y)-x)*mask[...,None]

    def tone(x, scale):
        return x*scale[...,None]

    patina=cloud(8,8)
    medium=cloud(32,32)
    grain=cloud(160,160)
    dye, gold, lacquer = PALETTE[culture]
    metal = 0
    if index==0:
        # Curved, caulked planking long enough to read from a low harbour camera.
        heart=np.hypot((u-.41)*.66,v-.58)
        ring=v+.024*np.exp(-heart**2/.012)+.011*cloud(4,8)
        fibre=.5*cloud(7,360)+.29*cloud(11,540)
        growth=np.cos(tau*(ring*46+.14*cloud(5,32)))
        voids=(.5+.5*growth)**5
        scale=1.+.065*patina+.043*medium+.144*fibre-.19*voids
        rgb=tone((162,107,61),scale)
        rough=.64+.05*fibre+.04*medium
        height=.46*fibre-.49*voids+.1*grain
    elif index in (2,3,6):
        # A pair of knotholes draw growth bands in towards the pin.
        radial = np.hypot((u-.64)*.44, v-.39)
        knot = np.exp(-radial**2/.014)
        field = v+.06*knot+.021*cloud(4,5)+.007*cloud(9,12)
        rings = np.sin(tau*(field*28 + .084*cloud(3,49)))*.5+.5
        fibre = .65*cloud(4,210)+.23*cloud(13,384)+.25*cloud(3,69)
        cracks=(rings**6)*.67 + .2*np.maximum(0,-fibre)**2 + 1.15*np.exp(-radial**2/.00026)
        base={2:(154,100,58),3:(96,54,32),6:(191,141,85)}[index]
        rgb=tone(base,1.+.06*patina+.10*fibre-.29*cracks+.036*medium)
        rough=.72+.07*fibre+.04*patina-.11*cracks
        height=.26*fibre-.93*cracks+.11*patina
    elif index in (7,8):
        is_gilt = index==8
        tarnish=np.clip(-.68*patina-.36*medium-.21*grain-.48,0,1)
        strike=cloud(45,45)+.35*cloud(81,81)
        scratch=np.maximum(cloud(4,476)-1.5,0)
        pits=np.maximum(-grain-1.1,0)
        metal=(.87 if is_gilt else .76)-.48*tarnish
        base=(201,144,73) if is_gilt else (73,82,89)
        rust=(63,104,87) if is_gilt else (133,74,43)
        rgb=tone(blend(base,rust,tarnish),1.+.07*strike-.13*pits+.18*scratch)
        rough=.37+.29*tarnish-.13*scratch+.06*medium
        height=.24*strike-.25*pits-.13*scratch
    elif index==9:
        lines=np.abs(cloud(53,39)+.25*grain)
        pores=np.exp(-lines*5.)
        rgb=tone((100,55,34),1.+.08*patina+.04*medium+.06*grain-.2*pores)
        height=.08*grain+.11*patina-.34*pores
        rough=.60+.07*patina+.11*pores
    elif index==10:
        twist=np.sin(tau*(u*21+v*4+.032*medium))
        strands=np.sin(tau*(u*105+v*20+.044*grain))
        rgb=tone((186,150,98),.90+.14*twist+.072*strands+.05*medium)
        height=.77*twist+.22*strands+.04*grain
        rough=.8-.07*twist
    elif index in (11,12,13):
        warp=np.sin(tau*(v*118+.06*medium))
        weft=np.sin(tau*(u*118+.07*grain))
        folds=np.sin(tau*(v*6+.14*patina))
        thread=(warp+weft)*.5
        herring=np.abs(np.sin(tau*(v*6+np.abs((u*5)%1-.5))))
        selvedge=np.minimum(v,1-v)
        trim=(selvedge<.11)&(herring>.7) | (np.abs(selvedge-.135)<.009)
        if index==13:
            # Woven octagons, lozenges and step-frets, each with a constant-width border.
            a,b=np.abs((u*6)%1-.5),np.abs((v*4)%1-.5)
            figure=a+b
            if culture in ('east_asia','meso_sun'):
                figure=np.maximum(a,b)+np.floor(np.minimum(a,b)*4)*.09
            if culture in ('byzantine_med','west_europe'):
                figure=np.hypot(a,b)
            motif=(np.abs(figure-.34)<.027)|(figure<.087)
            base=blend(blend(dye,lacquer,figure<.30),gold,motif|trim)
            detail=.18*motif
        elif index==12:
            base=blend((237,226,203),(139,124,103),trim)
            detail=.09*trim
        else:
            base=blend((220,197,147),dye,trim)
            detail=.11*trim
        rgb=tone(base,.96+.055*patina+.07*thread+.06*folds)
        rough=.83-.11*thread-.09*detail
        height=.29*thread+.29*folds+.14*patina+detail
    elif index==14:
        cracks=np.maximum(cloud(11,197)-1.46,0)
        wear=np.clip((grain*.25+medium*.28+patina*.33-.61)*1.48,0,1)
        rgb=tone(blend(dye,(178,117,56),wear),1.+.052*medium+.058*patina-.18*cracks)
        height=.08*medium-.26*cracks-.29*wear
        rough=.43+.28*wear+.07*medium
    else:
        ore=np.clip(.43*patina+.33*medium+.15*grain,0,1)
        mineral=np.clip(2*(cloud(18,18)+.22*grain-1.47),0,1)
        rgb=tone(blend(blend((70,67,65),(132,74,40),ore),(199,139,76),mineral),
                 .97+.09*grain+.08*patina)
        rough=.77-.17*mineral+.05*grain
        metal=.33+.26*mineral
        height=.4*medium+.35*grain+.22*mineral
    y,x=np.gradient(height)
    norm=np.stack([-x,y,np.ones_like(x)],axis=2)
    norm/=np.linalg.norm(norm,axis=2,keepdims=True)
    orm=np.ones_like(norm)
    orm[:,:,1]=rough
    orm[:,:,2]=metal
    return tuple(np.uint8(np.clip(np.rint(k),0,255)) for k in (rgb,127.5*(norm+1),orm*255))


@lru_cache(None)
def sheet(index,culture):
    return grain_map(index,culture)


def atlas(culture, animal=None):
    maps = [Image.new("RGB",(2048,2048),color) for color in ((130,89,52),(128,128,255),(255,189,0))]
    for i in (2,3,*range(6,16)):
        tiles=sheet(i,culture if i in (11,13,14) else 'west_europe')
        for target,data in zip(maps,tiles):
            target.paste(Image.fromarray(data),((i%4)*512,(i//4)*512))
    if animal is not None:
        for target, skin in zip(maps,animal):
            target.paste(skin,(0,0))
    else:
        for target,data in zip(maps,sheet(0,'west_europe')):
            target.paste(Image.fromarray(data),(0,0))
    return maps
