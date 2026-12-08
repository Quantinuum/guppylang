from typing import TypeVar

from guppylang.decorator import guppy

S = TypeVar("S")


@guppy.struct
class Struct:
    x: S


Struct.compile()
