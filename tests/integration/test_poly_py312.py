"""Tests Python 3.12 style generic syntax."""

from guppylang import array, qubit
from guppylang.decorator import guppy
from guppylang.std.builtins import Controllable, Daggerable, Unitary
from guppylang.std.lang import Copy, Drop, Function, owned, comptime
from guppylang.std.num import nat
from guppylang.std.option import Option, nothing
from guppylang.std.quantum import discard, discard_array, h


def test_function(validate):
    @guppy
    def foo[S, T](x: S @ owned, y: T @ owned) -> tuple[T, S]:
        return y, x

    # We can't compile foo on its own, but we can check it
    foo.check()

    @guppy
    def main() -> None:
        foo(1, 2)
        foo(True, False)

    validate(main.compile_function())


def test_struct(validate):
    @guppy.struct
    class MyStruct[S, T]:
        x: S
        y: T

    @guppy
    def main(s: MyStruct[int, float]) -> float:
        return s.x + s.y

    validate(main.compile_function())


def test_enum(validate):
    @guppy.enum
    class MyEnum[S, T]:
        VariantA = {"x": S}
        VariantB = {"x": S, "y": T}

    @guppy
    def main() -> None:
        MyEnum.VariantA[int, float](1)
        MyEnum.VariantB[int, float](2, 3.0)

    validate(main.compile_function())


def test_inner_frame(validate):
    """See https://github.com/quantinuum/guppylang/issues/1116"""

    def make():
        @guppy.struct
        class MyStruct[T]:
            @guppy
            def foo(self: "MyStruct[int]") -> None:
                pass

        @guppy.enum
        class MyEnum[T]:
            VariantA = {}

            @guppy
            def method(self: "MyEnum[int]") -> None:
                pass

        @guppy
        def main() -> None:
            MyStruct[int]().foo()
            MyEnum.VariantA[int]().method()

        return main

    validate(make().compile_function())


def test_copy_bound(validate):

    @guppy.struct
    class MyStruct[T: Copy]:
        x: T

    @guppy.enum
    class MyEnum[T: Copy]:
        VariantA = {"x": T}

    @guppy
    def foo_enum[T: Copy](e1: MyEnum[T]) -> tuple[MyEnum[T], MyEnum[T]]:
        return e1, e1

    @guppy
    def foo_struct[T: Copy](s: MyStruct[T]) -> tuple[T, T]:
        return s.x, s.x

    # We can't compile the functions on their own, but we can check them
    foo_enum.check()
    foo_struct.check()

    @guppy
    def main() -> None:
        foo_struct(MyStruct(42))
        foo_struct(MyStruct(False))
        foo_enum(MyEnum.VariantA[int](42))
        foo_enum(MyEnum.VariantA[bool](False))

    validate(main.compile_function())


def test_drop_bound(validate):
    @guppy.struct
    class MyStruct[T: Drop]:
        x: T

    @guppy.enum
    class MyEnum[T: Drop]:
        VariantA = {"x": T}

    @guppy
    def helper[T: Drop](s: MyStruct[T] @ owned, e: MyEnum[T] @ owned) -> None:
        pass

    # We can't compile helper on its own, but we can check it
    helper.check()

    @guppy
    def main(
        s: MyStruct[array[int, 5]] @ owned, e: MyEnum[array[int, 5]] @ owned
    ) -> None:
        helper(s, e)

    helper.check()
    validate(main.compile_function())


def test_copy_and_drop_bound(validate):
    @guppy.struct
    class MyStruct[T: (Copy, Drop)]:
        x: T

    @guppy.enum
    class MyEnum[T: (Copy, Drop)]:
        VariantA = {"x": T}

    @guppy
    def foo[T: (Copy, Drop)](
        s1: MyStruct[T], s2: MyStruct[T], e1: MyEnum[T], e2: MyEnum[T]
    ) -> tuple[T, T, MyEnum[T], MyEnum[T]]:
        return s1.x, s1.x, e1, e1

    # We can't compile foo on its own, but we can check it
    foo.check()

    @guppy
    def main() -> None:
        foo(
            MyStruct(42),
            MyStruct(43),
            MyEnum.VariantA[int](42),
            MyEnum.VariantA[int](43),
        )
        foo(
            MyStruct(False),
            MyStruct(True),
            MyEnum.VariantA[bool](False),
            MyEnum.VariantA[bool](True),
        )

    validate(main.compile_function())


