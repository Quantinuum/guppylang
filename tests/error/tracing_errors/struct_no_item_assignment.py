from guppylang import guppy


@guppy.struct
class S:
    x: int


@guppy.comptime
def foo() -> None:
    s = S(42)
    s[0] = 43


foo.compile_function()
