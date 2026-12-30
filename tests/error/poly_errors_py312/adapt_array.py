from guppylang.decorator import guppy
from guppylang.std.builtins import Function, array, owned


@guppy.declare
def foo[T](fs: array[Function[[T], int], 1] @ owned) -> None: ...


@guppy.declare
def bar(x: int) -> int: ...


@guppy
def main() -> None:
    # Functions inside arrays can't be adapted to borrow their argument
    fs: array[Function[[int], int], 1] = array(bar)
    foo(fs)


main.compile()
