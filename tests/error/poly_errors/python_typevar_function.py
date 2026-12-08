from typing import TypeVar

from guppylang.decorator import guppy

T = TypeVar("T")


@guppy
def foo(x: T) -> T:
    return x


foo.compile_function()
