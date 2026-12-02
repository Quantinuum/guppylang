from guppylang import guppy
from guppylang.std.builtins import array

from tests.error.type_errors.modules import same_name_a, same_name_b


@guppy
def consume(values: array[same_name_a.MyType, 2]) -> None:
    pass


@guppy
def main(values: array[same_name_b.MyType, 2]) -> None:
    consume(values)


main.compile()
