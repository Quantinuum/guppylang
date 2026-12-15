from guppylang.decorator import guppy
from guppylang.std.builtins import nat


@guppy.struct(frozen=True)
class Foo:
    @guppy
    def __call__(self, x: nat) -> nat:
        return x


@guppy
def main() -> nat:
    x = Foo()
    return x()


main.compile()
