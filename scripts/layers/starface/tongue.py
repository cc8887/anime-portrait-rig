"""椭球舌体，以口腔内部作为定位参考。后续跟随下颌并允许独立滑动。"""

from .core import oval
from .paint import blush


def tongue_body():
    a = [(oval("舌  |  tongue", 0, -96, 260, 14.8, 12.6, 4.2, "tongue", 24, 14), blush)]
    return a
