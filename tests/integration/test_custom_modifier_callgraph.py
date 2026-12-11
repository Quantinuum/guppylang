"""Integration tests for modifier-labelled call-graph analysis."""

import pytest
from hugr import ops
from guppylang import guppy
from guppylang.library import GuppyLibrary
from guppylang.std.array import array
from guppylang.std.builtins import (
    Controllable,
    Function,
    Unitary,
    control,
    dagger,
    nat,
    panic,
    power,
)
from guppylang.std.quantum import discard, measure, qubit, s, x
from guppylang_internals.analysis.callgraph import CallGraph
from guppylang_internals.analysis.effects import compute_effects
from guppylang_internals.checker.modifier import (
    NO_CALL_MODIFIERS,
    CustomModifierKind,
    ModifierContext,
    PowerContext,
)
from guppylang_internals.engine import ENGINE
from guppylang_internals.metadata.common import NumControlQubits
from guppylang_internals.nodes import CheckedModifiedBlock
from guppylang_internals.tys import Effect
from guppylang_internals.tys.arg import ConstArg
from guppylang_internals.tys.builtin import nat_type
from guppylang_internals.tys.const import ConstValue


def test_custom_power_compilation_metadata(validate):
    @guppy.unitary
    class gate:
        @guppy(unitary=True)
        def __call__[m: nat](qs: array[qubit, m], x: int) -> None:
            pass

        @guppy
        def powered[m: nat](qs: array[qubit, m], x: int, exponent: nat) -> None:
            pass

        @guppy
        def power_daggered[m: nat](qs: array[qubit, m], x: int, exponent: nat) -> None:
            pass

        @guppy
        def ctrl_powered[n: nat, m: nat](
            qs: array[qubit, m], x: int, controls: array[qubit, n], exponent: nat
        ) -> None:
            pass

        @guppy
        def ctrl_power_daggered[n: nat, m: nat](
            qs: array[qubit, m], x: int, controls: array[qubit, n], exponent: nat
        ) -> None:
            pass

    @guppy(unitary=True)
    def plain(qs: array[qubit, 3], x: int) -> None:
        pass

    @guppy
    def main(
        qs: array[qubit, 3], x: int, controls: array[qubit, 2], exponent: nat
    ) -> None:
        with power(exponent):
            gate(qs, x)
        with power(exponent), dagger:
            gate(qs, x)
        with power(exponent), control(controls):
            gate(qs, x)
        with power(exponent), control(controls), dagger:
            gate(qs, x)
        with power(exponent):
            plain(qs, x)

    package = main.with_minimal_opt().compile_function()
    validate(package, export=False)
    definitions = {
        data.op.f_name: data
        for _, data in package.modules[0].nodes()
        if isinstance(data.op, ops.FuncDefn)
    }
    for method in ("powered", "power_daggered", "ctrl_powered", "ctrl_power_daggered"):
        key = "tket." + method
        [metadata] = [
            data.metadata for data in definitions.values() if key in data.metadata
        ]
        links = metadata[key]
        if method.startswith("ctrl_"):
            assert isinstance(links, list)
            assert len(links) == 1
            assert definitions[links[0]].metadata[NumControlQubits.KEY] == 2
        else:
            assert isinstance(links, str)
            assert links in definitions


def test_modifier_contexts_recorded_for_each_call_site():
    @guppy(unitary=True)
    def leaf(q: qubit) -> None:
        pass

    @guppy
    def main(q: qubit, cs: array[qubit, 2], ctrl: qubit, exponent: nat) -> None:
        leaf(q)
        with control(cs):
            leaf(q)
        with dagger:
            with control(cs):
                with control(ctrl), dagger:
                    leaf(q)
        with power(exponent):
            leaf(q)
        with power(exponent):
            leaf(q)
            leaf(q)
        with control(cs), dagger:
            with power(exponent):
                leaf(q)
            leaf(q)

    main.check()

    size = ConstValue(nat_type(), 2)
    contexts = ENGINE.call_info.local_modifiers_by_edge[(main.id, ()), (leaf.id, ())]
    assert set(contexts) == {
        NO_CALL_MODIFIERS,
        ModifierContext(control_sizes=(size,), power_ctx=PowerContext.NotPowered),
        ModifierContext(control_sizes=(size, 1), power_ctx=PowerContext.NotPowered),
        ModifierContext(power_ctx=PowerContext.PoweredSingleCall),
        ModifierContext(power_ctx=PowerContext.PoweredMultipleCalls),
        ModifierContext(
            daggered=True,
            control_sizes=(size,),
            power_ctx=PowerContext.PoweredSingleCall,
        ),
        ModifierContext(
            daggered=True, control_sizes=(size,), power_ctx=PowerContext.NotPowered
        ),
    }


