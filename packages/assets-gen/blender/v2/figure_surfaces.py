"""Local cloth, steel and vegetable-tanned leather panels for figure_fit.

Keep the original UV islands at native texel density. Add a narrow rail to
the three coupled material pages. AO, heraldry and the team mask stay intact.
"""
from tempfile import TemporaryDirectory
from pathlib import Path
import imbuf
import numpy as np


# Dimensions include 12 pixels of padding on every side. Keys sharing a
# fabric still get separate colour, normal and roughness detail.
WIDTH = 192
PALETTE = {
    "jerkin": ((118,114,105), 218, 0),
    "kirtle": ((55,47,40), 215, 0),
    "mantle": ((67,38,23), 165, 0),
    "girdle": ((58,30,17), 156, 0),
    "belt": ((48,26,15), 167, 0),
    "trousers": ((60,49,39), 223, 0),
    "boots": ((45,25,15), 163, 0),
    "riding_boot": ((45,25,15), 163, 0),
    "cap": ((66,76,80), 121, 203),
    "rim": ((95,87,66), 132, 183),
    "visor": ((85,94,99), 113, 209),
    "gorget": ((67,72,76), 143, 186),
    "vambrace": ((54,34,21), 164, 0),
}


def tile(name, height, north):
    color, rough, metal = PALETTE[name]
    yy, xx = np.indices((height, WIDTH),dtype=float)
    u = np.clip((xx-12.)/(WIDTH-24.),0.,1.)
    v = np.clip((yy-12.)/(height-24.),0.,1.)
    rng = np.random.default_rng(1222+list(PALETTE).index(name))
    grain = rng.normal(size=u.shape)
    grain = np.clip(grain,-2.,2.)
    nap = np.sin(2.1*xx+.4*np.sin(yy*.15))*np.cos(2.26*yy)
    cloud = np.sin(13*u+2.*np.sin(6*v))*np.cos(16*v-3*u)
    # Keep a matte field around every highlight. Only rim wear is broad
    # enough to survive the step from a portrait to the battle camera.
    pigment = np.full((*u.shape,3),color,float)
    r = rough+grain*5.+cloud*9.
    m = np.full_like(r,metal)
    value = 1.+grain*.035+cloud*.048
    bump = grain*.045
    def line(at, radius):
        return np.exp(-((v-at)/radius)**2)
    def edging(weight, rgb, gloss, metallic):
        pigment[:] += weight[:,:,None]*(np.array(rgb)-pigment)
        r[:] += weight*(gloss-r)
        m[:] += weight*(metallic-m)
    if name in ("jerkin","kirtle","trousers"):
        cord = np.sin(39*u+1.2*np.sin(7*v)+.3*np.sin(61*u))
        folds = (.69*cord+.31*np.sin(82*u-3*v))*(.31+.69*v)
        value += .19*folds+.055*nap
        bump += .14*folds+.038*nap
        if name=="trousers":
            if north:
                pigment[:]=(60,55,49)
            # Hose gathered below the knee, separate from the leather boot.
            edge = .56 if north else .46
            tie = np.mod((v-edge)*16.+.74*np.abs(2*u-1.),1.)
            wrap = np.clip((v-edge)*45.,0.,1.)
            edging(wrap,(43,36,32) if north else (56,43,33),202,0)
            value += wrap*(.093*np.sin(6.283*tie)-.08)
            bump += wrap*.084*np.sin(6.283*tie)
            edging(line(edge,.008),(77,54,32),178,0)
        else:
            # Bound hem. Team pigment is applied by the shader after this
            # weave: the tabard never changes side when the camera moves.
            edging(line(.948,.028),(53,47,40),201,0)
            edging(line(.916,.008),(167,135,86),197,0)
            edging(line(.978,.006),(144,118,80),194,0)
            value -= .26*line(.56 if not north else .67,.045)
    elif metal:
        value += .05*np.sin(yy*2.6+np.sin(xx*.13))+.11*cloud
        r += 9.*nap
        if name=="visor":
            # Recessed eye slit, a central rib and two groups of breathing
            # holes in the face plate, all away from the upper helmet.
            x = np.abs(u-.5)
            slit = (x>.036)*(x<.398)
            edging(line(.44,.058)*slit,(16,15,14),205,0)
            edging(line(.385,.011)*slit,(165,153,123),95,182)
            edging(np.exp(-(x/.023)**2),(134,126,107),103,190)
            for y in (.63,.73,.83):
                vents = np.maximum(0.,np.cos((x-.11)*73.))**3
                edging(vents*line(y,.023)*(x<.345)*(x>.065),(19,17,16),204,0)
        if name=="rim":
            studs = np.maximum(0.,np.cos(57.*u))**4
            edging(studs*line(.5,.11),(181,139,77),109,184)
        if name=="gorget":
            value += .14*np.sin(51*v+np.cos(55*u))
        edging(line(.92,.028),(144,106,55),114,196)
        edging(line(.96,.013),(42,34,26),162,144)
    else:
        value += .085*np.sin(21*u+np.sin(v*6))+.025*nap
        r += 6.*nap
        if name in ("boots","riding_boot","vambrace"):
            edging(line(.13,.079),(78,46,26),167,0)
            edging(line(.22,.022),(26,19,15),182,0)
            edging(line(.09,.012),(127,90,48),151,0)
            value -= .26*line(.94,.06)
        else:
            for y in (.125,.858):
                seam = line(y,.034)
                edging(seam,(36,18,11),181,0)
                edging(line(y+.037,.018),(133,77,37),157,0)
                stitch = np.clip(np.cos(153*u)*2.+.2,0.,1.)
                edging(line(y,.012)*stitch,(187,139,83),176,0)
                bump -= .32*seam
            if name=="mantle":
                value += .085*np.cos(32*u-2*v)-.24*line(.1,.17)
            else:
                edging(line(.5,.126)*np.maximum(0.,np.cos(65*u))**3,(153,106,55),144,160)
    rgba = np.full((*u.shape,4),255,np.uint8)
    rgba[:,:,:3] = np.clip(pigment*value[:,:,None],0,255)
    orm = np.full_like(rgba,255)
    orm[:,:,1] = np.clip(r,65.,248.)
    orm[:,:,2] = m
    normal = np.full_like(rgba,255)
    dy,dx = np.gradient(bump)
    vec = np.stack((-dx,dy,np.ones_like(dx)),axis=2)
    normal[:,:,:3] = 127.5*(1.+vec/np.linalg.norm(vec,axis=2,keepdims=True))
    return {"base":rgba,"normal":normal,"orm":orm}


