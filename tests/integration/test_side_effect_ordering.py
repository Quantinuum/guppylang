"""Tests that the compiler correctly inserts order edges between operations that have
side-effects.
"""

from hugr.std.collections.borrow_array import EXTENSION as BORROW_ARRAY_EXTENSION
from hugr import ops, Hugr, Node
from hugr.std import PRELUDE
import itertools
from hugr import ops as hops
import pytest
from tket_exts import result

from guppylang import guppy
from guppylang.std.builtins import Function, divmod, nat, owned, panic
from guppylang.std.num import int as guppy_int
from guppylang.std.quantum import qubit, maybe_qubit
from guppylang.std.quantum.functional import cx, h

from guppylang_internals.analysis.callgraph import CallGraph
from guppylang_internals.analysis.effects import compute_effects
from guppylang_internals.engine import ENGINE
from guppylang_internals.std._internal.compiler.tket_exts import (
    QUANTUM_EXTENSION,
    QSYSTEM_RANDOM_EXTENSION,
    RESULT_EXTENSION,
)
from guppylang.std.builtins import output, array
from guppylang.std.qsystem.random import RNG
from guppylang.std.quantum import discard, measure
from guppylang_internals.tys import Effect


def find_ext_nodes(hugr: Hugr, qualified_name: str) -> list[Node]:
    """Returns all extension nodes in a Hugr that match the given qualified name."""
    return [
        node for node, data in hugr.nodes() if name_matches(data.op, qualified_name)
    ]


def name_matches(op: ops.Op, qualified_name: str) -> bool:
    """Checks if an op is an extension op that matches the given qualified name."""
    match op:
        case ops.ExtOp() as ext_op:
            return ext_op.op_def().qualified_name() == qualified_name
        case ops.Custom(op_name=op_name, extension=extension):
            return qualified_name == (
                f"{extension}.{op_name}" if extension else op_name
            )
        case _:
            return False


def check_order(hugr: Hugr, nodes: list[Node]) -> None:
    """Checks that the provided nodes appear in the specified order in the order-edge
    graph with no intervening nodes."""
    for node, next_n in itertools.pairwise(nodes):
        assert next_n in hugr.outgoing_order_links(node), (
            f"Expected order edge from {node} to {next_n}"
        )


def test_loads_do_not_propagate_call_effects():
    @guppy
    def leaf() -> None:
        panic("only happens when called")

    @guppy
    def root() -> Function[[], None]:
        return leaf

    root.check()

    assert ENGINE.analyzed_graph is not None
    effects = compute_effects(
        CallGraph(ENGINE.analyzed_graph.call_graph), ENGINE.call_info.func_effects
    )
    assert ENGINE.analyzed_graph.load_graph[root.id, ()] == frozenset({(leaf.id, ())})
    assert effects[root.id, ()] == frozenset()
    assert effects[leaf.id, ()]


def test_input_output(validate):
    @guppy
    def main() -> None:
        q = qubit()
        q = f(q)
        b = measure(q).read()

        output("b", b)

    @guppy
    def f(q: qubit @ owned) -> qubit:
        return q

    program = main.compile()
    validate(program)

    hugr = program.modules[0]
    [a] = find_ext_nodes(hugr, QUANTUM_EXTENSION.get_op("QAlloc").qualified_name())
    [r] = find_ext_nodes(hugr, RESULT_EXTENSION.get_op("result_bool").qualified_name())
    [inp, out] = hugr.children(hugr[r].parent)[:2]
    # Allocation has to be before result in case it panics
    check_order(hugr, [inp, a, r, out])


