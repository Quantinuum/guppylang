from guppylang import guppy
from guppylang.std.builtins import nat
from guppylang.std.quantum import qubit


@guppy.unitary
class gate:
    @guppy
    def __call__(q: qubit) -> None:
        pass

    @guppy
    def power_daggered(q: qubit, exponent: nat) -> None:
        pass