def test_const_param(validate):
    @guppy.struct
    class MyStruct[T, n: nat]:
        xs: array[T, n]

    @guppy.enum
    class MyEnum[T, n: nat]:
        VariantA = {"xs": array[T, n]}
        VariantB = {}

    @guppy
    def foo[T, n: nat](xs: array[T, n], s: MyStruct[T, n], e: MyEnum[T, n]) -> nat:
        return n

    # We can't compile foo on its own, but we can check it
    foo.check()

    @guppy
    def main() -> None:
        foo(array(1, 2, 3), MyStruct(array(4, 5, 6)), MyEnum.VariantA(array(7, 8, 9)))
        foo[float, 0](array(), MyStruct(array()), MyEnum.VariantB[float, 0]())

    validate(main.compile_function())


def test_mixed_legacy_params(validate):
    T = guppy.type_var("T", copyable=False, droppable=False)

    @guppy
    def foo[S](x: S @ owned, y: T @ owned) -> tuple[T, S]:
        return y, x

    # We can't compile foo on its own, but we can check it
    foo.check()

    @guppy
    def main() -> tuple[qubit, qubit]:
        foo(1, 2)
        return foo(qubit(), qubit())

    validate(main.compile_function())


def test_reference_inside(validate):
    @guppy
    def helper[T: Drop]() -> None:
        x: Option[T] = nothing()
        nothing[T]()

    # We can't compile helper on its own, but we can check it
    helper.check()

    # Just check we can instantiate a Drop type-parameter with a classical type.
    @guppy
    def main() -> None:
        helper[int]()

    validate(main.compile_function())


def test_dependent_function(validate):
    @guppy
    def foo[T: (Copy, Drop), x: T]() -> T:
        return x

    # We can't compile foo on its own, but we can check it
    foo.check()

    @guppy
    def main() -> float:
        return foo[nat, 42]() + foo[float, 1.5]()

    validate(main.compile_function())


@guppy.struct
class Phantom[T: (Copy, Drop), x: T]:
    """Dummy struct with dependent parameters."""

    @guppy
    def get[T: (Copy, Drop), x: T](self: "Phantom[T, x]") -> T:
        return x


def test_dependent_struct(run_float_fn_approx):
    @guppy
    def make_phantom[T: (Copy, Drop)](x: T @ comptime) -> "Phantom[T, x]":  # noqa: F821
        return Phantom()

    @guppy
    def foo(x: Phantom[bool, True]) -> float:
        return 0.0 if x.get() else make_phantom(42).get() + make_phantom(1.5).get()

    # We can't compile foo on its own, but we can check it
    foo.check()

    @guppy
    def main() -> float:
        return foo(Phantom())

    run_float_fn_approx(main, 0)


def test_dependent_comptime(validate):
    T = guppy.type_var("T", copyable=True, droppable=True)

    @guppy
    def foo(x: T @ comptime, y: "Phantom[T, x]") -> T:  # noqa: F821
        return y.get()

    # We can't compile foo on its own, but we can check it
    foo.check()

    @guppy
    def main() -> int:
        return foo(42, Phantom())

    validate(main.compile_function())


def test_multi_dependent():
    @guppy
    def foo[
        T: (Copy, Drop),
        x: T,
        y: Phantom[T, x],
        z: Phantom[Phantom[T, x], y],
    ]() -> tuple[T, T, T]:
        return x, y.get(), z.get().get()

    # We can't define a main that calls `foo` since we don't have comptime constructors
    # for structs yet. We can't even check that `foo` type checks


