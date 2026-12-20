"""Six places of assembly for the steppe's age choices.

Keep the frontages low and turn them toward the map camera. An unbroken
plot surrounds each construction; the publisher supplies its worn earth.
"""
from math import cos, sin


def build(k, style, role):
    if style != 'steppe_nomad':
        raise ValueError(style)
    from nomad_seats_caravan import vault
    from nomad_seats_iron import forge
    from nomad_seats_scriptorium import sanctuary
    from nomad_seats_riders import academy
    from nomad_seats_fair import exchange
    from nomad_seats_command import ordnance

    craft, yaw = {
        'landmark_feudal_eco': (vault, .184),
        'landmark_feudal_mil': (forge, .159),
        'landmark_castle_eco': (sanctuary, .295),
        'landmark_castle_mil': (academy, .145),
        'landmark_imperial_eco': (exchange, .129),
        'landmark_imperial_mil': (ordnance, .148),
    }[role]
    first = len(k.verts)
    craft(k)
    k.verts[first:] = [(x*cos(yaw)-y*sin(yaw), y*cos(yaw)+x*sin(yaw), z)
                       for x, y, z in k.verts[first:]]
