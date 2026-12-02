"""Support for runtime arguments to emulator entrypoint functions."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import numpy as np
import numpy.typing as npt
import tket_exts
from guppylang_internals.compiler.builder import FunctionBuilder, OpWithEffects
from guppylang_internals.std._internal.compiler.array import (
    standard_array_type,
    std_array_to_array,
)
from guppylang_internals.tys.builtin import (
    get_array_length,
    get_element_type,
    is_array_type,
    is_bool_type,
)
from guppylang_internals.tys.const import ConstValue
from guppylang_internals.tys.ty import NumericType
from hugr import Wire, ops
from hugr import tys as ht
from hugr.build.function import Function
from hugr.std.collections.borrow_array import EXTENSION as BORROW_ARRAY_EXT

if TYPE_CHECKING:
    from collections.abc import Mapping

    from guppylang_internals.tys import Effect
    from guppylang_internals.tys.ty import Type
    from hugr.hugr import Hugr
    from hugr.package import Package

#: Python value types accepted as entrypoint arguments.
#: NumPy scalars, sequences and one-dimensional NumPy arrays are converted to
#: Python scalars and lists before being passed to the Selene argument provider.
ArgValue = (
    int
    | float
    | bool
    | np.integer[Any]
    | np.floating[Any]
    | np.bool_
    | Sequence[int | np.integer[Any]]
    | Sequence[float | np.integer[Any] | np.floating[Any]]
    | Sequence[bool | np.bool_]
    | npt.NDArray[np.integer[Any] | np.floating[Any] | np.bool_]
)


@dataclass(frozen=True)
class EntrypointArgSpec:
    """A single runtime argument expected by a wrapped entrypoint."""

    name: str
    ty: Type


class EntrypointArgValueError(ValueError):
    """Raised when runtime argument values don't match the entrypoint signature."""


def _is_supported_scalar(ty: Type) -> bool:
    if is_bool_type(ty):
        return True
    if isinstance(ty, NumericType):
        return ty.kind in (NumericType.Kind.Int, NumericType.Kind.Float)
    return False


def _is_supported_arg_type(ty: Type) -> bool:
    if _is_supported_scalar(ty):
        return True
    if is_array_type(ty):
        return _is_supported_scalar(get_element_type(ty))
    return False


def unsupported_arg_reason(ty: Type) -> str | None:
    """Return ``None`` if ``ty`` is a supported argument type, otherwise a
    human-readable explanation of why it is not."""
    # Keep in sync with `ArgValue`.
    supported_types_msg = (
        "`bool`, `int`, `float`, and (one-dimensional) arrays of those"
    )
    if _is_supported_arg_type(ty):
        return None
    if isinstance(ty, NumericType) and ty.kind is NumericType.Kind.Nat:
        return (
            "Unsigned `nat` arguments are not supported as entrypoint arguments. "
            "Use a signed `int` argument and convert in your program if needed."
        )
    if is_array_type(ty):
        elem = get_element_type(ty)
        if is_array_type(elem):
            return "Nested arrays are not supported as entrypoint arguments."
        if isinstance(elem, NumericType) and elem.kind is NumericType.Kind.Nat:
            return (
                "Arrays of unsigned `nat` are not supported as entrypoint arguments. "
                "Use a signed `int` element and convert in your program if needed."
            )
        return (
            f"Arrays of `{elem}` are not supported as entrypoint arguments. "
            f"Supported element types are {supported_types_msg}."
        )
    return (
        f"Type `{ty}` is not supported as an entrypoint argument. "
        f"Supported types are {supported_types_msg}."
    )


def _array_length(ty: Type) -> int | None:
    """Return the (concrete) length of an array type, or ``None`` if unknown."""
    length = get_array_length(ty)
    if isinstance(length, ConstValue) and isinstance(length.value, int):
        return length.value
    return None


_ProviderScalar = int | float | bool
_ProviderValue = _ProviderScalar | list[_ProviderScalar]


def _scalar_type(ty: Type) -> str:
    if is_bool_type(ty):
        return "bool"
    if isinstance(ty, NumericType):
        if ty.kind is NumericType.Kind.Int:
            return "int"
        if ty.kind is NumericType.Kind.Float:
            return "float"
    raise ValueError(f"unsupported argument type `{ty}`")


def _expected_scalar(kind: str) -> str:
    article = "an" if kind == "int" else "a"
    return f"expected {article} `{kind}`"


def _normalize_scalar(kind: str, value: object) -> _ProviderScalar:
    if isinstance(value, (bool, np.bool_)):
        if kind == "bool":
            return bool(value)
        found = "a `bool`"
    elif isinstance(value, (int, np.integer)) and not isinstance(value, np.timedelta64):
        if kind in ("int", "float"):
            return int(value)
        found = f"`{type(value).__name__}`"
    elif isinstance(value, (float, np.floating)) and kind == "float":
        return float(value)
    else:
        found = f"`{type(value).__name__}`"
    raise ValueError(f"{_expected_scalar(kind)}, got {found}")


def _normalize_value(ty: Type, value: object) -> _ProviderValue:
    if not is_array_type(ty):
        return _normalize_scalar(_scalar_type(ty), value)

    n = _array_length(ty)
    if isinstance(value, np.ndarray):
        if value.ndim != 1:
            raise ValueError(
                f"expected a 1-D array of length {n}, got a {value.ndim}-D array"
            )
    elif not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
        raise TypeError(f"expected an array of length {n}")

    if n is not None and len(value) != n:
        raise ValueError(f"expected an array of length {n}, got {len(value)}")
    kind = _scalar_type(get_element_type(ty))
    if isinstance(value, np.ndarray):
        allowed = {"bool": "b", "int": "iu", "float": "iuf"}
        if value.dtype.kind not in allowed[kind]:
            article = "a " if value.dtype.kind == "b" else ""
            raise ValueError(
                f"{_expected_scalar(kind)}, got {article}`{value.dtype}` array"
            )

    result: list[_ProviderScalar] = []
    for i, item in enumerate(value):
        try:
            result.append(_normalize_scalar(kind, item))
        except (TypeError, ValueError) as error:
            raise ValueError(f"array element {i}: {error}") from None
    return result


