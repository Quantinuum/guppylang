import math

from guppylang.decorator import guppy
from guppylang.std.quantum import qubit


@guppy.comptime
def test(q: qubit) -> float:
    return math.sqrt(q)


test.compile()
