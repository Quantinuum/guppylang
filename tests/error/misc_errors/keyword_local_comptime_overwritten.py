import math

from guppylang import guppy


@guppy
def test() -> float:
    comptime = 2
    return comptime(math.pi / 3)


test.compile()
