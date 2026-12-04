"""Check valid custom power declarations and modifier capabilities."""

from guppylang import guppy
from guppylang.std.builtins import array, nat, power
from guppylang.std.quantum import qubit
from guppylang_internals.engine import ENGINE
from guppylang_internals.nodes import CheckedModifiedBlock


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


def test_power_requires_one_unconditional_body_call(validate):
    @guppy.unitary
    class gate:
        @guppy
        def __call__(q: qubit, x: int) -> None:
            pass

        @guppy
        def powered(q: qubit, x: int, exponent: nat) -> None:
            pass

    @guppy
    def identity(x: int) -> int:
        return x

    @guppy
    def main(q: qubit, x: int, exponent: nat) -> None:
        with power(exponent):
            pass
        with power(exponent):
            for _ in range(2):
                gate(q, x)
        with power(exponent):
            if x > 0:
                gate(q, x)
        with power(exponent):
            gate(q, identity(x))
        with power(exponent):
            y = x
            gate(q, y)
        with power(exponent):
            gate(q, x)
        with power(exponent):
            with power(exponent):
                gate(q, x)
                gate(q, x)

    main.check()
    assert ENGINE.analyzed_graph is not None
    assert not ENGINE.analyzed_graph.custom_uses_by_mono_def
    checked_main = ENGINE.checked[main.id, ()]
    blocks = [
        stmt
        for bb in checked_main.cfg.bbs
        for stmt in bb.statements
        if isinstance(stmt, CheckedModifiedBlock)
    ]
    assert [block.has_single_call for block in blocks] == [
        False,
        False,
        False,
        False,
        False,
        True,
        True,
    ]
    validate(main.with_minimal_opt().compile_function(), export=False)