def test_output_panic(validate):
    @guppy
    def test() -> None:
        output("a", True)
        output("b", 10)
        panic("Boo!")
        exit("Foo!", 1)
        output("c", 10.5)

    compiled = test.compile_function()
    validate(compiled)

    # Check that we have the expected order edges between the outputs
    hugr = compiled.modules[0]
    [a] = find_ext_nodes(hugr, RESULT_EXTENSION.get_op("result_bool").qualified_name())
    [b] = find_ext_nodes(hugr, RESULT_EXTENSION.get_op("result_int").qualified_name())
    [p] = find_ext_nodes(hugr, PRELUDE.get_op("panic").qualified_name())
    [e] = find_ext_nodes(hugr, PRELUDE.get_op("exit").qualified_name())
    [c] = find_ext_nodes(hugr, RESULT_EXTENSION.get_op("result_f64").qualified_name())
    check_order(hugr, [a, b, p, e, c])


def test_qalloc_qfree(validate):
    @guppy
    def test() -> None:
        q1 = qubit()
        q2 = qubit()
        q3 = qubit()
        discard(q1)
        discard(q2)
        discard(q3)
        q4 = qubit()
        discard(q4)

    compiled = test.compile_function()
    validate(compiled)

    # Check that we have the expected order edges between the allocations and frees
    hugr = compiled.modules[0]
    [a1, a2, a3, a4] = find_ext_nodes(
        hugr, QUANTUM_EXTENSION.get_op("QAlloc").qualified_name()
    )
    [d1, d2, d3, d4] = find_ext_nodes(
        hugr, QUANTUM_EXTENSION.get_op("QFree").qualified_name()
    )

    for free in [d1, d2, d3]:
        check_order(hugr, [a1, a2, a3, free, a4, d4])
        for other_free in [d1, d2, d3]:
            if free != other_free:
                assert not has_order_path(hugr, free, other_free)


def test_different_effects_parallel(validate):
    @guppy
    def test(arr: array[qubit, 2] @ owned) -> None:
        output("a", True)  # Output effect
        q = arr.take(1)  # Panic effect
        arr.discard_all_taken()  # Panic effect
        # q = measure_and_reset(q)
        mq = maybe_qubit()  # Allocation only
        q2 = mq.unwrap()  # Panic only
        discard(q)  # Free effect
        discard(q2)  # Free effect

    compiled = test.compile_function()
    validate(compiled)

    hugr = compiled.modules[0]
    [out_a] = find_ext_nodes(
        hugr, RESULT_EXTENSION.get_op("result_bool").qualified_name()
    )
    [take] = find_ext_nodes(
        hugr, BORROW_ARRAY_EXTENSION.get_op("borrow").qualified_name()
    )
    [discard_all_borrowed] = find_ext_nodes(
        hugr, BORROW_ARRAY_EXTENSION.get_op("discard_all_borrowed").qualified_name()
    )
    [qfree1, qfree2] = find_ext_nodes(
        hugr, QUANTUM_EXTENSION.get_op("QFree").qualified_name()
    )
    [qalloc] = find_ext_nodes(
        hugr, QUANTUM_EXTENSION.get_op("TryQAlloc").qualified_name()
    )
    [unwrap] = [
        node for node, data in hugr.nodes() if isinstance(data.op, ops.Conditional)
    ]
    [inp, outp] = hugr.children(hugr[out_a].parent)[:2]

    # Input node links to out_a via OUTPUT effect and qalloc via ALLOC effect
    assert set(hugr.outgoing_order_links(inp)) == {out_a, qalloc}

    # OUTPUT / PANIC effect
    assert set(hugr.outgoing_order_links(out_a)) == {take, discard_all_borrowed, unwrap}

    # ALLOC / FREE effect
    assert set(hugr.outgoing_order_links(qalloc)) == {qfree1, qfree2}

    # Output node collects last nodes from all effects
    final_nodes = {take, discard_all_borrowed, unwrap, qfree1, qfree2}
    assert set(hugr.incoming_order_links(outp)) == final_nodes
    for n in final_nodes:
        assert list(hugr.outgoing_order_links(n)) == [outp]


