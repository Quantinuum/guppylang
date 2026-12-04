import re

import pytest
from hugr.ops import FuncDefn, FuncDecl
from hugr.package import Package

from guppylang import guppy
from guppylang.library import link_name
from guppylang.std.builtins import dagger
from guppylang.std.quantum import h, qubit


@pytest.fixture
def qualifier(request) -> str:
    """Provides the common qualifier for functions defined in the current test."""

    def tmp() -> None:
        pass

    return f"{tmp.__module__}.{request.node.originalname}"


def _func_names(package: Package) -> list[str]:
    hugr = package.modules[0]

    return [
        n.op.f_name for n in hugr.values() if isinstance(n.op, (FuncDefn, FuncDecl))
    ]


def _func_names_excluding_main(package: Package, qualifier: str) -> set[str]:
    func_names = set(_func_names(package))
    try:
        func_names.remove(f"{qualifier}.<locals>.main")
    except KeyError:
        raise AssertionError(
            f"Main function name `{qualifier}.<locals>.main` not found in package."
        )

    return func_names


def _func_names_excluding_main_and_withblocks(
    package: Package, qualifier: str
) -> set[str]:
    func_names = _func_names_excluding_main(package, qualifier)
    with_block_pattern = re.compile(r"__WithBlock__(?:#\d+)?")
    with_block_names = {
        name for name in func_names if with_block_pattern.fullmatch(name)
    }
    if not with_block_names:
        raise AssertionError(
            f"No WithBlock function names found for `{qualifier}.<locals>.main`."
        )
    func_names.difference_update(with_block_names)

    return func_names


def test_func_link_name_annotated():
    """Asserts that annotated function `link_name`s are passed to the HUGR nodes."""

    @guppy
    @link_name("some.qualified.name")
    def main_def() -> None:
        pass

    @guppy.declare
    @link_name("some.other.qualified.name")
    def main_dec() -> None: ...

    assert _func_names(main_def.compile()) == ["some.qualified.name"]
    assert _func_names(main_dec.compile()) == ["some.other.qualified.name"]


def test_func_link_name_inferred(qualifier):
    """Asserts that inferred function `link_name`s are passed to the HUGR nodes."""

    @guppy
    def crazy_def() -> None:
        pass

    @guppy.declare
    def crazy_dec() -> None: ...

    assert _func_names(crazy_def.compile()) == [f"{qualifier}.<locals>.crazy_def"]
    assert _func_names(crazy_dec.compile()) == [f"{qualifier}.<locals>.crazy_dec"]


def test_struct_member_link_name_annotated(qualifier):
    """Asserts that annotated function `link_name`s are passed to the HUGR nodes."""

    @guppy.struct
    class MySuperbStruct:
        @guppy
        @link_name("totally_qualified_override_name")
        def some_name_that_is_crazy(self) -> None:
            pass

        @guppy.declare
        @link_name("superbly_qualified_override_name")
        def some_other_name_that_is_crazy(self) -> None: ...

    @guppy
    def main() -> None:
        # Use so they get compiled and included in the package
        a = MySuperbStruct()
        a.some_name_that_is_crazy()
        a.some_other_name_that_is_crazy()

    assert _func_names_excluding_main(main.with_minimal_opt().compile(), qualifier) == {
        "totally_qualified_override_name",
        "superbly_qualified_override_name",
    }


def test_struct_member_link_name_inferred(qualifier):
    """Asserts that inferred function `link_name`s are passed to the HUGR nodes."""

    @guppy.struct
    class MySuperbStruct:
        @guppy
        def some_name_that_is_crazy(self) -> None:
            pass

        @guppy.declare
        def some_other_name_that_is_crazy(self) -> None: ...

    @guppy
    def main() -> None:
        # Use so they get compiled and included in the package
        a = MySuperbStruct()
        a.some_name_that_is_crazy()
        a.some_other_name_that_is_crazy()

    assert _func_names_excluding_main(main.with_minimal_opt().compile(), qualifier) == {
        f"{qualifier}.<locals>.MySuperbStruct.some_name_that_is_crazy",
        f"{qualifier}.<locals>.MySuperbStruct.some_other_name_that_is_crazy",
    }


