from guppylang.decorator import guppy
from guppylang.std.builtins import Function


@guppy.declare
def foo[T](x: T, f: Function[[T, Function[[T], int]], int]) -> int: ...


@guppy.declare
def bar(x: int, g: Function[[int], int]) -> int: ...


@guppy
def main() -> int:
    # The function `g` passed to `bar` would need to be adapted at runtime
    return foo(1, bar)


main.compile()
