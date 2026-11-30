import pytest
from hugr import ops

from guppylang import comptime
from guppylang.decorator import guppy
from guppylang.emulator import EmulatorError
from guppylang.std.array import empty_array
from guppylang.std.builtins import array, owned
from guppylang.std.lang import Function
from guppylang.std.mem import mem_swap
from guppylang.std.num import nat
from guppylang.std.platform import output
from guppylang_internals.std._internal.compiler.arithmetic import UnsignedIntVal
from tests.util import compile_guppy

from guppylang.optimizer import OptimizationLevel
from guppylang.std.quantum import (
    qubit,
    discard,
    measure,
    h,
    cx,
    discard_array,
    x,
    measure_array,
)


def test_len_execute(validate, run_int_fn):
    @guppy
    def main(xs: array[float, 42]) -> int:
        return len(xs)

    validate(main.compile_function())
    run_int_fn(main, expected=42, args=[array(float(i) for i in range(42))])


def test_len_linear(validate):
    @guppy
    def main(qs: array[qubit, 42]) -> int:
        return len(qs)

    validate(main.compile_function())


def test_len_generic(validate):
    n = guppy.nat_var("n")

    @guppy
    def foo(qs: array[bool, n]) -> bool:
        for i in range(len(qs)):
            if qs[i]:
                return True
        return False

    @guppy
    def main() -> None:
        foo(array())
        foo(array(True))
        foo(array(True, False))

    # Skip optimizations during compilation to preserve the UnsignedIntVal
    # instantiation.
    package = main.with_minimal_opt().compile_function()
    validate(package)

    hg = package.modules[0]
    nat_consts = [
        data.op.val.v
        for _, data in hg.nodes()
        if isinstance(data.op, ops.Const) and isinstance(data.op.val, UnsignedIntVal)
    ]
    assert set(nat_consts) == {0, 1, 2}


def test_index(validate):
    @compile_guppy
    def main(xs: array[int, 5], i: int) -> int:
        return xs[0] + xs[i] + xs[xs[2 * i]]

    validate(main)


def test_new_array(validate):
    @compile_guppy
    def main(x: int, y: int) -> array[int, 3]:
        xs = array(x, y, x)
        return xs

    validate(main)


def test_new_array_infer_empty(validate):
    @compile_guppy
    def main() -> array[float, 0]:
        return array()

    validate(main)


def test_new_array_infer_nested(validate):
    @compile_guppy
    def main(ys: array[int, 0] @ owned) -> array[array[int, 0], 2]:
        xs = array(ys, array())
        return xs

    validate(main)


def test_new_array_check_nested_length(validate):
    n = guppy.nat_var("n")

    @guppy
    def foo(xs: array[array[int, n], 1]) -> None:
        pass

    @guppy
    def main() -> None:
        foo(array(array(1, 2, 3)))

    validate(main.compile_function())


def test_return_linear_array(validate):
    @guppy
    def foo() -> array[qubit, 2]:
        a = array(qubit(), qubit())
        return a

    validate(foo.compile_function())


def test_subscript_drop_rest(validate):
    @guppy.declare
    def foo() -> array[int, 10]: ...

    @guppy
    def main() -> int:
        return foo()[0]

    validate(main.compile_function())


def test_linear_subscript(validate):
    @guppy.declare
    def foo(q: qubit) -> None: ...

    @guppy
    def main(qs: array[qubit, 42] @ owned, i: int) -> array[qubit, 42]:
        foo(qs[i])
        return qs

    validate(main.compile_function())


def test_inout_subscript(validate):
    @guppy.declare
    def foo(q: qubit) -> None: ...

    @guppy
    def main(qs: array[qubit, 42], i: int) -> None:
        foo(qs[i])

    validate(main.compile_function())


def test_multi_subscripts(validate):
    @guppy.declare
    def foo(q1: qubit, q2: qubit) -> None: ...

    @guppy
    def main(qs: array[qubit, 42] @ owned) -> array[qubit, 42]:
        foo(qs[0], qs[1])
        # Note: `foo(qs[0], qs[0])` is rejected at compile time
        i = 0
        foo(qs[i], qs[i])  # Will panic at runtime
        return qs

    validate(main.compile_function())


def test_inout_subscript_coerce(validate):
    """See https://github.com/CQCL/guppylang/issues/1356"""

    @guppy.declare
    def foo(q: qubit) -> None: ...

    @guppy
    def main(qs: array[qubit, 42], i: nat) -> None:
        foo(qs[i])

    validate(main.compile_function())