def validate_record(
    specs: Sequence[EntrypointArgSpec],
    record: Mapping[str, object],
    *,
    shot: int | None = None,
) -> dict[str, _ProviderValue]:
    """Validate and convert one argument record to Python scalars and lists.

    Raises :exc:`EntrypointArgValueError` if any argument is missing, unexpected,
    or has the wrong value type. ``shot`` is included in error messages when
    validating per-shot records.
    """
    where = f" for shot {shot}" if shot is not None else ""
    expected = {spec.name for spec in specs}
    given = set(record)
    if missing := sorted(expected - given):
        raise EntrypointArgValueError(
            f"Missing value(s){where} for entrypoint argument(s): "
            + ", ".join(f"`{name}`" for name in missing)
        )
    if extra := sorted(given - expected):
        raise EntrypointArgValueError(
            f"Unexpected entrypoint argument(s){where}: "
            + ", ".join(f"`{name}`" for name in extra)
        )
    normalized: dict[str, _ProviderValue] = {}
    for spec in specs:
        try:
            normalized[spec.name] = _normalize_value(spec.ty, record[spec.name])
        except (TypeError, ValueError) as error:
            raise EntrypointArgValueError(
                f"Invalid value{where} for entrypoint argument `{spec.name}`: {error}"
            ) from None
    return normalized


def validate_per_shot_args(
    specs: Sequence[EntrypointArgSpec],
    per_shot: Sequence[Mapping[str, object]],
) -> list[dict[str, _ProviderValue]]:
    """Validate and convert each per-shot argument record."""
    if not per_shot:
        raise EntrypointArgValueError(
            "`run_per_shot` requires at least one shot's arguments."
        )
    return [
        validate_record(specs, record, shot=shot)
        for shot, record in enumerate(per_shot)
    ]


def wrap_entrypoint_with_args(package: Package, arg_names: Sequence[str]) -> None:
    """Rewrite the first module entrypoint with inputs in ``package`` to take no inputs.

    Iterates over modules in ``package``; rewrites the entrypoint of the first module
    whose entrypoint has input parameters. The original entrypoint ``f(a, b, ...)``
    is replaced by a no-input wrapper that reads each argument at runtime (via
    ``read_arg``, tagged with the corresponding name from ``arg_names``) and calls
    ``f``.

    Mutates ``package`` in place.
    """
    # For now we mark this pure, as this is fine for a global *constant*,
    # but we may need to revisit for multithreading.
    read_arg_effects: Iterable[Effect] = []

    def read_arg_wire(wrapper: FunctionBuilder, name: str, ty: ht.Type) -> Wire:
        """Read a single runtime argument, bridging array representations.

        Entrypoint array parameters are lowered to ``borrow_array``, but the
        ``read_arg`` extern fills a standard ``array``. For arrays we therefore read
        a standard ``array`` and convert it to the ``borrow_array`` the entrypoint
        expects (the mirror of how the result compiler converts the other way).
        """
        borrow_array_def = BORROW_ARRAY_EXT.types["borrow_array"]

        def mk_read_arg(ty: ht.Type) -> OpWithEffects:
            return (tket_exts.argument.read_arg(name, ty), read_arg_effects)

        if isinstance(ty, ht.ExtType) and ty.type_def is borrow_array_def:
            length_arg, elem_arg = ty.args
            assert isinstance(elem_arg, ht.TypeTypeArg)
            elem_ty = elem_arg.ty
            std_ty = standard_array_type(elem_ty, length_arg)
            std_wire = wrapper.add_op(mk_read_arg(std_ty))[0]
            return wrapper.add_op(std_array_to_array(elem_ty, length_arg), std_wire)[0]
        return wrapper.add_op(mk_read_arg(ty))[0]

    def _has_inputs(module: Hugr[Any]) -> bool:
        op = module[module.entrypoint].op
        return isinstance(op, ops.FuncDefn) and len(op.inputs) > 0

    module = next((m for m in package.modules if _has_inputs(m)), None)
    if module is None:
        raise ValueError("No entrypoint with input parameters found in package.")

    entrypoint = module.entrypoint
    op = module[entrypoint].op
    assert isinstance(op, ops.FuncDefn), "entrypoint must be a function definition"
    input_types = list(op.inputs)
    output_types = list(op.signature.body.output)
    if len(arg_names) != len(input_types):
        raise ValueError(
            "Mismatch between entrypoint parameter names "
            f"({len(arg_names)}) and HUGR inputs ({len(input_types)})."
        )

    # The wrapper is added as a second public function alongside the original
    # entrypoint (whose visibility is left unchanged). Having two public
    # functions in the module is a deliberate choice to allow the original
    # entrypoint to be called as a library function.
    # Name of the no-input wrapper generated around the original entrypoint.
    wrapper_name = f"__{op.f_name}_with_args"
    func = Function.new_nested(
        ops.FuncDefn(wrapper_name, [], visibility="Public"),
        module,
        module.module_root,
    )
    wrapper = FunctionBuilder(func)

    arg_wires = [
        read_arg_wire(wrapper, name, ty)
        for name, ty in zip(arg_names, input_types, strict=True)
    ]
    call_node = wrapper.call(entrypoint, *arg_wires, effects=read_arg_effects)
    wrapper.set_outputs(*(call_node[i] for i in range(len(output_types))))
    module.entrypoint = func.parent_node
