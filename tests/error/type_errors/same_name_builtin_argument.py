from guppylang import guppy

from tests.error.type_errors.modules import same_name_builtin


@guppy
def consume(value: int) -> None:
    pass


@guppy
def main(value: same_name_builtin.int) -> None:
    consume(value)


main.compile()
