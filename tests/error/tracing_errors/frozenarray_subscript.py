from guppylang import guppy
from guppylang.std.builtins import frozenarray


@guppy.comptime
def foo(xs: frozenarray[int, 3]) -> int:
    return xs[0]


foo.compile_function()
