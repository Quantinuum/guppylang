"""Error message for absent comptime dunder methods in Guppy objects"""

from guppylang.decorator import guppy
from guppylang.std.builtins import comptime, nat

@guppy.comptime
def foo(x: nat) -> nat:
    return x[0]

foo.compile_function()