def test_rng_context_lifetimes(validate):
    @guppy
    def test() -> None:
        rng = RNG(42)
        _ = rng.random_int()
        rng.discard()

        rng = RNG(84)
        _ = rng.random_int()
        rng.discard()

    compiled = test.compile_function()
    validate(compiled)

    hugr = compiled.modules[0]
    [new1, new2] = find_ext_nodes(
        hugr, QSYSTEM_RANDOM_EXTENSION.get_op("NewRNGContext").qualified_name()
    )
    [delete1, delete2] = find_ext_nodes(
        hugr, QSYSTEM_RANDOM_EXTENSION.get_op("DeleteRNGContext").qualified_name()
    )
    [inp, out] = hugr.children(hugr[new1].parent)[:2]
    for n, nxt in itertools.pairwise([inp, new1, delete1, new2, delete2, out]):
        # Allow intervening Conditionals
        assert has_order_path(hugr, n, nxt)


def test_rng_effect_propagates_through_call(validate):
    @guppy
    def use_rng() -> None:
        rng = RNG(42)
        _ = rng.random_int()
        rng.discard()

    @guppy
    def test() -> None:
        q1 = qubit()
        discard(q1)
        use_rng()
        q2 = qubit()
        discard(q2)

    compiled = test.with_minimal_opt().compile_function()
    validate(compiled)

    hugr = compiled.modules[0]
    [delete] = find_ext_nodes(
        hugr, QSYSTEM_RANDOM_EXTENSION.get_op("DeleteRNGContext").qualified_name()
    )
    helper_parent = hugr[delete].parent
    [constructor_call] = [
        node
        for node, data in hugr.nodes()
        if isinstance(data.op, ops.Call) and data.parent == helper_parent
    ]
    [helper_inp, helper_out] = hugr.children(helper_parent)[:2]
    check_order(hugr, [helper_inp, constructor_call, delete, helper_out])

    [alloc1, alloc2] = find_ext_nodes(
        hugr, QUANTUM_EXTENSION.get_op("QAlloc").qualified_name()
    )
    [free1, free2] = find_ext_nodes(
        hugr, QUANTUM_EXTENSION.get_op("QFree").qualified_name()
    )
    [call] = [
        node
        for node, data in hugr.nodes()
        if isinstance(data.op, ops.Call) and data.parent == hugr[alloc1].parent
    ]
    [test_inp, test_out] = hugr.children(hugr[call].parent)[:2]

    check_order(hugr, [test_inp, alloc1, free1, alloc2, free2, test_out])
    assert list(hugr.incoming_order_links(call)) == [test_inp]
    assert list(hugr.outgoing_order_links(call)) == [test_out]


def test_call(validate):
    @guppy
    def my_discard(q: qubit @ owned) -> None:
        discard(q)

    @guppy
    def test() -> None:
        q1 = qubit()
        my_discard(q1)
        q2 = qubit()
        f = my_discard
        f(q2)

    # Disable optimization so the calls don't get inlined.
    compiled = test.with_minimal_opt().compile_function()
    validate(compiled)

    # Check that we have the expected order edges between the allocations and calls
    hugr = compiled.modules[0]
    [a1, a2] = find_ext_nodes(hugr, QUANTUM_EXTENSION.get_op("QAlloc").qualified_name())
    [d1, d2] = [node for node, data in hugr.nodes() if isinstance(data.op, ops.Call)]
    check_order(hugr, [a1, d1, a2, d2])


def test_nested(validate):
    @guppy
    def test() -> None:
        qs1 = array(qubit() for _ in range(10))
        array(measure(q).read() for q in qs1)
        qs2 = array(qubit() for _ in range(10))
        array(discard(q) for q in qs2)

    compiled = test.compile_function()
    validate(compiled)

    # Check that we have the expected order edges between the comprehension tail loops
    hugr = compiled.modules[0]
    [l1, l2, l3, l4] = [
        node for node, data in hugr.nodes() if isinstance(data.op, ops.TailLoop)
    ]
    [inp, out] = hugr.children(hugr[l1].parent)[:2]
    check_order(hugr, [inp, l1, l2, l3, l4, out])

    for loop in [l1, l2, l3, l4]:
        # check_order is too strict (does not allow intervening nodes).
        # Just make sure there is a path from Input node to Output node.
        assert has_order_path(hugr, *hugr.children(loop)[:2])


