from guppylang.decorator import guppy


@guppy.comptime
def format_decimal(n: int) -> str:
    return "%d" % n  # noqa: UP031


format_decimal.compile()
