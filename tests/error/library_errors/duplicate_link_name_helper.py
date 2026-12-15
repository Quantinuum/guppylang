from guppylang import guppy
from guppylang.library import link_name
from guppylang.std.builtins import Function
from guppylang.std.quantum import h, qubit


@guppy.declare
@link_name("h")
def external(q: qubit) -> None: ...


@guppy
def main(q: qubit) -> Function[[qubit], None]:
    external(q)
    return h


main.compile_function()