def test_generic_tuple_chain(validate):
    T = guppy.type_var("T", copyable=True, droppable=True)

    @guppy
    def bar(t: tuple[T, T] @ comptime, p: "Phantom[tuple[T, T], t]") -> T:  # noqa: F821
        return p.get()[0]

    @guppy
    def foo(a: tuple[T, T] @ comptime) -> T:
        return bar(a, Phantom())

    # We can't compile foo on its own, but we can check it
    foo.check()

    @guppy
    def main() -> int:
        return foo(comptime((1, 2)))

    validate(main.compile_function())


def test_unitary(validate):
    @guppy.unitary
    class MyGate:
        @guppy
        def __call__[n: nat](qs: array[qubit, n]) -> None:
            pass

        @guppy
        def controlled[n: nat, m: nat](
            qs: array[qubit, n], controls: array[qubit, m]
        ) -> None:
            pass

    @guppy
    def main() -> None:
        qs = array(qubit(), qubit())
        MyGate(qs)
        discard_array(qs)

    validate(main.compile())


def test_unitary_generic(validate):
    @guppy.unitary
    class MyGate[n: nat]:
        @guppy
        def __call__(qs: array[qubit, n]) -> None:
            pass

        @guppy
        def controlled[m: nat](qs: array[qubit, n], controls: array[qubit, m]) -> None:
            pass

    @guppy
    def main() -> None:
        qs = array(qubit(), qubit())
        MyGate[2](qs)
        discard_array(qs)

    validate(main.compile())


def test_unitary_with_unitary_parameters(validate):
    @guppy.unitary
    class custom_dagger:
        @guppy
        def __call__(q: qubit) -> None:
            pass

        @guppy
        def daggered(q: qubit) -> None:
            pass

    @guppy.unitary
    class custom_control:
        @guppy
        def __call__(q: qubit) -> None:
            pass

        @guppy
        def controlled[n: nat](q: qubit, _controls: array[qubit, n]) -> None:
            pass

    @guppy.unitary
    class custom_unitary:
        @guppy
        def __call__(q: qubit) -> None:
            pass

        @guppy
        def daggered(q: qubit) -> None:
            pass

        @guppy
        def controlled[n: nat](q: qubit, _controls: array[qubit, n]) -> None:
            pass

        @guppy
        def ctrl_daggered[n: nat](q: qubit, _controls: array[qubit, n]) -> None:
            pass

    @guppy(daggerable=True)
    def apply_dagger[F: Daggerable[[qubit], None]](f: F, q: qubit) -> None:
        f(q)

    @guppy(controllable=True)
    def apply_control[F: Controllable[[qubit], None]](f: F, q: qubit) -> None:
        f(q)

    @guppy(unitary=True)
    def apply_unitary[F: Unitary[[qubit], None]](f: F, q: qubit) -> None:
        f(q)

    @guppy(unitary=True)
    def apply_daggerable_and_controllable[
        F: (Daggerable[[qubit], None], Controllable[[qubit], None])
    ](f: F, q: qubit) -> None:
        f(q)

    # Same as above but with the order reversed
    @guppy(unitary=True)
    def apply_controllable_and_daggerable[
        F: (Controllable[[qubit], None], Daggerable[[qubit], None])
    ](f: F, q: qubit) -> None:
        f(q)

    @guppy
    def main(q: qubit) -> None:
        apply_dagger(custom_dagger, q)
        apply_control(custom_control, q)
        apply_unitary(custom_unitary, q)
        apply_dagger(h, q)
        apply_unitary(h, q)
        apply_daggerable_and_controllable(custom_unitary, q)
        apply_controllable_and_daggerable(custom_unitary, q)
        apply_daggerable_and_controllable(h, q)
        apply_controllable_and_daggerable(h, q)

    # Checking that the hugr is valid before and after modifier+optimization passes
    validate(main.with_minimal_opt().compile_function())
    validate(main.compile_function())


def test_combined_modifier_bounds_return(validate):
    @guppy(unitary=True)
    def apply[F: (Daggerable[[qubit], None], Controllable[[qubit], None])](
        f: F, q: qubit
    ) -> None:
        return f(q)

    @guppy
    def main(q: qubit) -> None:
        apply(h, q)

    validate(main.compile_function())