def test_nested_modifier_contexts_preserve_multicall_power():
    @guppy(unitary=True)
    def leaf(q: qubit) -> None:
        pass

    @guppy
    def main(q: qubit, cs: array[qubit, 2], ctrl: qubit, exponent: nat) -> None:
        with power(exponent):
            with control(cs):
                leaf(q)
        with power(exponent):
            with control(cs):
                leaf(q)
                leaf(q)
        with power(exponent):
            leaf(q)
            with control(ctrl):
                with power(exponent):
                    leaf(q)

    main.check()

    size = ConstValue(nat_type(), 2)
    contexts = ENGINE.call_info.local_modifiers_by_edge[(main.id, ()), (leaf.id, ())]
    assert set(contexts) == {
        ModifierContext(
            control_sizes=(size,), power_ctx=PowerContext.PoweredSingleCall
        ),
        ModifierContext(
            control_sizes=(size,), power_ctx=PowerContext.PoweredMultipleCalls
        ),
        ModifierContext(power_ctx=PowerContext.PoweredMultipleCalls),
        ModifierContext(
            control_sizes=(1,), power_ctx=PowerContext.PoweredMultipleCalls
        ),
    }


def test_single_call_under_power(validate):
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
    assert {
        use.kind for use in ENGINE.analyzed_graph.custom_uses_by_mono_def.values()
    } == {CustomModifierKind.POWERED}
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


@guppy.unitary
class _same_count_recursive_gate:
    @guppy
    def __call__(q: qubit) -> None:
        pass

    @guppy
    def controlled[n: nat](q: qubit, controls: array[qubit, n]) -> None:
        _same_count_helper(q, controls)


@guppy
def _same_count_helper[n: nat](q: qubit, controls: array[qubit, n]) -> None:
    with control(controls):
        _same_count_recursive_gate(q)


def test_custom_modifier_removes_effects():
    """
    Effects are propagated through custom modifier calls:

    We check that after updating the call graph with custom modifier resolution,
    the effects in `__call__` is not included in the effects of `custom_main`.
    """

    @guppy.unitary
    class custom_gate:
        @guppy
        def __call__(q: qubit) -> None:
            panic("parent effect")

        @guppy
        def daggered(q: qubit) -> None:
            pass

    @guppy
    def custom_main(q: qubit) -> None:
        with dagger:
            custom_gate(q)

    custom_main.check()
    assert ENGINE.analyzed_graph is not None
    effects = compute_effects(
        CallGraph(ENGINE.analyzed_graph.call_graph), ENGINE.call_info.func_effects
    )
    [custom_use] = ENGINE.analyzed_graph.custom_uses_by_mono_def.values()
    assert effects[custom_use.unmodified_callee] == frozenset({Effect.PANIC})
    assert effects[custom_use.custom_def] == frozenset()
    assert effects[custom_main.id, ()] == frozenset()


def test_custom_modifier_adds_effects():
    """
    Effects are propagated through custom modifier calls:

    We check that after updating the call graph with custom modifier resolution,
    `main` includes the effects of the daggered version of `custom_gate`.
    """

    @guppy.unitary
    class custom_gate:
        @guppy
        def __call__(q: qubit) -> None:
            pass

        @guppy
        def daggered(q: qubit) -> None:
            panic("custom effect")

    @guppy
    def main(q: qubit, c: qubit) -> None:
        with dagger:
            custom_gate(q)

    main.check()
    assert ENGINE.analyzed_graph is not None
    [custom_use] = ENGINE.analyzed_graph.custom_uses_by_mono_def.values()
    effects = compute_effects(
        CallGraph(ENGINE.analyzed_graph.call_graph), ENGINE.call_info.func_effects
    )
    assert effects[custom_use.custom_def] == frozenset({Effect.PANIC})
    assert effects[main.id, ()] == frozenset({Effect.PANIC})


def test_recursive_custom_modifier_same_control_count():
    """Indirect recursion at the same control count reaches a fixed point."""

    @guppy
    def main(q: qubit, c: qubit) -> None:
        with control(c):
            _same_count_recursive_gate(q)

    main.check()

    analyzed_graph = ENGINE.analyzed_graph
    assert analyzed_graph is not None
    [custom_use] = analyzed_graph.custom_uses_by_mono_def.values()
    custom_def = custom_use.custom_def
    helper_instantiation = (
        _same_count_helper.id,
        (ConstArg(ConstValue(nat_type(), 1)),),
    )

    assert custom_use.control_count == 1
    assert helper_instantiation in analyzed_graph.call_graph[custom_def]
    assert custom_def in analyzed_graph.call_graph[helper_instantiation]