def test_struct_array(validate):
    @guppy.struct
    class S:
        q1: qubit
        q2: qubit

    @guppy.declare
    def foo(q1: qubit, q2: qubit) -> None: ...

    @guppy
    def main(ss: array[S, 10] @ owned) -> array[S, 10]:
        # This will panic at runtime :(
        # To make this work, we would need to replace the qubits in the struct
        # with `qubit | None` and write back `None` after `q1` has been extracted...
        foo(ss[0].q1, ss[0].q2)
        return ss

    validate(main.compile_function())


def test_enum_array(validate):
    @guppy.enum
    class E:
        VariantA = {"q1": qubit, "q2": qubit}

        @guppy
        def foo(self: "E") -> int:
            return 42

    @guppy.declare
    def foo(i: int) -> None: ...

    @guppy
    def main(es: array[E, 10] @ owned) -> array[E, 10]:
        foo(es[0].foo())
        return es

    validate(main.compile_function())


def test_nested_subscripts(validate):
    @guppy.declare
    def foo(q: qubit) -> None: ...

    @guppy.declare
    def bar(q1: qubit, q2: qubit, q3: qubit, q4: qubit) -> None: ...

    @guppy
    def main(qs: array[array[qubit, 13], 42] @ owned) -> array[array[qubit, 13], 42]:
        foo(qs[0][0])
        # The following should work *without* panicking at runtime! Accessing `qs[0][0]`
        # replaces one qubit with `None` but puts everything back into `qs` before
        # going to the next argument.
        bar(qs[0][0], qs[0][1], qs[1][0], qs[1][1])
        return qs

    validate(main.compile_function())


def test_struct_nested_subscript(validate):
    @guppy.struct
    class C:
        c: qubit
        blah: int

    @guppy.struct
    class B:
        ys: array[array[C, 10], 20]
        foo: C

    @guppy.struct
    class A:
        xs: array[B, 42]
        bar: qubit
        baz: tuple[B, B]

    @guppy.declare
    def foo(q1: qubit) -> None: ...

    @guppy
    def main(a: A @ owned, i: int, j: int, k: int) -> A:
        foo(a.xs[i].ys[j][k].c)
        return a

    validate(main.compile_function())


def test_mutate_struct_array(validate):
    @guppy.struct(frozen=False)
    class MyStruct:
        x: int
        xs: array[int, 42]

    @guppy
    def main(ss: array[MyStruct, 10]) -> int:
        ss[0].x = 0
        ss[1].xs[0] += ss[0].x + 2
        if ss[1].x > ss[0].x:
            ss[1].xs = ss[0].xs.copy()
        return ss[0].x + ss[1].xs[0]

    validate(main.compile_function())


def test_mutate_affine_classical_struct_array(run_int_fn):
    @guppy.struct
    class S:
        x: int

    @guppy
    def main() -> int:
        xs = array(S(1))
        xs[0].x = 5
        return xs[0].x

    run_int_fn(main, expected=5)


def test_overwrite_affine_array_elements(run_int_fn):
    @guppy.struct
    class S:
        x: int

    @guppy
    def main() -> int:
        xs = array(S(1), S(2))
        xs[0] = S(7)

        ys = array(array(1))
        ys[0] = array(5)

        zs = array(S(3))
        zs.take(0)
        zs[0] = S(9)

        return xs[0].x + ys[0][0] + zs[0].x

    run_int_fn(main, expected=21)


def test_generic_function(validate):
    T = guppy.type_var("T", copyable=False, droppable=False)
    n = guppy.nat_var("n")

    @guppy
    def foo(xs: array[T, n] @ owned) -> array[T, n]:
        return xs

    @guppy
    def main() -> tuple[array[int, 3], array[qubit, 2]]:
        xs = array(1, 2, 3)
        ys = array(qubit(), qubit())
        return foo(xs), foo(ys)

    validate(main.compile_function())


def test_linear_for_loop(validate):
    @guppy
    def main() -> None:
        qs = array(qubit(), qubit(), qubit())
        for q in qs:
            discard(q)

    validate(main.compile_function())


def test_exec_array(run_int_fn):
    @guppy
    def main() -> int:
        a = array(1, 2, 3)
        return a[0] + a[1] + a[2]

    run_int_fn(main, expected=6)


