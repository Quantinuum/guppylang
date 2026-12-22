from typing import Generic

from guppylang import comptime, qubit, array
from guppylang.decorator import guppy
from guppylang.std.builtins import control, dagger, nat, Function
from guppylang.std.quantum import discard_array, h

from tests.integration.modules import struct_scope_defs


def test_basic_defs(validate):
    @guppy.struct
    class EmptyStruct:
        pass

    @guppy.struct
    class OneMemberStruct:
        x: int

    @guppy.struct
    class TwoMemberStruct:
        x: tuple[bool, int]
        y: float

    @guppy.struct
    class DocstringStruct:
        """This is struct with a docstring!"""

        x: int

    @guppy
    def main(
        a: EmptyStruct, b: OneMemberStruct, c: TwoMemberStruct, d: DocstringStruct
    ) -> None:
        EmptyStruct()
        OneMemberStruct(42)
        TwoMemberStruct((True, 0), 1.0)
        DocstringStruct(-1)

    validate(main.compile_function())


def test_backward_ref(validate):
    @guppy.struct(frozen=True)
    class StructA:
        x: int

    @guppy.struct(frozen=True)
    class StructB:
        y: StructA

    @guppy
    def main(a: StructA, b: StructB) -> None:
        StructB(a)

    validate(main.compile_function())


def test_forward_ref(validate):
    @guppy.struct(frozen=True)
    class StructA:
        x: "StructB"

    @guppy.struct(frozen=True)
    class StructB:
        y: int

    @guppy
    def main(a: StructA, b: StructB) -> None:
        StructA(b)

    validate(main.compile_function())


def test_imported_struct_dependency_uses_defining_scope(validate):
    @guppy.struct
    class B:
        a: struct_scope_defs.A

    @guppy
    def main() -> B:
        return B(struct_scope_defs.A(struct_scope_defs.B(0)))

    validate(main.compile_function())


def test_generic(validate, use_experimental_features):
    S = guppy.type_var("S")
    T = guppy.type_var("T")

    @guppy.struct(frozen=True)
    class StructA(Generic[T]):
        x: tuple[int, T]

    @guppy.struct(frozen=True)
    class StructC:
        a: StructA[int]
        b: StructA[list[bool]]
        c: "StructB[float, StructB[bool, int]]"

    @guppy.struct(frozen=True)
    class StructB(Generic[S, T]):
        x: S
        y: StructA[T]

    @guppy
    def main(a: StructA[StructA[float]], b: StructB[bool, int], c: StructC) -> None:
        x = StructA((0, False))
        y = StructA((0, -5))
        StructA((0, x))
        StructB(x, a)
        StructC(y, StructA((0, [])), StructB(42.0, StructA((4, b))))

    validate(main.compile_function())


def test_methods(validate):
    @guppy.struct
    class StructA:
        x: int

        @guppy
        def foo(self: "StructA", y: int) -> int:
            return 2 * self.x + y

    @guppy.struct
    class StructB:
        x: int
        y: float

        @guppy
        def bar(self: "StructB", a: StructA) -> float:
            return a.foo(self.x) + self.y

    @guppy
    def main(a: StructA, b: StructB) -> tuple[int, float]:
        return a.foo(1), b.bar(a)

    validate(main.compile_function())


def test_unitary_method_nested_generics_in_struct(validate):
    """Test that unitary methods nested in structs can specify additional generic
    parameters that are merged with the struct parameters
    """

    T = guppy.type_var("T")

    @guppy.struct(frozen=True)
    class Gates[T]:
        x: T

        @guppy.unitary
        class apply_h[n: nat]:
            @guppy
            def __call__(self: "Gates[T]", qs: array[qubit, n]) -> None:
                apply_gate(qs[0])

            @guppy
            def daggered(self: "Gates[T]", qs: array[qubit, n]) -> None:
                apply_gate(qs[0])

            @guppy
            def controlled[c: nat](
                self: "Gates[T]", qs: array[qubit, n], controls: array[qubit, c]
            ) -> None:
                apply_gate(qs[0])

            @guppy
            def ctrl_daggered[c: nat](
                self: "Gates[T]", qs: array[qubit, n], controls: array[qubit, c]
            ) -> None:
                apply_gate(qs[0])

    @guppy
    def apply_gate(q: qubit) -> None:
        h(q)

    @guppy
    def main(s: Gates[int], ctrl: qubit, qs: array[qubit, 2]) -> None:
        with dagger:
            s.apply_h(qs)
        with control(ctrl):
            s.apply_h(qs)
        with dagger, control(ctrl):
            s.apply_h(qs)

    validate(main.compile_function())


