from guppylang import guppy
from guppylang.std.quantum import qubit

from tests.error.type_errors.modules import same_name_a, same_name_b


@guppy
def consume(value: tuple[qubit, same_name_a.MyType, int]) -> None:
    pass


@guppy
def main(value: tuple[qubit, same_name_b.MyType, bool]) -> None:
    consume(value)


main.compile()
