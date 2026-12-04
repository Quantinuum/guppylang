"""Tests error message when calling a function with an incorrect named argument."""

from guppylang import guppy


@guppy
def foo(x: int, z:int) -> int:
    return x


@guppy
def main() -> int:
    return foo(57, y=42)


main.compile()
