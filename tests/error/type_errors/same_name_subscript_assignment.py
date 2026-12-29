from guppylang import guppy
from guppylang.std.builtins import array, owned

from tests.error.type_errors.modules import same_name_a, same_name_b


@guppy
def main(xs: array[same_name_a.MyType, 2] @ owned, value: same_name_b.MyType) -> None:
    xs[0] = value


main.compile()