def test_exec_array_loop(run_int_fn):
    @guppy
    def main() -> int:
        xs = array(1, 2, 3, 4, 5, 6, 7)
        s = 0
        for el in xs:
            if el % 2 == 0:
                continue
            if el > 5:
                break
            s += el
        return s

    run_int_fn(main, expected=9)


def test_mem_swap(validate):
    @guppy
    def foo(x: qubit, y: qubit) -> None:
        mem_swap(x, y)

    @guppy
    def main() -> array[qubit, 2]:
        a = array(qubit(), qubit())
        foo(a[0], a[1])
        return a

    package = main.compile_function()
    validate(package)


def test_drop(validate):
    @compile_guppy
    def main(xs: array[int, 2] @ owned) -> None:
        ys = xs

    validate(main)


def test_copy1(run_int_fn):
    @guppy
    def main() -> int:
        xs = array(1, 2, 3)
        ys = xs.copy()
        xs = array(4, 5, 6)
        return xs[0] + ys[0]  # Check copy isn't modified

    run_int_fn(main, expected=5)


def test_copy2(run_int_fn):
    @guppy
    def main() -> int:
        xs = array(1, 2, 3)
        ys = xs.copy()
        xs = array(4, 5, 6)
        return xs[0] + ys[0]  # Check copy isn't modified

    run_int_fn(main, expected=5)


def test_copy3(run_int_fn):
    @guppy
    def main() -> int:
        xs = array(1, 2, 3)
        ys = xs.copy()
        return xs[0]  # Check original can keep being used

    run_int_fn(main, expected=1)


def test_copy_struct(run_int_fn):
    @guppy.struct
    class S:
        a: array[int, 1]

    @guppy
    def main() -> int:
        xs = array(S(array(1)), S(array(2)))
        ys = xs[0].a.copy()
        return ys[0]

    run_int_fn(main, expected=1)


def test_copy_inside(run_int_fn):
    @guppy
    def main() -> int:
        xs = array(array(1), array(1))
        ys = xs[0].copy()
        return ys[0]

    run_int_fn(main, expected=1)


def test_copy_const(run_int_fn):
    @guppy
    def main() -> int:
        xs = array(1, 2, 3).copy()
        return xs[0]

    run_int_fn(main, expected=1)


def test_subscript_assign(run_int_fn):
    @guppy
    def foo(xs: array[int, 3] @ owned, idx: int, n: int) -> array[int, 3]:
        xs[idx] = n
        return xs

    @guppy
    def main() -> int:
        xs = array(0, 0, 0)
        xs = foo(xs, 0, 2)
        return xs[0]

    run_int_fn(main, expected=2)


def test_subscript_assign_add(run_int_fn):
    @guppy
    def foo(xs: array[int, 1], n: int) -> None:
        xs[0] += n

    @guppy
    def main() -> int:
        xs = array(0)
        for i in range(6):
            foo(xs, i)
        return xs[0]

    run_int_fn(main, expected=15)


def test_subscript_assign_struct(run_int_fn):
    @guppy.struct
    class S:
        a: array[int, 2]

    @guppy
    def foo(xs: array[int, 2], idx: int, n: int) -> None:
        xs[idx] = n

    @guppy
    def main() -> int:
        s = S(array(0, 0))
        foo(s.a, 1, 42)
        return s.a[1]

    run_int_fn(main, expected=42)


def test_subscript_assign_nested(run_int_fn):
    @guppy
    def foo(xs: array[array[int, 2], 2]) -> None:
        xs[0][0] = 22

    @guppy
    def main() -> int:
        xs = array(array(11, 11), array(11, 11))
        foo(xs)
        return xs[0][0]

    run_int_fn(main, expected=22)


def test_subscript_assign_nested_struct1(run_int_fn):
    @guppy.struct
    class S:
        a: array[int, 2]

    @guppy
    def main() -> int:
        s0 = S(array(0, 0))
        s1 = S(array(1, 1))
        arr = array(s0, s1)
        arr[0].a[1] = 42
        return arr[0].a[1]

    run_int_fn(main, expected=42)


