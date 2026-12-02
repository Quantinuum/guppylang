from guppylang import guppy


@guppy
def test(b: bool) -> None:
    if b:
        _value = control  # noqa: F821


test.compile()
