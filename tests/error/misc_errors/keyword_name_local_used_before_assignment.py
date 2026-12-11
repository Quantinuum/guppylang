from guppylang import guppy


@guppy
def test() -> int:
    value = power
    power = 3
    return value


test.compile()