def test_combined_modifier_bounds_with_const_param():
    @guppy(unitary=True)
    def apply[
        n: nat,
        F: (
            Daggerable[[array[qubit, n]], None],
            Controllable[[array[qubit, n]], None],
        ),
    ](f: F, qs: array[qubit, n]) -> None:
        return f(qs)

    apply.check()


def test_struct_unused_param(validate):
    """See https://github.com/Quantinuum/guppylang/issues/2047"""

    @guppy.struct(frozen=True)
    class MyStruct[T]:
        """A struct that is generic over a type this isn't used in a field."""

    @guppy
    def main() -> None:
        s = MyStruct[qubit]()
        # We're allowed to copy `s` since it actually doesn't contain a qubit
        s1, s2 = s, s
        # We're also allowed to drop all of them

    validate(main.compile_function())


def test_generic_borrowed_callback(run_int_fn):
    """A function taking an `int` by value can be passed where a generic function type
    borrows its argument.

    The argument of `Function[[T], bool]` is borrowed since `T` might not be copyable,
    and it stays borrowed for `T := int`.
    """

    @guppy
    def apply[T](value: T, predicate: Function[[T], bool]) -> bool:
        return predicate(value)

    @guppy
    def invoke[T](
        value: T,
        predicate: Function[[T], bool],
        caller: Function[[T, Function[[T], bool]], bool],
    ) -> bool:
        return caller(value, predicate)

    @guppy
    def positive(value: int) -> bool:
        return value > 0

    @guppy
    def borrow_qubit(q: qubit) -> bool:
        h(q)
        return True

    @guppy.comptime
    def traced(value: int) -> bool:
        return apply(value, positive)

    @guppy
    def main() -> int:
        q = qubit()
        # `positive` takes its `int` by value, so it needs an adapter ...
        a = apply(1, positive)
        # ... also if `T` is given explicitly ...
        b = apply[int](1, positive)
        # ... and inside a comptime function
        c = traced(1)
        # `borrow_qubit` already borrows its argument, so it is passed as is
        d = apply(q, borrow_qubit)
        # The same goes for `apply[int]`, whose type borrows exactly like `caller`
        e = invoke(1, positive, apply[int])
        discard(q)
        return int(a and b and c and d and e)

    run_int_fn(main, expected=1, num_qubits=1)


def test_generic_owned_callback(validate):
    """Functions that take ownership of their argument need no adapter.

    Owned arguments are never borrowed, so `consume_qubit` already has the type that
    `apply` expects for `T := qubit`.
    """

    @guppy
    def apply[T](value: T @ owned, consume: Function[[T @ owned], bool]) -> bool:
        return consume(value)

    @guppy
    def consume_qubit(value: qubit @ owned) -> bool:
        discard(value)
        return True

    @guppy
    def main(q: qubit @ owned) -> bool:
        return apply(q, consume_qubit)

    validate(main.compile_function())


def test_adapt_named_functions(run_int_fn):
    """Functions are adapted in all the places where they can be referred to by name:
    struct constructors, field assignments, local variables, and tuple literals."""

    @guppy.struct
    class Box[T]:
        f: Function[[T], int]

    @guppy
    def call_both[T](x: T, fs: tuple[Function[[T], int], Function[[T], int]]) -> int:
        f, g = fs
        return f(x) + g(x)

    @guppy
    def inc(x: int) -> int:
        return x + 1

    @guppy
    def double(x: int) -> int:
        return 2 * x

    @guppy
    def main() -> int:
        # Struct constructor: inc(1) == 2
        b = Box(inc)
        x = b.f(1)
        # Field assignment: double(3) == 6
        b.f = double
        y = b.f(3)
        # Local variable and tuple literal: inc(1) + double(1) == 4
        f = inc
        z = call_both(1, (f, double))
        return 100 * x + 10 * y + z

    run_int_fn(main, expected=264)
