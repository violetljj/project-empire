"""Leaf sprays for staggered olive crowns. Not billboarded by the camera."""
from math import cos, sin, pi
from random import Random

import numpy as np


OLIVES = ('olive_silver', 'olive_green')


def paint(brush, name):
    rng = Random(627+OLIVES.index(name))
    cool = name == 'olive_silver'
    stem = (111, 91, 50)
    colours = [(86, 111, 68), (121, 143, 91), (149, 169, 109), (166, 175, 120),
               (143, 163, 113), (189, 195, 152)] if cool else [
               (91, 105, 48), (98, 123, 67), (137, 152, 72), (149, 161, 77),
               (150, 163, 101), (176, 176, 92)]
    for i in range(9):
        root = np.array([49.+rng.uniform(-10., 10.), rng.uniform(66., 87.)])
        # The root is deliberately airy. A spray is not an opaque oval.
        a = (i/8-.5)*2.77+rng.uniform(-.15, .15)
        reach = (31.+33.*cos(a)**2)*rng.uniform(.73, 1.09)
        tip = root+np.array([sin(a), -cos(a)])*reach
        bow = np.array([cos(a), sin(a)])*rng.uniform(-9., 9.)
        last = root
        for j in range(9):
            t = (j+1)/9
            p = root+(tip-root)*t+bow*sin(t*pi)
            brush.mark(last, p, .84-.44*t, stem, .08)
            d = (p-last)/np.linalg.norm(p-last)
            for side in (-1, 1):
                q = p+d*rng.uniform(-.83, .76)
                phi = side*rng.uniform(.51, 1.31)
                leaf = d*cos(phi)+np.array([-d[1], d[0]])*sin(phi)
                length = rng.uniform(7.4, 16.)
                end = q+leaf*length
                ridge = np.array([-leaf[1], leaf[0]])*.45*side
                lit = np.array(rng.choice(colours))*(.84+.21*t)
                brush.mark(q, end, length*.183, lit, .98)
                brush.mark(q+ridge, q+.84*(end-q)+ridge, .374, lit*1.21, .83)
                if j < 6 and rng.random() < .145:
                    fruit = q+.33*length*leaf
                    ink = rng.choice([(52, 42, 53), (83, 89, 34), (88, 67, 67)])
                    brush.mark(q, fruit, .42, stem)
                    brush.mark(fruit, fruit+[.7, 2.51], 1.54, ink, .52)
                    brush.mark(fruit-[.21, 0.], fruit+[.12, .76], .54, (159, 165, 118))
            last = p
    return brush.output()
