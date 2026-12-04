from guppylang import guppy
from guppylang.std.quantum import discard, qubit

@guppy.protocol
class HasUnit:
    @guppy.require(unitary=True)
    def func(self, q: qubit) -> None: ...

@guppy.struct
class MyStruct:
    @guppy
    def func(self, q: qubit) -> None:
        pass

@guppy
def unity[T: HasUnit](t: T) -> None:
    q = qubit()
    t.func(q)
    discard(q)

@guppy
def main() -> None:
    unity(MyStruct())

main.compile()
