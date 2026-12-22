from guppylang.decorator import guppy
from guppylang.std.builtins import Function


@guppy.struct
class MyStruct[T]:
    f: Function[[T], int]


@guppy
def main(s: MyStruct[int], f: Function[[int], int]) -> None:
    # The field borrows the argument of `f`, but `f` is only known at runtime
    s.f = f


main.compile()
