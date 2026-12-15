from guppylang import guppy
from guppylang.std.builtins import array, nat
from guppylang.std.quantum import qubit


@guppy.unitary
class gate:
    @guppy(daggerable=True)
    def __call__(q: qubit) -> None:
        pass

    @guppy
    def ctrl_power_daggered[n: nat](
        q: qubit, controls: array[qubit, n], exponent: nat
    ) -> None:
        pass