def test_subscript_assign_nested_struct2(run_int_fn):
    @guppy.struct
    class A:
        b: array[int, 2]

    @guppy.struct
    class S:
        a: array[A, 2]

    @guppy
    def main() -> int:
        s0 = S(array(A(array(0, 0)), A(array(0, 0))))
        s1 = S(array(A(array(0, 0)), A(array(0, 0))))
        arr = array(s0, s1)
        arr[0].a[1].b = array(42, 42)
        arr[0].a[1].b[0] = 43
        return arr[0].a[1].b[0]

    run_int_fn(main, expected=43)


def test_subscript_assign_nested_struct3(run_int_fn):
    @guppy.struct
    class A:
        b: array[int, 2]

    @guppy.struct
    class S:
        a: A

    @guppy
    def main() -> int:
        s0 = S(A(array(0, 0)))
        s1 = S(A(array(0, 0)))
        arr = array(s0, s1)
        arr[0].a.b[0] = 2
        return arr[0].a.b[0]

    run_int_fn(main, expected=2)


def test_subscript_assign_nested_struct4(run_int_fn):
    @guppy.struct
    class S:
        xs: array[int, 1]

    @guppy
    def main() -> int:
        arr = array(S(array(0)), S(array(1)))
        arr[0].xs = array(3)
        return arr[0].xs[0]

    run_int_fn(main, expected=3)


def test_subscript_assign_nested_struct5(run_int_fn):
    @guppy.struct
    class A:
        b: array[int, 2]

    @guppy.struct
    class S:
        a: array[A, 2]

    @guppy
    def main() -> int:
        s0 = S(array(A(array(0, 0)), A(array(0, 0))))
        s1 = S(array(A(array(0, 0)), A(array(0, 0))))
        arr = array(s0, s1)
        arr[0].a[0].b = array(42, 42)
        return arr[0].a[0].b[0]

    run_int_fn(main, expected=42)


def test_subscript_assign_unpacking(run_int_fn):
    @guppy
    def main() -> int:
        xs = array(11, 22, 33)
        xs[0], y = 44, 55
        return xs[0]

    run_int_fn(main, expected=44)


def test_subscript_subscript_assign(run_int_fn):
    @guppy
    def main() -> int:
        xs = array(0)
        ys = array(1)
        xs[0] = ys[0]
        return xs[0]

    run_int_fn(main, expected=1)


def test_subscript_assign_unpacking_tuple(run_int_fn):
    @guppy
    def main() -> int:
        xs = array(0, 0, 0)
        a, *b, xs[1] = (1, 2, 3, 4)
        return xs[1]

    run_int_fn(main, expected=4)


def test_subscript_assign_unpacking_complicated(run_int_fn):
    @guppy
    def main() -> int:
        xs = array(0, 0, 0)
        (a1, _a2), *_b, (c1, _c2) = array((0, 1), (2, 3), (4, 5), (5, 6))
        return a1 + c1

    run_int_fn(main, expected=5)


def test_subscript_assign_unpacking_range(run_int_fn):
    @guppy
    def main() -> int:
        xs = array(0, 0, 0)
        _a, *_b, xs[1] = range(10)
        return xs[1]

    run_int_fn(main, expected=9)


def test_subscript_assign_unpacking_array(run_int_fn):
    @guppy
    def main() -> int:
        xs = array(0, 0, 0)
        _a, *_b, xs[1] = array(1, 2, 3, 4)
        return xs[1]

    run_int_fn(main, expected=4)


# Verifies that array.__getitem__ works across multiple functions calls.
def test_multiple_functions(run_int_fn):
    @guppy
    def first(arr: array[int, 2]) -> int:
        return arr[0]

    @guppy
    def second(arr: array[int, 2]) -> int:
        return arr[1]

    @guppy
    def main() -> int:
        xs = array(1, 2)
        return first(xs) + second(xs)

    run_int_fn(main, expected=3)


# Verifies that the same index in a classical array can be accessed twice.
def test_multiple_classical_accesses(run_int_fn):
    @guppy
    def main() -> int:
        xs = array(1, 2)
        return xs[0] + xs[0]

    run_int_fn(main, expected=2)


def test_assign_dataflow(validate):
    """Test that dataflow analysis considers subscript assignments as uses and correctly
    wires up the Hugr.

    See https://github.com/quantinuum/guppylang/issues/844
    """

    @guppy
    def test1() -> None:
        xs = array(1, 2)
        for i in range(2):
            xs[i] = 0

    @guppy
    def test2() -> None:
        xs = array(0, 1)
        ys = array(1, 2)
        for i in range(2):
            ys[xs[i]] = 0

    test1.compile_function()
    test2.compile_function()


