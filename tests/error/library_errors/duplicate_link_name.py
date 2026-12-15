from guppylang import guppy
from guppylang.library import link_name


@guppy
@link_name("shared")
def first() -> int:
    return 1


@guppy
@link_name("shared")
def second() -> int:
    return 2


@guppy
def main() -> int:
    return first() + second()


main.compile()
