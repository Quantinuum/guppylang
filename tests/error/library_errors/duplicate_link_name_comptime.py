from guppylang import guppy
from guppylang.library import link_name


@guppy.comptime
@link_name("shared")
def first() -> int:
    return 1


@guppy.comptime
@link_name("shared")
def second() -> int:
    return 2


@guppy
def main() -> int:
    return first() + second()


main.compile()