def test_pure_quantum_calls_have_no_order_edges(validate):
    @guppy
    def apply_gates(q1: qubit @ owned, q2: qubit @ owned) -> tuple[qubit, qubit]:
        q1 = h(q1)
        q1, q2 = cx(q1, q2)
        return q1, q2

    @guppy
    def main(
        q1: qubit @ owned,
        q2: qubit @ owned,
        q3: qubit @ owned,
        q4: qubit @ owned,
    ) -> tuple[qubit, qubit, qubit, qubit]:
        q1, q2 = apply_gates(q1, q2)
        q3, q4 = apply_gates(q3, q4)
        q2, q3 = apply_gates(q2, q3)
        return q1, q2, q3, q4

    package = main.with_minimal_opt().compile_function()
    validate(package)

    hugr = package.modules[0]
    calls = [node for node, data in hugr.nodes() if isinstance(data.op, hops.Call)]
    assert len(calls) == 5

    [main_node] = [
        node
        for node, data in hugr.nodes()
        if isinstance(data.op, hops.FuncDefn) and "main" in data.op.f_name
    ]

    main_calls = [
        node
        for node, data in hugr.nodes()
        if isinstance(data.op, hops.Call) and main_node in ancestors(hugr, node)
    ]
    assert len(main_calls) == 3

    def has_directed_path(source, target):
        return any(
            destination.node == target or has_directed_path(destination.node, target)
            for _, destinations in hugr.outgoing_links(source)
            for destination in destinations
        )

    first_call, second_call, _ = main_calls
    assert not has_directed_path(first_call, second_call)
    assert not has_directed_path(second_call, first_call)


def ancestors(hugr, node):
    while (parent := hugr[node].parent) is not None:
        yield parent
        node = parent


def has_order_path(hugr, source, target):
    return any(
        node == target or has_order_path(hugr, node, target)
        for node in hugr.outgoing_order_links(source)
    )


def get_called_func_name(hugr, call_node):
    from hugr.tys import FunctionKind

    srcs = [
        srcs
        for tgt, srcs in hugr.incoming_links(call_node)
        if isinstance(hugr.port_kind(tgt), FunctionKind)
    ]
    [[static_outport]] = srcs
    op = hugr[static_outport.node].op
    assert isinstance(op, hops.FuncDefn)
    return op.f_name


@pytest.mark.parametrize("number_type", [guppy_int, nat], ids=["int", "nat"])
@pytest.mark.parametrize("op", ["idiv_u", "imod_u", "idivmod_u"])
def test_integer_division_panic_effects(number_type, op, validate):
    @guppy.comptime
    def division_call(a: number_type, b: number_type) -> number_type:
        if op == "idiv_u":
            return a // b
        elif op == "imod_u":
            return a % b
        elif op == "idivmod_u":
            q, r = divmod(a, b)
            return q + r
        else:
            raise ValueError(f"Unknown operation: {op}")

    @guppy
    def main(a: number_type, b: number_type) -> number_type:
        output("before", True)
        result = division_call(a, b)
        output("after", False)
        return result

    package = main.with_minimal_opt().compile_function()

    assert ENGINE.analyzed_graph is not None
    effects = compute_effects(
        CallGraph(ENGINE.analyzed_graph.call_graph), ENGINE.call_info.func_effects
    )
    assert effects[division_call.id, ()] == frozenset({Effect.PANIC})
    type_name = "nat" if number_type is nat else "int"
    validate(package, name=f"{type_name}_{op}")

    [hugr] = package.modules
    [before, after] = find_ext_nodes(hugr, result.result_bool_def.qualified_name())
    [call] = [
        node
        for node, data in hugr.nodes()
        if isinstance(data.op, ops.Call)
        and "division_call" in get_called_func_name(hugr, node)
    ]
    check_order(hugr, [before, call, after])

    op_name = op if number_type is nat else "idivmod_u"
    [divide] = find_ext_nodes(hugr, f"arithmetic.int.{op_name}")
    [inp, out] = hugr.children(hugr[divide].parent)[:2]
    check_order(hugr, [inp, divide, out])


