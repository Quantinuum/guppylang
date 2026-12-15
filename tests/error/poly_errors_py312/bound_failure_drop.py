from guppylang import guppy, qubit
from guppylang.std.lang import Drop


@guppy.declare
def foo[T: Drop](x: T) -> T: ...


@guppy
def main(q: qubit) -> qubit:
    return foo(q)


main.compile_function()
