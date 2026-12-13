"""Taiwan coin holder: the Thailand holder's design (models/coin_holder) with the Taiwan coins and markings."""

import importlib.util
import pathlib
import sys

_BASE_DIR = pathlib.Path(__file__).resolve().parent.parent / "coin_holder"
sys.path.insert(0, str(_BASE_DIR))
_spec = importlib.util.spec_from_file_location("coin_holder_base", _BASE_DIR / "model.py")
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)

NAME = "Coin holder (Taiwan)"
PARAMS = []
# design choice: 臺灣 has too many strokes for the bed face, where the 0.2 mm widening merges them;
# the top face prints them clean, so the name goes on top and the bear underneath
DEFAULTS = dict(base.DEFAULTS, country=base.COUNTRY.index("Taiwan"), front=base.FRONT.index("Native name, large"),
                back=base.BACK.index("Animal"),
                labels=1)   # owner: the middle between facing cradles was too wide; labels moved out narrow it


def parts(p: dict):
    return base.parts({**DEFAULTS, **p})


def build(**p):
    return base.build(**{**DEFAULTS, **p})


def stats(p):
    return base.stats({**DEFAULTS, **p})


def test_pieces(p: dict):
    return base.test_pieces({**DEFAULTS, **p})