def test_non_recursive_control_count_increase_is_allowed():
    """Different non-recursive paths may use increasing control counts."""

    @guppy.unitary
    class custom_gate:
        @guppy
        def __call__(q: qubit) -> None:
            pass

        @guppy
        def controlled[n: nat](q: qubit, _controls: array[qubit, n]) -> None:
            pass

    @guppy
    def call_with_one_control(q: qubit, c: qubit) -> None:
        with control(c):
            custom_gate(q)

    @guppy
    def call_with_two_controls(q: qubit, controls: array[qubit, 2]) -> None:
        with control(controls):
            custom_gate(q)

    @guppy
    def main(q: qubit, c: qubit, controls: array[qubit, 2]) -> None:
        call_with_one_control(q, c)
        call_with_two_controls(q, controls)

    main.check()

    assert ENGINE.analyzed_graph is not None
    assert {
        use.control_count
        for use in ENGINE.analyzed_graph.custom_uses_by_mono_def.values()
    } == {1, 2}


def test_modifier_context_propagates_through_higher_order_and_helper_calls():
    """Control and dagger propagate through higher-order and ordinary helpers."""

    @guppy.unitary
    class custom_gate:
        @guppy
        def __call__(q: qubit) -> None:
            pass

        @guppy
        def controlled[n: nat](q: qubit, _controls: array[qubit, n]) -> None:
            pass

        @guppy
        def daggered(q: qubit) -> None:
            pass

        @guppy
        def ctrl_daggered[n: nat](q: qubit, _controls: array[qubit, n]) -> None:
            pass

    @guppy(unitary=True)
    def apply(f: Unitary[[qubit], None], q: qubit) -> None:
        f(q)

    @guppy(unitary=True)
    def helper(q: qubit) -> None:
        custom_gate(q)

    @guppy
    def main(
        apply_controlled_q: qubit,
        apply_daggered_q: qubit,
        helper_controlled_q: qubit,
        helper_daggered_q: qubit,
        control_qubit: qubit,
    ) -> None:
        # Exercise context propagation through a monomorphized higher-order call.
        with control(control_qubit):
            apply(custom_gate, apply_controlled_q)
        with dagger:
            apply(custom_gate, apply_daggered_q)

        # Exercise the same contexts through a regular, non-higher-order helper.
        with control(control_qubit):
            helper(helper_controlled_q)
        with dagger:
            helper(helper_daggered_q)

    main.check()

    analyzed_graph = ENGINE.analyzed_graph
    assert analyzed_graph is not None
    # The higher-order argument identifies one concrete apply monomorphization.
    apply_mono = next(
        callee
        for callee in analyzed_graph.call_graph[main.id, ()]
        if callee[0] == apply.id
    )
    helper_mono = (helper.id, ())
    gate_mono = (custom_gate.id, ())
    uses_by_kind = {
        custom_use.kind: custom_use
        for custom_use in analyzed_graph.custom_uses_by_mono_def.values()
    }
    assert set(uses_by_kind) == {
        CustomModifierKind.CONTROLLED,
        CustomModifierKind.DAGGERED,
    }
    controlled_use = uses_by_kind[CustomModifierKind.CONTROLLED]
    daggered_use = uses_by_kind[CustomModifierKind.DAGGERED]

    # Checking records only the empty contexts local to each helper body.
    assert set(ENGINE.call_info.local_modifiers_by_edge[apply_mono, gate_mono]) == {
        NO_CALL_MODIFIERS
    }
    assert set(ENGINE.call_info.local_modifiers_by_edge[helper_mono, gate_mono]) == {
        NO_CALL_MODIFIERS
    }

    # Analysis resolves both inherited contexts to the matching custom definitions.
    assert controlled_use.unmodified_callee == gate_mono
    assert controlled_use.control_count == 1
    assert daggered_use.unmodified_callee == gate_mono
    assert daggered_use.control_count is None

    # The projected graph retains the controlled and daggered targets for both paths,
    # without retaining the unmodified gate that neither path calls.
    expected_custom_defs = {controlled_use.custom_def, daggered_use.custom_def}
    assert set(analyzed_graph.call_graph[apply_mono]) == expected_custom_defs
    assert set(analyzed_graph.call_graph[helper_mono]) == expected_custom_defs