def test_panicking_calls_have_order_edges(validate):
    @guppy
    def panicking_func() -> None:
        panic("From panicking function")

    @guppy
    def pure_func() -> None:
        pass

    @guppy
    def main() -> None:
        panicking_func()
        pure_func()
        panic("From main")
        pure_func()
        panicking_func()

    package = main.with_minimal_opt().compile_function()
    validate(package)

    hugr = package.modules[0]
    [main_node] = [
        node
        for node, data in hugr.nodes()
        if isinstance(data.op, hops.FuncDefn) and "main" in data.op.f_name
    ]

    main_calls = [
        node
        for node, data in hugr.nodes()
        if isinstance(data.op, hops.Call) and main_node in ancestors(hugr, node)
    ]

    assert [
        "panicking_func" in get_called_func_name(hugr, node) for node in main_calls
    ] == [True, False, False, True]
    assert ["pure_func" in get_called_func_name(hugr, node) for node in main_calls] == [
        False,
        True,
        True,
        False,
    ]
    [panic_call1, pure_call1, pure_call2, panic_call2] = main_calls

    [panic_op] = [
        node
        for node, data in hugr.nodes()
        if isinstance(data.op, hops.ExtOp)
        and data.op.op_def().qualified_name()
        == PRELUDE.get_op("panic").qualified_name()
        and main_node in ancestors(hugr, node)
    ]

    # We used minimal-opt, so don't look directly inside main (that would be only a CFG)
    [inp, out] = hugr.children(hugr[panic_op].parent)[:2]
    for pure_call in [pure_call1, pure_call2]:
        for op in [inp, out, panic_call1, panic_op, panic_call2]:
            assert not has_order_path(hugr, pure_call, op)
            assert not has_order_path(hugr, op, pure_call)

    panics = [panic_call1, panic_op, panic_call2]
    for p in panics:
        check_order(hugr, [inp, p, out])
        for other_p in panics:
            if other_p != p:
                assert not has_order_path(hugr, p, other_p)
                assert not has_order_path(hugr, other_p, p)


def test_nested_panicking_calls(validate):
    @guppy
    def main() -> None:
        def panicking_function() -> None:
            panic("From panicking function")

        def pure_function() -> None:
            pass

        panicking_function()
        pure_function()
        panic("From main")
        pure_function()
        panicking_function()

    package = main.with_minimal_opt().compile_function()
    validate(package)

    hugr = package.modules[0]
    [main_node] = [
        node
        for node, data in hugr.nodes()
        if isinstance(data.op, hops.FuncDefn) and "main" in data.op.f_name
    ]

    main_calls = [
        node
        for node, data in hugr.nodes()
        if isinstance(data.op, hops.Call) and main_node in ancestors(hugr, node)
    ]

    assert [
        "panicking_function" in get_called_func_name(hugr, node) for node in main_calls
    ] == [True, False, False, True]
    assert [
        "pure_function" in get_called_func_name(hugr, node) for node in main_calls
    ] == [
        False,
        True,
        True,
        False,
    ]
    [panic_call1, pure_call1, pure_call2, panic_call2] = main_calls

    [panic_op] = [
        node
        for node, data in hugr.nodes()
        if isinstance(data.op, hops.ExtOp)
        and data.op.op_def().qualified_name()
        == PRELUDE.get_op("panic").qualified_name()
        and main_node in ancestors(hugr, node)
    ]

    # We used minimal-opt, so don't look directly inside main (that would be only a CFG)
    [inp, out] = hugr.children(hugr[panic_op].parent)[:2]
    for pure_call in [pure_call1, pure_call2]:
        for op in [inp, out, panic_call1, panic_op, panic_call2]:
            assert not has_order_path(hugr, pure_call, op)
            assert not has_order_path(hugr, op, pure_call)

    panics = [panic_call1, panic_op, panic_call2]
    for p in panics:
        check_order(hugr, [inp, p, out])
        for other_p in panics:
            if other_p != p:
                assert not has_order_path(hugr, p, other_p)
                assert not has_order_path(hugr, other_p, p)


