from guppylang import guppy, qubit
from guppylang.std.lang import Copy


@guppy.declare
def mk[V]() -> V: ...


@guppy.declare
def foo[V, T: Copy](x: V, y: T) -> V: ...


@guppy
def main(q: qubit) -> int:
    return foo(mk(), q)


main.compile_function()
