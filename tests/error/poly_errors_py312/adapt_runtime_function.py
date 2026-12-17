from guppylang.decorator import guppy
from guppylang.std.builtins import Function


@guppy.declare
def foo[T](x: T, f: Function[[T], int]) -> int: ...


@guppy
def main(f: Function[[int], int]) -> int:
    # `foo` borrows the argument of `f`, but `f` is only known at runtime
    return foo(1, f)


main.compile()
