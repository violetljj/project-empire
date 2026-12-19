"""A branch-tip atlas. Each spray starts at the centre of its lower edge.

The first three rows follow the flowering season (cream, blush, damson).
The fourth carries broken sprays with more of the coppery spring leaves.
"""
from math import cos, sin, tau
from random import Random

from PIL import Image, ImageDraw


# Each stroke starts at a crotch of the central shoot. Umbels sit at
# alternating nodes, not at a set of independent, floating points.
SHOOTS = (
    (((50, 97), (48, 72), (57, 51), (52, 30), (62, 13)),
     ((48, 72), (30, 66), (14, 50)),
     ((48, 72), (63, 63), (82, 60), (89, 46)),
     ((57, 51), (42, 42), (26, 24)),
     ((57, 51), (74, 38), (83, 24))),
    (((50, 97), (55, 80), (45, 48), (37, 30), (44, 14)),
     ((55, 80), (34, 73), (13, 68)),
     ((55, 80), (77, 66), (85, 47)),
     ((45, 48), (28, 47), (14, 33)),
     ((45, 48), (65, 41), (75, 21))),
    (((50, 97), (59, 68), (55, 49), (69, 27), (67, 12)),
     ((59, 68), (34, 63), (18, 46)),
     ((59, 68), (78, 59), (87, 39)),
     ((55, 49), (43, 33), (30, 24))),
    (((50, 97), (44, 66), (55, 40), (49, 14)),
     ((44, 66), (24, 57), (19, 43)),
     ((55, 40), (75, 31), (80, 20))),
)

# Recesses between rosettes retain a muted mauve even on ivory tips.
PETALS = (
    ((142, 110, 112), (192, 158, 150), (222, 200, 190), (248, 232, 217), (251, 243, 233)),
    ((135,  82,  99), (172, 112, 128), (216, 145, 155), (242, 180, 184), (251, 209, 205)),
    ((113,  65,  83), (155,  93, 111), (181, 111, 131), (209, 134, 152), (237, 173, 176)),
)
LEAVES = ((113, 99, 53), (141, 139, 65), (126, 75, 46), (181, 99, 51), (142, 67, 43))
PETAL = ((0, 0), (.46, -.36), (.81, -.41), (1., -.24), (.89, -.04),
         (1.03, .13), (.92, .34), (.74, .41), (.39, .30))


def tint(colour, light):
    return tuple(min(255, round(v*light)) for v in colour)


def offset(p, angle, length):
    return p[0] + cos(angle)*length, p[1] + sin(angle)*length


def safe(p, radius):
    margin = 3. + radius
    return tuple(min(100.-margin, max(margin, t)) for t in p)


class Spray:
    size = 512

    def __init__(self, row, column):
        self.art = Image.new("RGBA", (self.size, self.size))
        self.pen = ImageDraw.Draw(self.art)
        self.rng = Random(60817 + row*193 + column*2821)
        self.colours = PETALS[row if row < 3 else (1, 2, 0, 1)[column]]
        self.branch(column, row == 3)

    def pt(self, p):
        return round(p[0]*self.size/100), round(p[1]*self.size/100)

    def line(self, a, b, colour, width):
        self.pen.line((self.pt(a), self.pt(b)), colour, max(1, round(width*self.size/100)))

    def foliage_tip(self, p, angle, size):
        colour = self.rng.choice(LEAVES)
        tip = safe(offset(p, angle, size), 0.)
        midrib = (p, offset(p, angle, .47*size), tip)
        for sign in (-1, 1):
            contour = [safe(offset(p, angle + sign*a, size*r), 0.)
                       for a, r in ((.79, .33), (.49, .57), (.22, .79))]
            self.pen.polygon([self.pt(q) for q in (*midrib, *contour[::-1])],
                             tint(colour, .94 + sign*.16))
        self.line(p, tip, tint(colour, 1.28), .31)

    def floret(self, p, radius, grade):
        # An oblique view compresses just one axis of the flower, not each
        # petal separately. The little notch and forked edge survive on close-ups.
        rng = self.rng
        angle = rng.uniform(0, tau)
        skew = rng.uniform(.50, 1.)
        colour = self.colours[grade]
        c, s = radius*cos(angle), radius*sin(angle)

        def xy(x, y):
            return self.pt((p[0] + x*c - skew*y*s, p[1] + x*s + skew*y*c))

        for i in range(5):
            a = tau*i/5
            d, e = cos(a), sin(a)
            points = [xy(d*u-e*v, e*u+d*v) for u, v in PETAL]
            self.pen.polygon(points, tint(colour, rng.uniform(.95, 1.05)))
            self.pen.polygon([xy(0, 0), xy(.35*d-.2*e, .35*e+.2*d),
                              xy(.61*d, .61*e), xy(.44*d+.19*e, .44*e-.19*d)],
                             self.colours[max(grade-2, 0)])
        self.pen.regular_polygon((self.pt(p), radius*.76), n_sides=5, fill=(147, 79, 70))
        for sign in (-1, 1):
            self.pen.line([xy(-.04*sign, 0), xy(.14*sign, .19)],
                          fill=(246, 199, 97), width=2)

    def branch(self, column, late):
        rng = self.rng
        clusters = []
        for index, path in enumerate(SHOOTS[column]):
            # Only the lowest few millimetres of the woody spur stay bare.
            for j, (a, b) in enumerate(zip(path, path[1:])):
                width = (1.46 if index else 2.7) * (.84**j)
                self.line(a, b, (73, 47, 44), width)
                self.line(a, b, (118, 73, 49), width*.43)
                if not index and not j:
                    continue
                if late or rng.random() < .29:
                    for i in range(1 + int(late)):
                        self.foliage_tip(b, rng.uniform(-2.9, .27), rng.uniform(12, 23))
                light = rng.uniform(.1, .94) + (.22 if j == len(path)-2 else 0)
                clusters.append((light, b))

        for level, base in sorted(clusters):
            rosette = []
            spread = 5.6 if column < 3 else 7.3
            count = (8, 8, 7, 5)[column] - (3 if late else 0)
            start = rng.uniform(0, tau)
            for i in range(count):
                size = spread*rng.uniform(.74, 1.28)
                a = start + 2.4*i
                r = spread*(.18 + 1.52*(i/count)**.64)
                p = safe(offset(base, a, r), size*1.08)
                grade = round(1.8*level + rng.uniform(.1, 2.3))
                self.line(base, p, (145, 91, 72), .72)
                rosette.append((min(4, grade), p, size))
            # A handful of unopened buds reach past the halo of open flowers.
            if late or rng.random() < .5:
                a = start + 2.1
                bud = safe(offset(base, a, 2.45*spread), 3.)
                self.line(base, bud, (134, 73, 54), .84)
                for i, colour in enumerate(((168, 82, 89), (239, 152, 148))):
                    pos = offset(bud, a, 1.3*i)
                    x, y = self.pt(pos)
                    r = 9 - 3*i
                    self.pen.ellipse((x-r, y-r, x+r, y+r), colour)
            for grade, p, size in sorted(rosette):
                self.floret(p, size, grade)
            if rng.random() < (.81 if late else .22):
                self.foliage_tip(base, rng.uniform(-2.9, .27), rng.uniform(8, 17))


def foliage():
    sheet = Image.new("RGBA", (1024, 1024))
    for row in range(4):
        for col in range(4):
            card = Spray(row, col)
            sheet.paste(card.art.resize((256, 256), Image.Resampling.LANCZOS),
                        (256*col, 256*row))
    return sheet
