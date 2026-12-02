from typing import TypeVar

from guppylang.decorator import guppy
from guppylang.std.builtins import array

n = TypeVar("n")


@guppy
def foo(xs: array[int, n]) -> None:
    pass


foo.compile()
