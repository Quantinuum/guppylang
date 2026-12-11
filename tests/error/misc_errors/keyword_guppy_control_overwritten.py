from guppylang import guppy
from guppylang.std.quantum import qubit


@guppy
def control() -> None:
    pass


@guppy
def test(q: qubit) -> None:
    with control(q):
        pass


test.compile_function()
