from guppylang.decorator import guppy
from guppylang.std.builtins import Function


@guppy.declare
def foo[T](x: T) -> Function[[T], int]: ...


@guppy
def main() -> Function[[int], int]:
    # The function returned by `foo` borrows its argument
    return foo(1)


main.compile()
