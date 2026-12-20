"""Bosphorus commissions, in ascending age. All six plots face the street."""
from porphyry_customs import customhouse, muster
from porphyry_schools import cloister, school
from porphyry_exchange import exchange
from porphyry_guns import command


def build(k, style, role):
    assert style == 'byzantine_med'
    {
        'landmark_feudal_eco': customhouse,
        'landmark_feudal_mil': muster,
        'landmark_castle_eco': cloister,
        'landmark_castle_mil': school,
        'landmark_imperial_eco': exchange,
        'landmark_imperial_mil': command,
    }[role](k)
