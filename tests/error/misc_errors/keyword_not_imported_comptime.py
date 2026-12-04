from guppylang import guppy


@guppy
def test() -> None:
    _value = comptime  # noqa: F821


test.compile()
