from guppylang.decorator import guppy


@guppy
def foo() -> None:
    pass


foo.compile()


@guppy.enum
class MyEnum:
    VariantA = {"x": int}  # noqa: RUF012


MyEnum.VariantA(1)