def test_control_classical_struct_with_unused_quantum_type_arg(validate):
    T = guppy.type_var("T", copyable=False, droppable=False)

    @guppy.struct
    class Classical(Generic[T]):
        value: int

    @guppy
    # Even though T is qubit, it's unused in the struct. Thus the struct is fully
    # classical making the function fully classical. Thus we do not need it to be
    # declared as `controllable`.
    def use(s: Classical[qubit]) -> None:

        s.value += 1

    @guppy
    def main(c: qubit, s: Classical[qubit]) -> None:
        with control(c):
            use(s)

    validate(main.compile_function())


def test_control_nested_quantum_struct(validate):
    T = guppy.type_var("T", copyable=False, droppable=False)

    @guppy.struct
    class Inner(Generic[T]):
        value: T

    @guppy.struct
    class Outer:
        inner: Inner[qubit]

    @guppy(controllable=True)
    # Here Outer contains inside Inner a qubit type. Thus the function is quantum and
    # we need the controllable flag.
    def use(s: Outer) -> None:
        h(s.inner.value)

    @guppy
    def main(c: qubit, s: Outer) -> None:
        with control(c):
            use(s)

    validate(main.compile_function())


def test_method_call_on_param_shadowing_struct_name(validate):
    """Regression test: a local parameter that shadows the name of an unrelated global
    struct must still resolve to the local instance, not be misdiagnosed as an instance
    method being called on the (unrelated, same-named) struct class.
    """

    @guppy.struct
    class StructA:
        x: int

        @guppy
        def foo(self: "StructA") -> int:
            return self.x

    @guppy.struct
    class StructB:
        y: int

        @guppy
        def foo(self: "StructB") -> int:
            return self.y

    @guppy
    def main(StructA: StructB) -> int:
        return StructA.foo()

    validate(main.compile_function())


def test_higher_order(validate):
    T = guppy.type_var("T")

    @guppy.struct
    class Struct(Generic[T]):
        x: T

    @guppy
    def factory(mk_struct: "Function[[int], Struct[int]]", x: int) -> Struct[int]:
        return mk_struct(x)

    @guppy
    def main() -> None:
        factory(Struct, 42)

    validate(main.compile_function())


def test_wiring(validate):
    @guppy.struct
    class MyStruct:
        x: int

    @guppy
    def foo() -> MyStruct:
        s = 0
        # This tests that reassigning `s` invalidates the old `s = 0` wire when
        # compiling to Hugr.
        s = MyStruct(42)
        return s

    validate(foo.compile_function())


def test_field_access_and_drop(validate):
    @guppy.struct
    class MyStruct:
        x: int
        y: float
        z: tuple[int, int]

    @guppy
    def foo() -> float:
        # Access a field of an unnamed struct,
        # dropping all the other fields
        return MyStruct(42, 3.14, (1, 2)).y

    validate(foo.compile_function())


def test_redefine(validate):
    """See https://github.com/quantinuum/guppylang/issues/1107"""

    @guppy.struct
    class MyStruct:
        x: int

    @guppy.struct
    class MyStruct:  # noqa: F811
        pass

    @guppy
    def foo() -> MyStruct:
        return MyStruct()

    validate(foo.compile_function())


def test_comptime_attribute_access(validate):
    """Tests that comptime expressions struct definitions can access attributes of local
    variables. Regression test for https://github.com/Quantinuum/guppylang/issues/1816.
    """

    class Config:
        x: int

        def __init__(self, x: int):
            self.x = x

    config = Config(x=5)

    @guppy.struct
    class Struct:
        qs: array[qubit, comptime(config.x)]

    @guppy
    def main() -> None:
        s = Struct(array(qubit() for _ in range(comptime(config.x))))
        discard_array(s.qs)

    validate(main.compile_function())


def test_generic_function_type_field(validate) -> None:
    @guppy.struct
    class Test[T]:
        f: Function[[T], None]

        @guppy
        def call(self, t: T) -> None:
            self.f(t)

    @guppy
    def demo(a: int) -> None:
        pass

    @guppy
    def main() -> None:
        s = Test(demo)
        s.call(2)

    validate(main.compile())
