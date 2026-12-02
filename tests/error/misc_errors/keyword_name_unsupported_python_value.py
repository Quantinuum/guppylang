from guppylang import guppy

power = object()


@guppy
def test() -> None:
    _value = power


test.compile()