def test_decl(validate):
    @guppy.declare
    def foo() -> int: ...

    @guppy
    def bar() -> int:
        return foo()

    @guppy
    def main() -> int:
        return bar()

    pkg = main.with_minimal_opt().compile_function()
    validate(pkg)
    hugr = pkg.modules[0]
    [main_node] = [
        node
        for node, data in hugr.nodes()
        if isinstance(data.op, hops.FuncDefn) and "main" in data.op.f_name
    ]
    [inp, out, call_cfg] = hugr.children(main_node)

    assert isinstance(hugr[inp].op, hops.Input)
    assert isinstance(hugr[out].op, hops.Output)
    [call] = [
        node
        for node in hugr.descendants(call_cfg)
        if isinstance(hugr[node].op, hops.Call)
    ]
    assert "bar" in get_called_func_name(hugr, call)

    check_order(hugr, [inp, call_cfg, out])


def test_qarray_exit(validate):
    from guppylang.std.quantum import h

    @guppy
    def foo(arr: array[qubit, 3]) -> None:
        h(arr[0])
        exit("Success")
        h(arr[0])  # Should be borrow-squashed
        exit("Failure")  # Well we shouldn't have got here...

    pkg = foo.with_minimal_opt().compile_function()
    validate(pkg)
    hugr = pkg.modules[0]

    [get1, get2] = find_ext_nodes(hugr, "collections.borrow_arr.borrow")
    [set1, set2] = find_ext_nodes(hugr, "collections.borrow_arr.return")
    [exit1, exit2] = find_ext_nodes(hugr, "prelude.exit")

    [inp, out] = hugr.children(hugr[get1].parent)[:2]
    # get/set are in parallel because we don't care about order of panics
    # (looking at order edges. Value edges will enforce serialization!)
    for n in [get1, set1]:
        check_order(hugr, [inp, n, exit1])
    for n in [get2, set2]:
        check_order(hugr, [exit1, n, exit2, out])

    pkg = foo.compile_function()
    validate(pkg)
    hugr = pkg.modules[0]

    [get1] = find_ext_nodes(hugr, "collections.borrow_arr.borrow")
    # set1, get2 borrow-squashed
    [set2] = find_ext_nodes(hugr, "collections.borrow_arr.return")
    [exit1, exit2] = find_ext_nodes(hugr, "prelude.exit")

    check_order(hugr, [get1, exit1, set2, exit2])


def test_qarray_put_take_exit(validate):
    @guppy
    def foo(arr: array[qubit, 3]) -> None:
        q = arr.take(0)
        exit("Success")
        q = h(q)  # Dataflow parallel
        arr.put(q, 0)
        q = arr.take(0)
        exit("Failure")  # Well we shouldn't have got here...
        arr.put(q, 0)

    pkg = foo.with_minimal_opt().compile_function()
    validate(pkg)
    hugr = pkg.modules[0]

    [get1, get2] = find_ext_nodes(hugr, "collections.borrow_arr.borrow")
    [put1, put2] = find_ext_nodes(hugr, "collections.borrow_arr.return")
    [exit1, exit2] = find_ext_nodes(hugr, "prelude.exit")

    for n in [get2, put1]:
        check_order(hugr, [get1, exit1, n, exit2, put2])

    pkg = foo.compile_function()
    validate(pkg)
    hugr = pkg.modules[0]

    [get1] = find_ext_nodes(hugr, "collections.borrow_arr.borrow")
    # put1, get2 borrow-squashed
    [put2] = find_ext_nodes(hugr, "collections.borrow_arr.return")
    [exit1, exit2] = find_ext_nodes(hugr, "prelude.exit")

    check_order(hugr, [get1, exit1, exit2, put2])
