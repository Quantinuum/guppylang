from guppylang import guppy

from tests.error.type_errors.modules import same_name_a, same_name_b


@guppy
def consume(value: same_name_a.MyType) -> None:
    pass


@guppy
def main(value: same_name_b.MyType) -> None:
    consume(value)


main.compile()