def test_take_put(validate):
    @guppy
    def foo(q: qubit, x: None) -> None:
        pass

    @guppy
    def main() -> int:
        qs = array(qubit() for _ in range(10))
        output("init", qs.is_borrowed(3))  # False

        # Arguments are borrowed left to right
        foo(qs[3], output("while_borrowed", qs.is_borrowed(3)))  # True
        output("after_borrowed", qs.is_borrowed(3))  # False

        # We can't put stuff when it's not borrowed
        q = qubit()
        q = qs.try_put(q, 3).unwrap_err()
        discard(q)

        # We can't take out stuff that's already borrowed
        q = qs.take(3)
        output("after_take", qs.is_borrowed(3))  # True
        qs.try_take(3).unwrap_nothing()
        measure(q)

        # But we can put something back
        qs.put(qubit(), 3)
        output("after_put", qs.is_borrowed(3))  # False
        h(qs[3])

        discard_array(qs)
        return 0

    res = main.emulator(11).coinflip_sim().run().results[0].entries
    assert res == [
        ("init", 0),
        ("while_borrowed", 1),
        ("after_borrowed", 0),
        ("after_take", 1),
        ("after_put", 0),
    ]

    validate(main.compile())


def test_take_put_affine_classical_struct(run_int_fn):
    @guppy.struct
    class S:
        x: int

    @guppy
    def main() -> int:
        xs = array(S(42))
        value = xs.take(0)
        xs.put(value, 0)
        return xs[0].x

    run_int_fn(main, expected=42)


def test_put_full_affine_classical_struct_panics():
    @guppy.struct
    class S:
        x: int

    @guppy
    def main() -> None:
        xs: array[S, 1] = array(S(42))
        xs.put(S(43), 0)

    with pytest.raises(
        EmulatorError, match="Array already contains an element at this index"
    ):
        main.emulator(n_qubits=1).run()


def test_empty_array_put(validate):
    @guppy
    def main() -> None:
        qbs = empty_array[qubit, 2]()
        output("initial_0", qbs.is_borrowed(0))
        output("initial_1", qbs.is_borrowed(1))
        qbs.put(qubit(), 0)
        output("after_0", qbs.is_borrowed(0))
        output("after_1", qbs.is_borrowed(1))
        discard_array(qbs)

    res = main.emulator(2).coinflip_sim().run().results[0].entries
    assert res == [
        ("initial_0", 1),
        ("initial_1", 1),
        ("after_0", 0),
        ("after_1", 1),
    ]
    validate(main.compile())


def test_discard_empty_array(validate):
    @guppy
    def main() -> None:
        empty_array[qubit, 2]().discard_all_taken()
        output("after_discard", 0)

    res = main.emulator(1).coinflip_sim().run().results[0].entries
    assert res == [("after_discard", 0)]
    validate(main.compile())


def test_take2(validate):
    # Tests actual panicking variants produce panics; and verifies behaviour
    # of quantum vs classical variants
    T = guppy.type_var("T", copyable=False, droppable=False)

    @guppy
    def do_take(arr: array[T, 3], idx1: int, idx2: int) -> None:
        v = arr.take(idx1)
        output("after_borrow", arr.is_borrowed(idx1))
        v2 = arr.take(idx2)  # panic if idx1 == idx2
        arr.put(v, idx1)
        arr.put(v2, idx2)
        output("after_put", arr.is_borrowed(idx2))

    @guppy
    def main(idx1: int, idx2: int, linear: bool) -> None:
        if linear:
            q_arr = array(qubit(), qubit(), qubit())
            do_take(q_arr, idx1, idx2)
            discard_array(q_arr)
        else:
            i_arr = array(1, 2, 3)
            do_take(i_arr, idx1, idx2)

    validate(main.compile_function())

    res = main.emulator(3).coinflip_sim().run(idx1=0, idx2=1, linear=True).results[0]

    assert res.entries == [("after_borrow", 1), ("after_put", 0)]
    # emulator with n_qubits=0 causes an error
    res = main.emulator(1).run(idx1=0, idx2=1, linear=False).results[0]
    # Classical things don't get borrowed
    assert res.entries == [("after_borrow", 0), ("after_put", 0)]

    with pytest.raises(EmulatorError, match="Array element is already borrowed"):
        main.emulator(3).coinflip_sim().run(idx1=0, idx2=0, linear=True)

    res = main.emulator(1).run(idx1=0, idx2=0, linear=False).results[0]
    assert res.entries == [("after_borrow", 0), ("after_put", 0)]

    # array.take compiles to a `borrow` that panics internally, before the is_borrowed.
    with pytest.raises(EmulatorError, match="Index out of bounds"):
        main.emulator(3).coinflip_sim().run(idx1=5, idx2=0, linear=True)

    # array.take compiles to a `get` returning both the array and an Option of the
    # element; the latter is then unwrapped in a Conditional, panicking with
    # "Array index out of bounds".
    # The is_borrowed is lowered into LLVM to panic with
    # "Panic (#1002): Index out of bounds".
    # The Conditional and is_borrowed are in parallel, and it happens that
    # the is_borrowed happens first, hence:
    with pytest.raises(EmulatorError, match="Index out of bounds"):
        main.emulator(3).coinflip_sim().run(idx1=5, idx2=0, linear=False)
    # If this becomes flaky, consider checking for "ndex out of bounds" :-)


