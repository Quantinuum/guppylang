from guppylang.decorator import guppy
from guppylang.std.builtins import nat


@guppy.struct(frozen=True)
class Foo:
    @guppy
    def __call__(self) -> nat:
        return 0


@guppy
def main() -> nat:
    x = Foo()
    return x(0)


main.compile()