def test_struct_unitary_member_link_name_inferred(qualifier):
    @guppy.struct(frozen=True)
    class Struct:
        @guppy.unitary
        class apply_h:
            @guppy
            def __call__(self, q: qubit) -> None:
                h(q)

            @guppy
            def daggered(self, q: qubit) -> None:
                h(q)

    @guppy
    def main(s: Struct, q1: qubit, q2: qubit) -> None:
        s.apply_h(q1)
        with dagger:
            s.apply_h(q2)

    names = _func_names_excluding_main_and_withblocks(
        main.with_minimal_opt().compile_function(), qualifier
    )
    assert {
        f"{qualifier}.<locals>.Struct.apply_h",
        f"{qualifier}.<locals>.Struct.apply_h.daggered",
    } == names


def test_struct_member_link_name_supported(qualifier):
    """Asserts that function `link_name`s of struct members that are derived through
    providing a `link_name` to the struct are correctly inferred."""

    @guppy.struct
    @link_name("my.superb.qualifier")
    class MySuperbStruct:
        @guppy
        def some_name_that_is_crazy(self) -> None:
            pass

        @guppy
        @link_name("the.override.still.works")
        def some_other_name_that_is_crazy(self) -> None:
            pass

    @guppy
    def main() -> None:
        # Use so they get compiled and included in the package
        a = MySuperbStruct()
        a.some_name_that_is_crazy()
        a.some_other_name_that_is_crazy()

    assert _func_names_excluding_main(main.with_minimal_opt().compile(), qualifier) == {
        "my.superb.qualifier.some_name_that_is_crazy",
        "the.override.still.works",
    }


def test_enum_member_link_name_annotated(qualifier):
    """Asserts that annotated function `link_name`s are passed to the HUGR nodes."""

    @guppy.enum
    class MySuperbEnum:
        Variant = {}

        @guppy
        @link_name("totally_qualified_override_name")
        def some_name_that_is_crazy(self) -> None:
            pass

        @guppy.declare
        @link_name("superbly_qualified_override_name")
        def some_other_name_that_is_crazy(self) -> None: ...

    @guppy
    def main() -> None:
        # Use so they get compiled and included in the package
        a = MySuperbEnum.Variant()
        a.some_name_that_is_crazy()
        a.some_other_name_that_is_crazy()

    assert _func_names_excluding_main(main.with_minimal_opt().compile(), qualifier) == {
        "totally_qualified_override_name",
        "superbly_qualified_override_name",
    }


def test_enum_unitary_member_link_name_inferred(qualifier):
    @guppy.enum
    class Enum:
        Variant = {}

        @guppy.unitary
        class apply_h:
            @guppy
            def __call__(self, q: qubit) -> None:
                h(q)

            @guppy
            def daggered(self, q: qubit) -> None:
                h(q)

    @guppy
    def main(e: Enum, q1: qubit, q2: qubit) -> None:
        e.apply_h(q1)
        with dagger:
            e.apply_h(q2)

    names = _func_names_excluding_main_and_withblocks(
        main.with_minimal_opt().compile_function(), qualifier
    )
    assert {
        f"{qualifier}.<locals>.Enum.apply_h",
        f"{qualifier}.<locals>.Enum.apply_h.daggered",
    } == names


def test_enum_member_link_name_inferred(qualifier):
    """Asserts that inferred function `link_name`s are passed to the HUGR nodes."""

    @guppy.enum
    class MySuperbEnum:
        Variant = {}

        @guppy
        def some_name_that_is_crazy(self) -> None:
            pass

        @guppy.declare
        def some_other_name_that_is_crazy(self) -> None: ...

    @guppy
    def main() -> None:
        # Use so they get compiled and included in the package
        a = MySuperbEnum.Variant()
        a.some_name_that_is_crazy()
        a.some_other_name_that_is_crazy()

    assert _func_names_excluding_main(main.with_minimal_opt().compile(), qualifier) == {
        f"{qualifier}.<locals>.MySuperbEnum.some_name_that_is_crazy",
        f"{qualifier}.<locals>.MySuperbEnum.some_other_name_that_is_crazy",
    }


