from guppylang import guppy
from guppylang.std.builtins import nat, owned
from guppylang.std.quantum import qubit


@guppy.unitary
class gate:
    @guppy(daggerable=True)
    def __call__(q: qubit) -> None:
        pass

    @guppy
    def power_daggered(q: qubit @ owned, exponent: nat) -> None:
        pass


gate.check()
