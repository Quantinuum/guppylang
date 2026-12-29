import math

from guppylang.decorator import guppy


@guppy.comptime
def sqrt(n: int) -> float:
    return math.sqrt(n)


sqrt.compile()