def tailor(glb, regions, rest, uv, north, work):
    changes = {}
    tiles = []
    y0 = 0
    for name, ids in regions.items():
        if name not in PALETTE:
            continue
        v = rest[ids]
        x,y,z = v.T
        height = int(np.clip(1.65*np.ptp(y),128,380))
        cross = x+.29*z
        if name in ("visor","cap","rim"):
            cross = x
        if name=="mantle":
            y = y + 30.*np.cos(np.arctan2(x,z+7.))**2
        coords = np.column_stack((12.+(WIDTH-24.)*(cross-cross.min())/np.ptp(cross),
                                  y0+12.+(height-24.)*(y.max()-y)/np.ptp(y)))
        tiles.append((ids,coords,y0,tile(name,height,north)))
        y0 += height
    with TemporaryDirectory(dir=work) as tmp:
        path = Path(tmp)/"panel.png"
        for im in glb.document["images"]:
            page = im["name"].removeprefix("VAT atlas ")
            if page=="ao":
                continue
            idx = im["bufferView"]
            path.write_bytes(glb.view(idx))
            old = imbuf.load(str(path))
            w,h = old.size
            if y0>h or w+WIDTH>2048:
                raise ValueError("panel rail exceeds texture budget")
            new = imbuf.new((w+WIDTH,h),planes=32)
            try:
                with old.with_buffer() as src,new.with_buffer(write=True) as dst:
                    pixels = np.asarray(dst)[::-1]
                    original = np.asarray(src)[::-1]
                    pixels[:,:w] = original
                    pixels[:,w:] = original[:,-1:]
                    for ids,coords,top,pages in tiles:
                        patch = pages[page]
                        pixels[top:top+len(patch),w:] = patch
                imbuf.write(new,filepath=str(path))
                changes[idx]=path.read_bytes()
            finally:
                old.free()
                new.free()
            if page=="base":
                uv[:,0] *= w/(w+WIDTH)
                for ids,coords,_,_ in tiles:
                    uv[ids]=(coords+[w,0])/[w+WIDTH,h]
    return changes