def test_discard_borrowed(validate):
    @guppy
    def main() -> None:
        qubits = array(qubit(), qubit())
        output("before_take", qubits.is_borrowed(0))
        q = qubits.take(0)
        output("after_take", qubits.is_borrowed(0))
        q.discard()
        discard_array(qubits)  # Here, not all qubits in the array are taken out yet

    res = main.emulator(2).coinflip_sim().run().results[0].entries
    assert res == [
        ("before_take", 0),
        ("after_take", 1),
    ]


def test_discard_all_taken(validate):
    @guppy
    def main() -> None:
        qubits = array(qubit(), qubit())
        qubits.take(0).discard()
        qubits.take(1).discard()
        qubits.discard_all_taken()
        output("after_discard", True)

    res = main.emulator(2).coinflip_sim().run().results[0].entries
    assert res == [("after_discard", 1)]


def test_discard_all_taken_classical(validate):
    @guppy
    def main() -> None:
        arr = array(1, 2)
        arr.take(0)
        arr.take(1)
        output("is_borrowed", int(arr.is_borrowed(0)) + int(arr.is_borrowed(1)))
        arr.discard_all_taken()
        output("after_discard", 42)

    res = main.emulator(n_qubits=1).run().results[0].entries
    assert res == [("is_borrowed", 0), ("after_discard", 42)]


def test_discard_not_all_taken(validate):
    @guppy
    def main() -> None:
        qubits = array(qubit(), qubit())
        qubits.take(0).discard()
        qubits.discard_all_taken()  # Panics, since qubit 1 was not taken out

    with pytest.raises(
        EmulatorError,
        match="Array contains non-borrowed elements and cannot be discarded",
    ):
        main.emulator(2).coinflip_sim().run()


def test_discard_all_taken_affine_classical_struct():
    @guppy.struct
    class S:
        x: int

    @guppy
    def not_all_taken() -> None:
        array(S(1)).discard_all_taken()

    @guppy
    def all_taken() -> None:
        arr = array(S(1))
        arr.take(0)
        arr.discard_all_taken()
        output("after_discard", 42)

    with pytest.raises(
        EmulatorError,
        match="Array contains non-borrowed elements and cannot be discarded",
    ):
        not_all_taken.emulator(n_qubits=1).run()

    result = all_taken.emulator(n_qubits=1).run().results[0]
    assert result.entries == [("after_discard", 42)]


def test_try_discard_all_taken(validate):
    @guppy
    def main() -> None:
        qubits = array(qubit(), qubit())
        qubits.take(0).discard()
        after_op = qubits.try_discard_all_taken().unwrap_err()
        output("after_try", True)
        after_op.take(1).discard()
        after_op.try_discard_all_taken().unwrap()
        output("after_try_again", True)

    res = main.emulator(2).coinflip_sim().run().results[0].entries
    assert res == [
        ("after_try", 1),
        ("after_try_again", 1),
    ]


def test_nested_subscript_different_inner_indices(validate):
    """Smoketest for checking duplicate subscript accesses:
    Asserts that nested subscript accesses with duplicate outer subscripts
    are still allowed."""

    @guppy
    def main(
        qs: array[array[qubit, 2], 2] @ owned,
    ) -> array[array[qubit, 2], 2]:
        cx(qs[0][0], qs[0][1])
        return qs

    validate(main.compile_function())


