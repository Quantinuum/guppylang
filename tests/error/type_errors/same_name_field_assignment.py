from guppylang import guppy

from tests.error.type_errors.modules import same_name_a, same_name_b


@guppy.struct
class Holder:
    value: same_name_a.MyType


@guppy
def main(holder: Holder, value: same_name_b.MyType) -> None:
    holder.value = value


main.compile()
