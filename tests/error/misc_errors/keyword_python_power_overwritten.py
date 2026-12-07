from guppylang import guppy

power = 3


@guppy
def test() -> None:
    with power(2):
        pass


test.compile()
