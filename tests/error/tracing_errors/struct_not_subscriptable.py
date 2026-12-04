from guppylang import guppy


@guppy.struct
class S:
    x: int


@guppy.comptime
def foo() -> int:
    s = S(42)
    return s[0]


foo.compile_function()
