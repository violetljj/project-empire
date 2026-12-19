"""Four brush groups for a stand of river bamboo.

Coordinates are on a 1000-unit square, inked from the attachment at the
bottom up towards the crown. The central vein is a curve, not an ellipse:
a folded sunward half tapers into the darker stroke at its point.
"""
from math import sin, pi

import numpy as np
from PIL import Image, ImageDraw


# Shaded jade through young willow in sRGB. Only the fourth spray carries
# an ochre blade. Keep gold out of the broad areas of the canopy.
PALETTE = ('315d46','417549','467d55','50864f','629956','7ca855','a2b961','ad944e')


class _Brush:
    def __init__(self):
        self.image = Image.new('RGBA', (1000, 1000))
        self.pen = ImageDraw.Draw(self.image)

    def branch(self, *knots, width=24):
        for i, (a, b) in enumerate(zip(knots, knots[1:])):
            self.pen.line((a, b), '#626f39', round(width*(1.-.62*i/len(knots))))
            self.pen.line((a, b), '#a3aa61', max(2, width//5))

    def blade(self, root, elbow, tip, width, dye):
        rgb = np.array(list(bytes.fromhex(PALETTE[dye])), dtype=float)
        def tint(light):
            return tuple(np.clip(np.rint(rgb*light), 0, 255).astype(int))

        p, q, r = map(np.asarray, (root, elbow, tip))
        old = None
        line = []
        for j in range(21):
            t = j / 20
            vein = (1.-t)**2*p + 2*t*(1.-t)*q + t*t*r
            x, y = (1.-t)*(q-p) + t*(r-q)
            normal = np.array([-y, x])/max(1., (x*x + y*y)**.5)
            # Broad shoulder and long drawn-out tip. A slight petiole keeps
            # the first few millimetres connected through the cutout.
            w = .5*width*(sin(pi*t)**.79*(1.35-.77*t) + .105*(1.-t)**4)
            def point(value):
                return tuple(int(i) for i in np.rint(vein + normal*(w*value)))
            row = [point(-1.), point(-.115+.214*t), point(1.)]
            line.append(row[1])
            if old is not None:
                for side, gain in enumerate((.871, 1.067)):
                    self.pen.polygon((old[side],old[side+1],row[side+1],row[side]),
                                     tint(gain*(.86+.31*t)))
            old = row
        self.pen.line(line[:17], tint(1.29), 5)
        self.pen.line(line[:10], tint(1.39), 3)


def _leader(p):
    # Three rising fingers. The apex draws an oblique line, never a star.
    p.branch((500,986),(479,721),(550,511),(531,317))
    p.branch((479,721),(305,600),(254,506),width=15)
    p.branch((550,511),(712,498),(801,416),width=15)
    p.blade((305,600),(113,579),(27,726),87,2)
    p.blade((254,506),(126,392),(97,196),82,3)
    p.blade((254,506),(255,306),(321,212),72,5)
    p.blade((479,721),(455,509),(301,398),96,3)
    p.blade((479,721),(772,616),(928,768),87,4)
    p.blade((712,498),(903,485),(973,616),70,2)
    p.blade((801,416),(902,302),(917,186),79,4)
    p.blade((550,511),(648,272),(790,217),85,5)
    p.blade((550,511),(482,321),(348,170),87,2)
    p.blade((531,317),(526,146),(665,24),83,6)
    p.blade((531,317),(481,189),(460,62),63,4)


def _rain(p):
    # Leaves fold back over one another at three different heights.
    p.branch((500,986),(508,798),(438,569),(521,332))
    p.branch((438,569),(255,492),(202,379),width=16)
    p.branch((521,332),(673,332),(812,380),width=17)
    p.blade((508,798),(257,697),(100,951),77,1)
    p.blade((508,798),(816,526),(975,734),85,3)
    p.blade((255,492),(67,567),(30,888),78,2)
    p.blade((255,492),(169,646),(264,937),73,0)
    p.blade((202,379),(69,288),(16,575),62,4)
    p.blade((202,379),(64,222),(103,69),72,3)
    p.blade((438,569),(355,301),(208,103),86,2)
    p.blade((521,332),(365,258),(323,30),82,4)
    p.blade((521,332),(683,75),(840,34),87,5)
    p.blade((673,332),(777,131),(958,127),76,3)
    p.blade((812,380),(981,433),(952,926),76,4)
    p.blade((673,332),(821,492),(769,796),89,2)
    p.blade((438,569),(537,401),(608,158),72,1)


def _shade(p):
    p.branch((500,986),(529,671),(494,446),(566,260))
    p.branch((529,671),(358,621),(245,504),width=17)
    p.branch((494,446),(675,391),(780,280),width=17)
    p.blade((358,621),(105,556),(55,912),93,0)
    p.blade((245,504),(86,362),(23,59),75,3)
    p.blade((245,504),(264,252),(193,102),92,2)
    p.blade((529,671),(427,421),(182,258),88,1)
    p.blade((529,671),(805,579),(962,918),88,3)
    p.blade((494,446),(850,425),(905,777),91,2)
    p.blade((675,391),(967,342),(972,671),69,3)
    p.blade((780,280),(824,117),(969,64),69,4)
    p.blade((494,446),(417,247),(312,55),79,1)
    p.blade((566,260),(683,204),(807,33),69,2)
    p.blade((566,260),(562,141),(462,21),69,4)


def _sun(p):
    p.branch((500,986),(591,689),(546,445),(437,291))
    p.branch((591,689),(717,587),(754,453),width=16)
    p.branch((546,445),(362,463),(238,355),width=17)
    p.blade((591,689),(455,831),(228,844),84,7)
    p.blade((717,587),(907,542),(963,809),78,4)
    p.blade((754,453),(867,427),(968,301),71,5)
    p.blade((754,453),(707,326),(792,165),77,6)
    p.blade((591,689),(587,412),(710,265),102,4)
    p.blade((546,445),(241,499),(93,732),101,3)
    p.blade((362,463),(194,273),(25,454),92,4)
    p.blade((238,355),(129,201),(66,162),66,5)
    p.blade((437,291),(275,208),(237,59),84,5)
    p.blade((437,291),(493,144),(576,25),102,6)
    p.blade((546,445),(634,208),(596,132),73,4)


def foliage():
    """One shared, straight-alpha atlas; edge dilation belongs to the packer."""
    atlas = Image.new('RGBA', (512, 512))
    for i, group in enumerate((_leader, _rain, _shade, _sun)):
        brush = _Brush()
        group(brush)
        tile = brush.image.resize((256,256), Image.Resampling.LANCZOS)
        atlas.paste(tile, ((i%2)*256, (i//2)*256))
    return atlas
