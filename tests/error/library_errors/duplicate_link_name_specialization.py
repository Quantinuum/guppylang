from guppylang import guppy
from guppylang.library import link_name

T = guppy.type_var("T")


@guppy
def identity(value: T) -> T:
    return value


# Predict link name the `int` variant of `identity` will have
@guppy
@link_name(f"{__name__}.identity$int")
def explicit() -> int:
    return 2


@guppy
def main() -> int:
    # Register the explicit name before emitting the specialization.
    return explicit() + identity(1)


main.compile()
