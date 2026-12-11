import inspect
from dataclasses import replace

from guppylang_internals.checker.errors.type_errors import _render_type_pair
from guppylang_internals.definition.common import DefId
from guppylang_internals.engine import DEF_STORE
from guppylang_internals.tys.builtin import array_type_def, bool_type
from guppylang_internals.tys.param import ConstParam, TypeParam
from guppylang_internals.tys.printing import TypePrinter
from guppylang_internals.tys.ty import (
    ExistentialTypeVar,
    FuncInput,
    FunctionType,
    InputFlags,
    NumericType,
    OpaqueType,
    TupleType,
)


def test_generic_function_type():
    ty_param = TypeParam(0, "T", must_be_copyable=False, must_be_droppable=False)
    len_param = ConstParam(1, "n", NumericType(NumericType.Kind.Nat))
    array_ty = OpaqueType([ty_param.to_bound(0), len_param.to_bound(1)], array_type_def)
    ty = FunctionType(
        params=[ty_param, len_param],
        inputs=[FuncInput(array_ty, InputFlags.Inout)],
        output=ty_param.to_bound(0).ty,
    )
    assert str(ty) == "forall T, n: nat. array[T, n] -> T"


def test_comptime_function_type():
    ty_param = TypeParam(0, "T", must_be_copyable=False, must_be_droppable=False)
    ty = FunctionType(
        inputs=[FuncInput(NumericType(NumericType.Kind.Nat), InputFlags.Comptime)],
        output=ty_param.to_bound(0).ty,
        params=[ty_param],
    )
    assert str(ty) == "forall T. nat @comptime -> T"


def test_builtin_and_existential_types_do_not_trigger_qualification():
    first = ExistentialTypeVar.fresh("T", copyable=False, droppable=False)
    second = ExistentialTypeVar.fresh("T", copyable=False, droppable=False)

    assert _render_type_pair(bool_type(), bool_type()) == ("bool", "bool")
    assert _render_type_pair(first, second) == ("?T", "?T")


def test_type_printer_records_definition_ids_per_name():
    first_def = replace(array_type_def, id=DefId.fresh(), name="Shared", params=[])
    second_def = replace(array_type_def, id=DefId.fresh(), name="Shared", params=[])
    printer = TypePrinter()

    assert (
        printer.visit(
            TupleType([OpaqueType([], first_def), OpaqueType([], second_def)])
        )
        == "(Shared, Shared)"
    )
    assert printer.def_ids == {"Shared": {first_def.id, second_def.id}}


def test_render_type_pair_stays_plain_when_modules_cannot_disambiguate(monkeypatch):
    first_def = replace(array_type_def, id=DefId.fresh(), name="Shared", params=[])
    second_def = replace(array_type_def, id=DefId.fresh(), name="Shared", params=[])
    frame = inspect.currentframe()
    assert frame is not None
    monkeypatch.setitem(DEF_STORE.frames, first_def.id, frame)
    monkeypatch.setitem(DEF_STORE.frames, second_def.id, frame)

    assert _render_type_pair(OpaqueType([], first_def), OpaqueType([], second_def)) == (
        "Shared",
        "Shared",
    )
