from guppylang import guppy
from guppylang.std.builtins import array, nat
from guppylang.std.quantum import qubit


@guppy.unitary
class gate:
    @guppy(controllable=True)
    def __call__(q: qubit) -> None:
        pass

    @guppy
    def ctrl_powered(q: qubit, controls: array[qubit, 2], exponent: nat) -> None:
        pass


gate.check()

