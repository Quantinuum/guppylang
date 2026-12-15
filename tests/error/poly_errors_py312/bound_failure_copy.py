from guppylang import guppy, qubit
from guppylang.std.lang import Copy


@guppy.declare
def foo[T: Copy](x: T) -> T: ...


@guppy
def main(q: qubit) -> qubit:
    return foo(q)


main.compile_function()