def test_field_access_after_subscript(validate):
    """Smoketest for checking duplicate subscript accesses:
    Asserts that field accesses with duplicate subscripts
    are still allowed."""

    @guppy.struct
    class QubitPair:
        q1: qubit
        q2: qubit

    @guppy
    def main(ss: array[QubitPair, 2] @ owned) -> array[QubitPair, 2]:
        cx(ss[0].q1, ss[0].q2)
        return ss

    validate(main.compile_function())


def test_swap_borrowed(run_int_fn):
    from guppylang.std.array import array_swap

    @guppy.struct
    class MyStruct:
        i: int

    @guppy
    def main() -> int:
        arr = array(MyStruct(1), MyStruct(2), MyStruct(3))
        m = arr.take(1)
        array_swap(arr, 0, 1)
        return 0

    with pytest.raises(EmulatorError, match="Array element is already borrowed"):
        run_int_fn(main, expected=0)


# This should panic, but the borrow's are optimized away
# as effect-less. (With OptimizationLevel.Minimal, this
# happens at the beginning of QSystemPass.)
# https://github.com/Quantinuum/guppylang/issues/1747
@pytest.mark.xfail(match="DID NOT RAISE")
@pytest.mark.parametrize(
    "level", [OptimizationLevel.Minimal, OptimizationLevel.Default]
)
def test_take_panic(level: OptimizationLevel, run_int_fn):
    @guppy.struct
    class MyStruct:
        i: int

    @guppy
    def main() -> int:
        arr = array(MyStruct(1), MyStruct(2), MyStruct(3))
        arr.take(0)
        arr.take(0)  # This should panic
        return 17  # Do not use array

    with pytest.raises(EmulatorError, match="Array element is already borrowed"):
        main.with_opt_level(level).emulator(n_qubits=1).run()


def test_dynamic_index_subscript(validate):
    """Smoketest for checking duplicate subscript accesses:
    Asserts that dynamic accesses with duplicate subscripts
    are still allowed."""

    @guppy
    def main(qs: array[qubit, 10] @ owned, i: int, j: int) -> array[qubit, 10]:
        cx(qs[i], qs[j])
        return qs

    validate(main.compile_function())


def test_mixed_static_dynamic_index_subscript(validate):
    """Smoketest for checking duplicate subscript accesses:
    Asserts that mixing a static and a dynamic index is still allowed."""

    @guppy
    def main(qs: array[qubit, 10] @ owned, i: int) -> array[qubit, 10]:
        cx(qs[0], qs[i])
        return qs

    validate(main.compile_function())


# https://github.com/CQCL/hugr/issues/1826
def test_array_const(validate, run_int_fn):
    @guppy
    def main() -> int:
        bs = comptime([True, False])
        return int(bs[0])

    run_int_fn(main, expected=1)


def test_array_reverse_odd(validate, run_int_fn) -> None:
    @guppy
    def main() -> int:
        a = array(1, 2, 3)
        a.reverse_in_place()
        return a[0]

    validate(main.compile())
    run_int_fn(main, expected=3)


def test_array_reverse_even(validate, run_int_fn) -> None:
    @guppy
    def main() -> int:
        a = array(1, 2, 35, 0)
        a.reverse_in_place()
        return a[1]

    validate(main.compile())
    run_int_fn(main, expected=35)


def test_array_reverse_linear(validate) -> None:
    @guppy
    def main() -> None:
        qs = array(qubit() for _ in range(4))
        x(qs[3])
        qs.reverse_in_place()
        meas = measure_array(qs)
        output("result", meas[0].read())

    validate(main.compile())
    results = main.emulator(4).run().results[0].entries
    assert results == [("result", True)]


def test_array_constructor_coercion(validate) -> None:
    """See https://github.com/Quantinuum/guppylang/issues/2036"""

    @guppy.declare
    def foo(x: int) -> int: ...

    @guppy.declare
    def bar(x: int) -> int: ...

    @guppy.declare
    def baz(x: int) -> int: ...

    @guppy
    def main() -> tuple[array[int, 2], array[float, 5], array[Function[[int], int], 3]]:
        xs = array(1, nat(2))
        ys = array(1, 1.5, nat(2), 3.5, 4)
        fs = array(foo, bar, baz)
        return xs, ys, fs

    validate(main.compile_function())
