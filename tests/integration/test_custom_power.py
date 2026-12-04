"""Check valid custom power declarations and modifier capabilities."""

from guppylang import guppy
from guppylang.std.builtins import array, nat
from guppylang.std.quantum import qubit


# todo: move it in test_modifiers
def test_power_methods_can_coexist():
    @guppy.unitary
    class gate:
        @guppy(daggerable=True)
        def __call__(q: qubit) -> None:
            pass

        @guppy
        def controlled[n: nat](q: qubit, controls: array[qubit, n]) -> None:
            pass

        @guppy
        def ctrl_daggered[n: nat](q: qubit, controls: array[qubit, n]) -> None:
            pass

        @guppy
        def powered(q: qubit, exponent: nat) -> None:
            pass

        @guppy
        def power_daggered(q: qubit, exponent: nat) -> None:
            pass

        @guppy
        def ctrl_powered[n: nat](
            q: qubit, controls: array[qubit, n], exponent: nat
        ) -> None:
            pass

        @guppy
        def ctrl_power_daggered[n: nat](
            q: qubit, controls: array[qubit, n], exponent: nat
        ) -> None:
            pass

    gate.check()