@pytest.mark.parametrize("comptime", [False, True])
def test_custom_modifier_in_returned_function(comptime):
    """A function returned by a factory needs its custom implementations (#2343)."""

    @guppy.unitary
    class custom_gate:
        @guppy
        def __call__(q: qubit) -> None:
            pass

        @guppy
        def controlled[n: nat](q: qubit, _controls: array[qubit, n]) -> None:
            x(q)

    @guppy
    def loaded(q: qubit, c: qubit) -> None:
        with control(c):
            custom_gate(q)

    factory_decorator = guppy.comptime if comptime else guppy

    @factory_decorator
    def factory() -> Function[[qubit, qubit], None]:
        return loaded

    @guppy
    def main() -> int:
        q = qubit()
        c = qubit()
        x(c)
        f = factory()
        f(q, c)
        result = measure(q).read()
        discard(c)
        return 1 if result else 0

    main.check()
    analyzed_graph = ENGINE.analyzed_graph
    assert analyzed_graph is not None
    [custom_use] = analyzed_graph.custom_uses_by_mono_def.values()
    assert custom_use.control_count == 1
    assert custom_use.custom_def in analyzed_graph.call_graph[loaded.id, ()]


def test_loaded_function_does_not_inherit_modifiers():
    """Load chains start fresh contexts, then propagate local modifiers to calls."""

    @guppy.unitary
    class custom_gate:
        @guppy
        def __call__(q: qubit) -> None:
            pass

        @guppy
        def controlled[n: nat](q: qubit, _controls: array[qubit, n]) -> None:
            pass

        @guppy
        def daggered(q: qubit) -> None:
            pass

        @guppy
        def ctrl_daggered[n: nat](q: qubit, _controls: array[qubit, n]) -> None:
            pass

    @guppy(controllable=True)
    def helper(q: qubit) -> None:
        custom_gate(q)

    @guppy
    def loaded[n: nat](q: qubit, c: qubit) -> None:
        with control(c):
            helper(q)

    @guppy
    def factory() -> Function[[qubit, qubit], None]:
        return loaded[2]

    @guppy(daggerable=True)
    def loader() -> None:
        f = factory

    @guppy
    def main() -> None:
        with dagger:
            loader()

    main.check()
    analyzed_graph = ENGINE.analyzed_graph
    assert analyzed_graph is not None
    [custom_use] = analyzed_graph.custom_uses_by_mono_def.values()
    assert custom_use.kind == CustomModifierKind.CONTROLLED
    assert custom_use.control_count == 1
    assert analyzed_graph.call_graph[loader.id, ()] == frozenset()
    assert analyzed_graph.call_graph[factory.id, ()] == frozenset()
    loaded_mono = (loaded.id, (ConstArg(ConstValue(nat_type(), 2)),))
    assert analyzed_graph.call_graph[loaded_mono] == frozenset({(helper.id, ())})
    assert analyzed_graph.call_graph[helper.id, ()] == frozenset(
        {custom_use.custom_def}
    )


def test_propagated_context_does_not_change_unmodified_invocation():
    """The same callable specialization can be invoked with two contexts."""

    @guppy.unitary
    class custom_gate:
        @guppy
        def __call__(q: qubit) -> None:
            pass

        @guppy
        def controlled[n: nat](q: qubit, _controls: array[qubit, n]) -> None:
            pass

    @guppy(controllable=True)
    def apply(f: Controllable[[qubit], None], q: qubit) -> None:
        f(q)

    @guppy
    def main(q1: qubit, q2: qubit, control_qubit: qubit) -> None:
        apply(custom_gate, q1)
        with control(control_qubit):
            apply(custom_gate, q2)

    main.check()

    analyzed_graph = ENGINE.analyzed_graph
    assert analyzed_graph is not None
    # Both call sites share the same monomorphized higher-order function.
    [apply_mono] = {
        callee
        for callee in analyzed_graph.call_graph[main.id, ()]
        if callee[0] == apply.id
    }
    [custom_use] = analyzed_graph.custom_uses_by_mono_def.values()
    gate_mono = (custom_gate.id, ())

    # Projecting contextual states keeps both valid targets: the unmodified invocation
    # reaches __call__, while the controlled invocation reaches controlled[1].
    assert gate_mono in analyzed_graph.call_graph[apply_mono]
    assert custom_use.custom_def in analyzed_graph.call_graph[apply_mono]
    # Propagation must not mutate the empty local label checked inside apply.
    assert set(ENGINE.call_info.local_modifiers_by_edge[apply_mono, gate_mono]) == {
        NO_CALL_MODIFIERS
    }


def test_library_compiles_custom_dagger():
    """Regression test for https://github.com/Quantinuum/guppylang/issues/2469."""

    @guppy.unitary
    class custom_gate:
        @guppy
        def __call__(q: qubit) -> None:
            s(q)

        @guppy
        def daggered(q: qubit) -> None:
            x(q)

    @guppy
    def main(q: qubit) -> None:
        with dagger:
            custom_gate(q)

    hugr = GuppyLibrary.from_members(main).compile().modules[0]
    gate_names = [
        data.op.op_def().name
        for _, data in hugr.nodes()
        if isinstance(data.op, ops.ExtOp)
    ]
    # Automatic daggering of S would produce Sdg instead of the custom X.
    assert gate_names == ["X"]
