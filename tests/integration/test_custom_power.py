"""Custom power methods: checking and initial HUGR, before ModifierPass."""

import importlib.util
import sys

import pytest

from guppylang_internals.checker.modifier import CustomModifierKind, PowerContext
from guppylang_internals.engine import ENGINE
from guppylang_internals.nodes import CheckedModifiedBlock

POWER_METHODS = ("powered", "power_daggered", "ctrl_powered", "ctrl_power_daggered")


@pytest.fixture
def load_gate(tmp_path, monkeypatch):
    """Load actual source files so Guppy can inspect each class's AST."""

    def load(
        methods,
        call_decorator="@guppy",
        call_params="",
        call_args="q: qubit, x: int",
        extra_source="",
    ):
        source = (
            "from guppylang import guppy\n"
            "from guppylang.decorator import expected_qubits\n"
            "from guppylang.std.builtins import (\n"
            "    array, nat, power, dagger, control, owned\n)\n"
            "from guppylang.std.quantum import qubit\n\n"
            "@guppy.unitary\nclass gate:\n"
            f"    {call_decorator}\n"
            f"    def __call__{call_params}({call_args}) -> None:\n        pass\n\n"
            + methods
            + extra_source
        )
        path = tmp_path / "custom_power.py"
        path.write_text(source)
        spec = importlib.util.spec_from_file_location("custom_power", path)
        module = importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, "custom_power", module)
        spec.loader.exec_module(module)
        return module

    return load


def method(
    name, args=None, params=None, output="None", body="pass", decorator="@guppy"
):
    controlled = name.startswith("ctrl_") or name == "controlled"
    if params is None:
        params = "[c: nat]" if controlled else ""
    if args is None:
        args = "q: qubit, x: int"
        if controlled:
            args += ", controls: array[qubit, c]"
        if name in POWER_METHODS:
            args += ", exponent: nat"
    return (
        f"    {decorator}\n    def {name}{params}({args}) -> {output}:\n"
        f"        {body}\n\n"
    )


@pytest.mark.parametrize("name", POWER_METHODS)
@pytest.mark.parametrize("call_count", [1, 2])
@pytest.mark.parametrize("nested", [False, True])
def test_power_dispatch_requires_single_call(
    load_gate, name, call_count, nested, validate
):
    """Select powered overrides only for blocks containing exactly one call.

    All seven custom methods are available, so lookup could otherwise choose the
    powered variant incorrectly. Two calls to the same gate must use its ordinary
    dagger/control override and repeat the complete sequence. Check both a single
    combined with statement and a power block wrapping a control/dagger block;
    modifier constructors themselves must not be counted as body calls. Verify
    registered contexts and initial HUGR, without running modifier resolution.
    """
    other_modifiers = []
    if "daggered" in name:
        other_modifiers.append("dagger")
    if name.startswith("ctrl_"):
        other_modifiers.append("control(controls)")
    if nested and other_modifiers:
        block = "    with power(exponent):\n"
        block += f"        with {', '.join(other_modifiers)}:\n"
        indent = "            "
    else:
        block = f"    with {', '.join(['power(exponent)', *other_modifiers])}:\n"
        indent = "        "
    block += (indent + "gate(q, x)\n") * call_count
    base_names = ["daggered", "controlled", "ctrl_daggered"]
    module = load_gate(
        "".join(method(kind) for kind in [*base_names, *POWER_METHODS]),
        extra_source=(
            "\n@guppy\ndef main(q: qubit, x: int, "
            "controls: array[qubit, 2], exponent: nat) -> None:\n" + block
        ),
    )
    module.main.check()
    assert ENGINE.analyzed_graph is not None
    expected_name = (
        name
        if call_count == 1
        else {
            "powered": None,
            "power_daggered": "daggered",
            "ctrl_powered": "controlled",
            "ctrl_power_daggered": "ctrl_daggered",
        }[name]
    )
    assert {
        use.kind.value for use in ENGINE.analyzed_graph.custom_uses_by_mono_def.values()
    } == ({expected_name} if expected_name else set())
    contexts = ENGINE.call_info.local_modifiers_by_edge[
        (module.main.id, ()), (module.gate.id, ())
    ]
    assert {context.power_ctx for context in contexts} == {
        PowerContext.PoweredSingleCall
        if call_count == 1
        else PowerContext.PoweredMultipleCalls
    }
    checked_main = ENGINE.checked[module.main.id, ()]
    blocks = [
        stmt
        for bb in checked_main.cfg.bbs
        for stmt in bb.statements
        if isinstance(stmt, CheckedModifiedBlock)
    ]
    assert len(blocks) == 1
    # A lone nested with is a candidate; its inner block determines eligibility.
    assert blocks[0].has_single_call == (
        (nested and bool(other_modifiers)) or call_count == 1
    )
    validate(module.main.with_minimal_opt().compile_function(), export=False)