def test_enum_member_link_name_supported(qualifier):
    """Asserts that function `link_name`s of enum members that are derived through
    providing a `link_name` to the enum are correctly inferred."""

    @guppy.enum
    @link_name("my.superb.qualifier")
    class MySuperbEnum:
        Variant = {}

        @guppy
        def some_name_that_is_crazy(self) -> None:
            pass

        @guppy
        @link_name("the.override.still.works")
        def some_other_name_that_is_crazy(self) -> None:
            pass

    @guppy
    def main() -> None:
        # Use so they get compiled and included in the package
        a = MySuperbEnum.Variant()
        a.some_name_that_is_crazy()
        a.some_other_name_that_is_crazy()

    assert _func_names_excluding_main(main.with_minimal_opt().compile(), qualifier) == {
        "my.superb.qualifier.some_name_that_is_crazy",
        "the.override.still.works",
    }


@guppy
def file_level_defn() -> None:
    pass


@guppy.declare
def file_level_decl() -> None: ...


@guppy.struct
class FileLevelStruct:
    @guppy
    def crazy_name_defn(self) -> None:
        pass

    @guppy.declare
    def crazy_name_decl(self) -> None: ...


@guppy.enum
class FileLevelEnum:
    Variant = {}

    @guppy
    def superb_name_defn(self) -> None:
        pass

    @guppy.declare
    def superb_name_decl(self) -> None: ...


def test_file_level_members(qualifier):
    """Asserts that file level function and struct member names qualify correctly."""

    @guppy
    def main() -> None:
        # Use so they get compiled and included in the package
        a = FileLevelStruct()
        a.crazy_name_defn()
        a.crazy_name_decl()
        b = FileLevelEnum.Variant()
        b.superb_name_defn()
        b.superb_name_decl()
        file_level_decl()
        file_level_defn()

    assert _func_names_excluding_main(main.with_minimal_opt().compile(), qualifier) == {
        "tests.integration.test_link_name.file_level_defn",
        "tests.integration.test_link_name.file_level_decl",
        "tests.integration.test_link_name.FileLevelStruct.crazy_name_defn",
        "tests.integration.test_link_name.FileLevelStruct.crazy_name_decl",
        "tests.integration.test_link_name.FileLevelEnum.superb_name_defn",
        "tests.integration.test_link_name.FileLevelEnum.superb_name_decl",
    }


def test_error_when_using_old_kwarg():
    """Asserts that using the old `link_name` kwarg raises a helpful error."""

    with pytest.raises(
        TypeError,
        match=re.escape(
            "`link_name` keyword argument has been removed from the `@guppy` decorator,"
            " use the `@link_name` decorator from `guppylang.library` instead."
        ),
    ):

        @guppy(link_name="some.qualified.name")
        def main() -> None:
            pass


def test_struct_staticmethod_annotated(qualifier):
    """Asserts that annotated staticmethod `link_name`s are passed to the HUGR nodes."""

    @guppy.struct
    class MySuperbStruct:
        @guppy
        @link_name("totally_qualified_override_name")
        @staticmethod
        def some_name_that_is_crazy() -> None:
            pass

        @guppy.declare
        @link_name("superbly_qualified_override_name")
        @staticmethod
        def some_other_name_that_is_crazy() -> None: ...

    @guppy
    def main() -> None:
        # Use so they get compiled and included in the package
        MySuperbStruct.some_name_that_is_crazy()
        MySuperbStruct.some_other_name_that_is_crazy()

    assert _func_names_excluding_main(main.with_minimal_opt().compile(), qualifier) == {
        "totally_qualified_override_name",
        "superbly_qualified_override_name",
    }


def test_comptime_qualified_name(qualifier):
    @guppy.comptime
    def function() -> None:
        pass

    names = _func_names(function.with_minimal_opt().compile())
    assert f"{qualifier}.<locals>.function" in names


def test_comptime_generic_names_are_distinct(qualifier):
    @guppy.comptime
    def identity[T](value: T) -> T:
        return value

    @guppy
    def main() -> None:
        _ = identity(1)
        _ = identity(True)

    names = _func_names(main.with_minimal_opt().compile())
    prefix = f"{qualifier}.<locals>.identity"
    assert f"{prefix}$int" in names
    assert f"{prefix}$bool" in names


