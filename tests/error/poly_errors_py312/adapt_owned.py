from guppylang.decorator import guppy
from guppylang.std.builtins import Function, array, owned


@guppy.declare
def foo(f: Function[[array[int, 2]], None]) -> None: ...


@guppy.declare
def bar(xs: array[int, 2] @ owned) -> None: ...


@guppy
def main() -> None:
    # `foo` expects a function that borrows the array, but `bar` takes ownership
    foo(bar)


main.compile()