def test_power_eligibility_is_recorded_per_block(load_gate, validate):
    """Keep single-call and multi-call contexts separate for the same call edge.

    The first block powers one gate call and requires ctrl_power_daggered. The
    second powers a sequence of two calls and requires ctrl_daggered instead.
    Both contexts target the same monomorphized gate, so the edge must retain two
    distinct labels and both custom implementations must reach initial HUGR.
    """
    module = load_gate(
        "".join(
            method(name)
            for name in [
                "daggered",
                "controlled",
                "ctrl_daggered",
                *POWER_METHODS,
            ]
        ),
        extra_source=(
            "\n@guppy\ndef main(q: qubit, x: int, "
            "controls: array[qubit, 2], exponent: nat) -> None:\n"
            "    with control(controls), dagger, power(exponent):\n"
            "        gate(q, x)\n"
            "    with control(controls), dagger, power(exponent):\n"
            "        gate(q, x)\n        gate(q, x)\n"
        ),
    )
    module.main.check()
    assert ENGINE.analyzed_graph is not None
    assert {
        use.kind for use in ENGINE.analyzed_graph.custom_uses_by_mono_def.values()
    } == {
        CustomModifierKind.CTRL_DAGGERED,
        CustomModifierKind.CTRL_POWER_DAGGERED,
    }
    contexts = ENGINE.call_info.local_modifiers_by_edge[
        (module.main.id, ()), (module.gate.id, ())
    ]
    assert {context.power_ctx for context in contexts} == {
        PowerContext.PoweredSingleCall,
        PowerContext.PoweredMultipleCalls,
    }
    validate(module.main.with_minimal_opt().compile_function(), export=False)


@pytest.mark.parametrize("helper_calls", [1, 2])
def test_power_is_not_distributed_through_helpers(load_gate, helper_calls, validate):
    """Repeat a helper as a whole rather than powering each call inside it.

    The modifier block has one helper call, but no custom helper implementation
    consumes its exponent. Control and dagger still reach each gate inside the
    helper; power is not eligible for custom dispatch there. This remains true
    even for a helper with one call, since lookup has crossed a function boundary.
    """
    module = load_gate(
        "".join(
            method(name)
            for name in [
                "daggered",
                "controlled",
                "ctrl_daggered",
                *POWER_METHODS,
            ]
        ),
        extra_source=(
            "\n@guppy(unitary=True)\ndef helper(q: qubit, x: int) -> None:\n"
            + "    gate(q, x)\n" * helper_calls
            + "\n@guppy\ndef main(q: qubit, x: int, "
            "controls: array[qubit, 2], exponent: nat) -> None:\n"
            "    with control(controls), dagger, power(exponent):\n"
            "        helper(q, x)\n"
        ),
    )
    module.main.check()
    assert ENGINE.analyzed_graph is not None
    assert {
        use.kind for use in ENGINE.analyzed_graph.custom_uses_by_mono_def.values()
    } == {
        CustomModifierKind.CTRL_DAGGERED,
    }
    validate(module.main.with_minimal_opt().compile_function(), export=False)


def test_inner_power_inherits_multicall_ineligibility(load_gate, validate):
    """Preserve the enclosing block's ineligibility when composing nested power."""
    module = load_gate(
        method("powered"),
        extra_source=(
            "\n@guppy\ndef main(q: qubit, x: int, exponent: nat) -> None:\n"
            "    with power(exponent):\n"
            "        gate(q, x)\n"
            "        with power(exponent):\n            gate(q, x)\n"
        ),
    )
    module.main.check()
    assert ENGINE.analyzed_graph is not None
    contexts = ENGINE.call_info.local_modifiers_by_edge[
        (module.main.id, ()), (module.gate.id, ())
    ]
    assert {context.power_ctx for context in contexts} == {
        PowerContext.PoweredMultipleCalls
    }
    assert not ENGINE.analyzed_graph.custom_uses_by_mono_def
    validate(module.main.with_minimal_opt().compile_function(), export=False)


def test_multicall_power_uses_unpowered_methods_for_each_gate(load_gate, validate):
    """Require ctrl_daggered for both distinct gates in one powered sequence.

    Each gate provides all seven custom methods. Repeating the pair must preserve
    their interleaving, so neither ctrl_power_daggered method may be selected.
    Assert that both parent definitions get their own ctrl_daggered use and
    validate the initial HUGR, without running the unfinished ModifierPass.
    """
    methods = "".join(
        method(name)
        for name in [
            "daggered",
            "controlled",
            "ctrl_daggered",
            *POWER_METHODS,
        ]
    )
    module = load_gate(
        methods,
        extra_source=(
            "\n@guppy.unitary\nclass other_gate:\n"
            "    @guppy\n    def __call__(q: qubit, x: int) -> None:\n        pass\n\n"
            + methods
            + "\n@guppy\ndef main(q: qubit, x: int, "
            "controls: array[qubit, 2], exponent: nat) -> None:\n"
            "    with control(controls), dagger, power(exponent):\n"
            "        gate(q, x)\n        other_gate(q, x)\n"
        ),
    )
    module.main.check()
    assert ENGINE.analyzed_graph is not None
    uses = list(ENGINE.analyzed_graph.custom_uses_by_mono_def.values())
    assert len(uses) == 2
    assert {use.kind for use in uses} == {CustomModifierKind.CTRL_DAGGERED}
    assert {use.unmodified_callee[0] for use in uses} == {
        module.gate.id,
        module.other_gate.id,
    }
    validate(module.main.with_minimal_opt().compile_function(), export=False)