def test_comptime_constant_names(qualifier):
    from guppylang.std.array import array

    n = guppy.nat_var("n")

    @guppy.comptime
    def values() -> array[int, n]:
        return list(range(n))

    @guppy
    def main() -> None:
        _ = values[2]()
        _ = values[3]()

    names = _func_names(main.with_minimal_opt().compile())
    prefix = f"{qualifier}.<locals>.values"
    assert f"{prefix}$2" in names
    assert f"{prefix}$3" in names


def test_comptime_same_name_different_scopes(qualifier):
    def first_scope():
        @guppy.comptime
        def same_name() -> int:
            return 1

        return same_name

    def second_scope():
        @guppy.comptime
        def same_name() -> int:
            return 2

        return same_name

    first = first_scope()
    second = second_scope()

    @guppy
    def main() -> int:
        return first() + second()

    names = _func_names(main.with_minimal_opt().compile())
    prefix = f"{qualifier}.<locals>"
    assert f"{prefix}.first_scope.<locals>.same_name" in names
    assert f"{prefix}.second_scope.<locals>.same_name" in names


def test_comptime_respects_user_link_name(qualifier):
    """Regression test for https://github.com/Quantinuum/guppylang/issues/2578."""
    from guppylang.std.array import array

    n = guppy.nat_var("n")

    @guppy.comptime
    @link_name("totally_qualified_override_name")
    def values() -> array[int, n]:
        return list(range(n))

    @guppy
    def main() -> None:
        _ = values[2]()
        _ = values[3]()

    names = _func_names(main.with_minimal_opt().compile())
    prefix = "totally_qualified_override_name"
    assert f"{prefix}$2" in names
    assert f"{prefix}$3" in names


def test_nested_names_are_unique_and_stable(qualifier):
    from collections.abc import Callable

    @guppy
    def invoke[F: Callable[[], int]](f: F) -> int:
        return f()

    @guppy
    @link_name("explicit")
    def explicit() -> int:
        return 3

    @guppy
    def main() -> int:
        result = explicit()

        def step() -> int:
            return 1

        first = step

        def step() -> int:
            return 2

        return invoke(first) + invoke(step) + result

    package = main.with_minimal_opt().compile()
    assert sorted(_func_names(package)) == sorted(
        [
            f"{qualifier}.<locals>.main",
            f"{qualifier}.<locals>.invoke$def step() -> int",
            f"{qualifier}.<locals>.invoke$def step() -> int#1",
            "step",
            "step#1",
            "explicit",
        ]
    )
    # Check that recompilation produces the same HUGR, including function names,
    # even after compiling a function that was already compiled.
    explicit.compile_function()
    assert (
        main.with_minimal_opt().compile().modules[0].to_str()
        == package.modules[0].to_str()
    )


@pytest.mark.parametrize("decorator", [guppy, guppy.comptime])
def test_specialized_explicit_link_names_are_unique(decorator):
    from collections.abc import Callable

    def make_callback(value: int):
        @guppy.comptime
        def callback() -> int:
            return value

        return callback

    first = make_callback(1)
    second = make_callback(2)

    @decorator
    @link_name("invoke")
    def invoke[F: Callable[[], int]](f: F) -> int:
        return 0

    @guppy
    def main() -> int:
        return invoke(first) + invoke(second)

    names = [
        name
        for name in _func_names(main.with_minimal_opt().compile())
        if name.startswith("invoke$")
    ]
    assert sorted(names) == [
        "invoke$def callback() -> int",
        "invoke$def callback() -> int#1",
    ]


@pytest.mark.parametrize("import_method", ["pytket", "load_pytket"])
def test_pytket_circuit_names_are_unique(import_method, validate):
    from pytket import Circuit

    first_circuit = Circuit(1, name="my_name").H(0)
    second_circuit = Circuit(1, name="my_name").X(0)

    if import_method == "pytket":

        @guppy.pytket(first_circuit)
        def first(q: qubit) -> None: ...

        @guppy.pytket(second_circuit)
        def second(q: qubit) -> None: ...

    else:
        first = guppy.load_pytket("first", first_circuit, use_arrays=False)
        second = guppy.load_pytket("second", second_circuit, use_arrays=False)

    @guppy
    def main(q: qubit) -> None:
        first(q)
        second(q)

    package = main.with_minimal_opt().compile_function()
    names = _func_names(package)
    assert "my_name" in names
    assert "my_name#1" in names
    assert len(names) == len(set(names))
    validate(package)
