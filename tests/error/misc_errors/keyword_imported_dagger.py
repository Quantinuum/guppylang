from guppylang import guppy
from guppylang.std.builtins import dagger


@guppy
def test() -> None:
    _value = dagger


test.compile()
