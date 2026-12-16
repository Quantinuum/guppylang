"""Tests error message when calling an anonymous-argument function with a named argument."""

from guppylang import guppy
from collections.abc import Callable


@guppy
def foo(f:Callable[[int], int], x: int) -> int:
    return f(foo=x)

@guppy
def bar(x:int) -> int:
  return x

@guppy
def main() -> int:
    return foo(bar,57)


main.compile()
