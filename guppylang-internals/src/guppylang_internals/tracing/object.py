import functools
import itertools
from collections.abc import Callable, Iterator, Sequence
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from typing import Any, ClassVar, NamedTuple

import guppylang_internals.checker.expr_checker as expr_checker
from guppylang_internals.checker.errors.generic import UnsupportedError
from guppylang_internals.checker.errors.type_errors import (
    BinaryOperatorNotDefinedError,
    UnaryOperatorNotDefinedError,
)
from guppylang_internals.definition.common import CheckableGenericDef, DefId, Definition
from guppylang_internals.definition.protocol import ProtocolDef
from guppylang_internals.definition.struct import RawStructDef
from guppylang_internals.definition.ty import TypeDef
from guppylang_internals.definition.value import (
    CallableDef,
    ValueDef,
)
from guppylang_internals.engine import DEF_STORE, ENGINE
from guppylang_internals.error import GuppyComptimeError, GuppyError, GuppyTypeError
from guppylang_internals.frame_util import get_calling_frame
from guppylang_internals.ipython_inspect import normalize_ipython_dummy_files
from guppylang_internals.tracing.recorder import TraceOutput
from guppylang_internals.tracing.state import get_tracing_state, tracing_active
from guppylang_internals.tracing.util import capture_guppy_errors, hide_trace
from guppylang_internals.tys.builtin import is_frozenarray_type
from guppylang_internals.tys.ty import EnumType, FunctionType, StructType, Type

# Mapping from unary dunder method to display name of the operation
unary_table = dict(expr_checker.unary_table.values())

# Mapping from binary dunder method to reversed method and display name of the operation
binary_table = {
    method: (reverse_method, display_name)
    for method, reverse_method, display_name in expr_checker.binary_table.values()
}

# Mapping from reverse binary dunder method to original method and display name of the
# operation
reverse_binary_table = {
    reverse_method: (method, display_name)
    for method, reverse_method, display_name in expr_checker.binary_table.values()
}

type UnaryDunderMethod = Callable[["DunderMixin"], Any]
type BinaryDunderMethod = Callable[["DunderMixin", Any], Any]


def unary_operation(f: UnaryDunderMethod) -> UnaryDunderMethod:
    """Decorator for methods corresponding to unary operations like `__neg__` etc.

    Emits a user error if the unary operation is not defined for the given type.
    """

    @functools.wraps(f)
    @capture_guppy_errors()
    def wrapped(self: "DunderMixin") -> Any:
        from guppylang_internals.tracing.state import get_tracing_state
        from guppylang_internals.tracing.unpacking import guppy_object_from_py

        state = get_tracing_state()
        self = guppy_object_from_py(self, state.recorder, state.node, state.ctx)

        with suppress(Exception):
            return f(self)

        raise GuppyTypeError(
            UnaryOperatorNotDefinedError(state.node, self._ty, unary_table[f.__name__])
        )

    return wrapped


def binary_operation(f: BinaryDunderMethod) -> BinaryDunderMethod:
    """Decorator for methods corresponding to binary operations like `__add__` etc.

    Delegate calls to their reversed versions `__radd__` etc. if the original one
    doesn't type check. Otherwise, emits an error informing the user that the binary
    operation is not defined for those types.
    """

    @functools.wraps(f)
    @capture_guppy_errors()
    def wrapped(self: "DunderMixin", other: Any) -> Any:
        from guppylang_internals.tracing.state import get_tracing_state
        from guppylang_internals.tracing.unpacking import guppy_object_from_py

        state = get_tracing_state()
        self = guppy_object_from_py(self, state.recorder, state.node, state.ctx)
        other = guppy_object_from_py(other, state.recorder, state.node, state.ctx)

        # First try the method on `self`
        with suppress(Exception):
            return f(self, other)

        # If that failed, try the reverse method on `other`.
        # NB: We know that `f.__name__` is in one of the tables since we make sure to
        # only put this decorator on the correct dunder methods below
        if f.__name__ in binary_table:
            reverse_method, display_name = binary_table[f.__name__]
            left_ty, right_ty = self._ty, other._ty
        else:
            reverse_method, display_name = reverse_binary_table[f.__name__]
            left_ty, right_ty = other._ty, self._ty
        with suppress(Exception):
            return other.__getattr__(reverse_method)(self)

        raise GuppyTypeError(
            BinaryOperatorNotDefinedError(state.node, left_ty, right_ty, display_name)
        )

    return wrapped


class DunderMixin:
    """Mixin class to allow `GuppyObject`s and `GuppyDefinition`s to be used in
    arithmetic expressions etc. via providing the corresponding dunder methods
    delegating to the objects impls.
    """

    def _get_method(self, name: str) -> Any:
        from guppylang_internals.tracing.state import get_tracing_state
        from guppylang_internals.tracing.unpacking import guppy_object_from_py

        state = get_tracing_state()
        self = guppy_object_from_py(self, state.recorder, state.node, state.ctx)
        return self.__getattr__(name)

    def __abs__(self) -> Any:
        return self._get_method("__abs__")()

    @binary_operation
    def __add__(self, other: Any) -> Any:
        return self._get_method("__add__")(other)

    @binary_operation
    def __and__(self, other: Any) -> Any:
        return self._get_method("__and__")(other)

    def __bool__(self: Any) -> Any:
        return self._get_method("__bool__")()

    def __ceil__(self: Any) -> Any:
        return self._get_method("__ceil__")()

    def __divmod__(self, other: Any) -> Any:
        return self._get_method("__divmod__")(other)

    @binary_operation
    def __eq__(self, other: object) -> Any:
        return self._get_method("__eq__")(other)

    def __float__(self) -> Any:
        return self._get_method("__float__")()

    def __floor__(self) -> Any:
        return self._get_method("__floor__")()

    @binary_operation
    def __floordiv__(self, other: Any) -> Any:
        return self._get_method("__floordiv__")(other)

    @binary_operation
    def __ge__(self, other: Any) -> Any:
        return self._get_method("__ge__")(other)

    @binary_operation
    def __gt__(self, other: Any) -> Any:
        return self._get_method("__gt__")(other)

    def __int__(self) -> Any:
        return self._get_method("__int__")()

    @unary_operation
    def __invert__(self) -> Any:
        return self._get_method("__invert__")()

    @binary_operation
    def __le__(self, other: Any) -> Any:
        return self._get_method("__le__")(other)

    @binary_operation
    def __lshift__(self, other: Any) -> Any:
        return self._get_method("__lshift__")(other)

    @binary_operation
    def __lt__(self, other: Any) -> Any:
        return self._get_method("__lt__")(other)

    @binary_operation
    def __mod__(self, other: Any) -> Any:
        return self._get_method("__mod__")(other)

    @binary_operation
    def __mul__(self, other: Any) -> Any:
        return self._get_method("__mul__")(other)

    @binary_operation
    def __ne__(self, other: object) -> Any:
        return self._get_method("__ne__")(other)

    @unary_operation
    def __neg__(self) -> Any:
        return self._get_method("__neg__")()

    @binary_operation
    def __or__(self, other: Any) -> Any:
        return self._get_method("__or__")(other)

    @unary_operation
    def __pos__(self) -> Any:
        return self._get_method("__pos__")()

    @binary_operation
    def __pow__(self, other: Any) -> Any:
        return self._get_method("__pow__")(other)

    @binary_operation
    def __radd__(self, other: Any) -> Any:
        return self._get_method("__radd__")(other)

    @binary_operation
    def __rand__(self, other: Any) -> Any:
        return self._get_method("__rand__")(other)

    @binary_operation
    def __rfloordiv__(self, other: Any) -> Any:
        return self._get_method("__rfloordiv__")(other)

    @binary_operation
    def __rlshift__(self, other: Any) -> Any:
        return self._get_method("__rlshift__")(other)

    @binary_operation
    def __rmod__(self, other: Any) -> Any:
        return self._get_method("__rmod__")(other)

    @binary_operation
    def __rmul__(self, other: Any) -> Any:
        return self._get_method("__rmul__")(other)

    @binary_operation
    def __ror__(self, other: Any) -> Any:
        return self._get_method("__ror__")(other)

    @binary_operation
    def __rpow__(self, other: Any) -> Any:
        return self._get_method("__rpow__")(other)

    @binary_operation
    def __rrshift__(self, other: Any) -> Any:
        return self._get_method("__pow__")(other)

    @binary_operation
    def __rshift__(self, other: Any) -> Any:
        return self._get_method("__rshift__")(other)

    @binary_operation
    def __rsub__(self, other: Any) -> Any:
        return self._get_method("__rsub__")(other)

    @binary_operation
    def __rtruediv__(self, other: Any) -> Any:
        return self._get_method("__rtruediv__")(other)

    @binary_operation
    def __rxor__(self, other: Any) -> Any:
        return self._get_method("__rxor__")(other)

    @binary_operation
    def __sub__(self, other: Any) -> Any:
        return self._get_method("__sub__")(other)

    @binary_operation
    def __truediv__(self, other: Any) -> Any:
        return self._get_method("__truediv__")(other)

    def __trunc__(self) -> Any:
        return self._get_method("__trunc__")()

    @binary_operation
    def __xor__(self, other: Any) -> Any:
        return self._get_method("__xor__")(other)


class ObjectUse(NamedTuple):
    """Records a use of a non-copyable `GuppyObject`."""

    #: Path of the Python file in which the use occurred
    module: str

    #: Line number of the use
    lineno: int

    #: If the use was as an argument to a Guppy function, we also record a reference to
    #: the called function.
    called_func: CallableDef | None


@dataclass(frozen=True)
class GuppyObjectId:
    """Unique id for abstract GuppyObjects allocated during tracing."""

    id: int

    _fresh_ids: ClassVar[Iterator[int]] = itertools.count()

    @classmethod
    def fresh(cls) -> "GuppyObjectId":
        return GuppyObjectId(next(cls._fresh_ids))


class GuppyObject(DunderMixin):
    """The runtime representation of abstract Guppy objects during tracing.

    They correspond to a single wire within the current dataflow graph.
    """

    #: The type of this object
    _ty: Type

    #: The wire holding this object
    _wire: TraceOutput

    #: Whether this object has been used
    _used: ObjectUse | None

    #: Unique id for this object
    _id: GuppyObjectId

    def __init__(
        self,
        ty: Type,
        wire: TraceOutput,
        used: ObjectUse | None = None,
    ) -> None:
        self._ty = ty
        self._wire = wire
        self._used = used
        self._id = GuppyObjectId.fresh()
        state = get_tracing_state()
        if not ty.droppable and not self._used:
            state.unused_undroppable_objs[self._id] = self

    def __deepcopy__(self, memo: dict[int, Any]) -> "GuppyObject":
        # Dummy deepcopy implementation, we do not want to actually deepcopy
        return self

    @hide_trace
    def __getitem__(self, item: Any) -> Any:
        # Frozenarrays unpacking isn't supported in Hugr, so we emit an apology
        # in the meantime
        if is_frozenarray_type(self._ty):
            raise GuppyComptimeError(
                "Subscripting a frozenarray in a comptime context is not supported yet"
            )
        raise RuntimeError("Subscripting an unknown object shouldn't have happened")

    @hide_trace
    def __getattr__(self, key: str) -> Any:
        # Guppy objects don't have fields (structs are treated separately below), so the
        # only attributes we have to worry about are methods.
        func = ENGINE.get_instance_func(self._ty, key)
        if func is None:
            raise GuppyComptimeError(
                f"Expression of type `{self._ty}` has no attribute `{key}`"
            )
        return lambda *xs: TracingDefMixin(func)(self, *xs)

    @hide_trace
    def __bool__(self) -> Any:
        err = (
            "Can't branch on a dynamic Guppy value since its concrete value is not "
            "known at comptime. Consider defining a regular Guppy function to perform "
            "dynamic branching."
        )
        raise GuppyComptimeError(err)

    # Python's own `float`/`int` protocol needs a concrete Python number, so these are
    # hit when a dynamic value reaches stdlib functions such as `math.sqrt`, `%d`
    # formatting, `builtins.float`, or helpers defined outside the comptime function's
    # module (and by explicit dunder calls). Inside comptime functions, the `float` and
    # `int` builtins are mocked to call the traced Guppy conversion instead (see
    # `builtins_mock.py`).
    @hide_trace
    def __float__(self) -> Any:
        raise GuppyComptimeError(self._dynamic_conversion_error("__float__", "float"))

    @hide_trace
    def __int__(self) -> Any:
        raise GuppyComptimeError(self._dynamic_conversion_error("__int__", "int"))

    def _dynamic_conversion_error(self, method: str, py_type: str) -> str:
        if ENGINE.get_instance_func(self._ty, method) is None:
            # Same error as for any other missing method (see `__getattr__`)
            return f"Expression of type `{self._ty}` has no attribute `{method}`"
        return (
            f"Can't convert a dynamic Guppy value of type `{self._ty}` into a Python "
            f"`{py_type}` since its concrete value is not known at comptime. If the "
            "value should be known at compile time, mark the function argument with "
            f"`@comptime` (for example `x: {self._ty} @ comptime`). Otherwise, use "
            "Guppy functions to work with the value."
        )

    @hide_trace
    @capture_guppy_errors()
    def __call__(self, *args: Any) -> Any:
        if not isinstance(self._ty, FunctionType):
            err = f"Value of type `{self._ty}` is not callable"
            raise GuppyComptimeError(err)

        # TODO: Support higher-order functions
        state = get_tracing_state()
        raise GuppyError(
            UnsupportedError(state.node, "Higher-order comptime functions")
        )

    @hide_trace
    def __iter__(self) -> Any:
        # Abstract Guppy objects are not iterable from Python since our iterator
        # protocol doesn't work during tracing.
        raise GuppyComptimeError(
            f"Expression of type `{self._ty}` is not iterable at comptime"
        )

    def _use_wire(self, called_func: CallableDef | None) -> TraceOutput:
        # Panic if the value has already been used
        if self._used and not self._ty.copyable:
            use = self._used
            # TODO: Should we print the full path to the file or only the name as is
            #  done here? Note that the former will lead to challenges with golden
            #  tests
            filename = Path(normalize_ipython_dummy_files(use.module)).name
            err = (
                f"Value with non-copyable type `{self._ty}` was already used\n\n"
                f"Previous use occurred in {filename}:{use.lineno}"
            )
            if use.called_func:
                err += f" as an argument to `{use.called_func.name}`"
            raise GuppyComptimeError(err)
        # Otherwise, mark it as used
        else:
            frame = get_calling_frame()
            assert frame is not None
            module_name = frame.f_code.co_filename
            self._used = ObjectUse(module_name, frame.f_lineno, called_func)
            if not self._ty.droppable:
                state = get_tracing_state()
                state.unused_undroppable_objs.pop(self._id)
        return self._wire


class GuppyStructObject(DunderMixin):
    """The runtime representation of Guppy struct objects during tracing.

    Note that `GuppyStructObject` is not a `GuppyObject` itself since it's not backed
    by a single wire, but it can contain multiple of them.

    Mutation of structs during tracing is generally unchecked. We allow users to write
    whatever they want into the fields, making it more or less isomorphic to a Python
    dataclass. Thus, structs need to be checked at function call boundaries to ensure
    that the user hasn't messed up. This is done in `guppylang.tracing.unpacking.
    guppy_object_from_py`.

    Similar to dataclasses, we allow structs to be `frozen` which makes them immutable.
    This is needed to preserve Python semantics when structs are used as non-borrowed
    function arguments: Mutation in the function body cannot be observed from the
    outside, so we prevent it to avoid confusion.
    """

    #: The type of this struct object
    _ty: StructType

    #: Mapping from field names to values. The values can be any Python object.
    _field_values: dict[str, Any]

    #: Whether this struct object is frozen, i.e. immutable
    _frozen: bool

    def __init__(
        self, ty: StructType, field_values: Sequence[Any], frozen: bool
    ) -> None:
        field_values_dict = {
            f.name: v for f, v in zip(ty.fields, field_values, strict=True)
        }
        # Can't use regular assignment for class attributes since we override
        # `__setattr__` below
        object.__setattr__(self, "_ty", ty)
        object.__setattr__(self, "_field_values", field_values_dict)
        object.__setattr__(self, "_frozen", frozen)

    @hide_trace
    def __getattr__(self, key: str) -> Any:
        # It could be an attribute
        if key in self._field_values:
            return self._field_values[key]
        # Or a method
        func = ENGINE.get_instance_func(self._ty, key)
        if func is None:
            err = f"Expression of struct type `{self._ty}` has no attribute `{key}`"
            raise AttributeError(err)
        return lambda *xs: TracingDefMixin(func)(self, *xs)

    @hide_trace
    def __setattr__(self, key: str, value: Any) -> None:
        if key in self._field_values:
            if self._frozen:
                err = (
                    f"Object of struct type `{self._ty}` is an owned function "
                    "argument. "
                    "Therefore, this mutation won't be visible to the caller."
                )
                raise GuppyComptimeError(err)
            self._field_values[key] = value
        else:
            err = f"Expression of struct type `{self._ty}` has no attribute `{key}`"
            raise AttributeError(err)

    @hide_trace
    def __getitem__(self, item: Any) -> Any:
        func = ENGINE.get_instance_func(self._ty, "__getitem__")
        if func is None:
            raise GuppyComptimeError(
                f"Expression of struct type `{self._ty}` is not subscriptable"
            )
        return TracingDefMixin(func)(self, item)

    @hide_trace
    def __setitem__(self, item: Any, value: Any) -> None:
        func = ENGINE.get_instance_func(self._ty, "__setitem__")
        if func is None:
            raise GuppyComptimeError(
                f"Expression of struct type `{self._ty}` does not support item "
                "assignment"
            )
        TracingDefMixin(func)(self, item, value)

    @hide_trace
    def __iter__(self) -> Any:
        # Abstract Guppy objects are not iterable from Python since our iterator
        # protocol doesn't work during tracing.
        raise GuppyComptimeError(f"Struct of type `{self._ty}` is not iterable")


class GuppyEnumObject(DunderMixin):
    """The runtime representation of Guppy enum objects during tracing.

    Enum values are tagged unions: the active variant is not known at comptime, so
    variant fields are not accessible. This class is backed by a single wire
    (like `GuppyObject`) and only exposes methods defined on the enum type.

    Attribute assignment is always rejected since enums have no mutable fields.
    """

    #: The enum type
    _ty: EnumType
    #: The wire holding this enum object
    _wire: TraceOutput

    def __init__(self, ty: EnumType, wire: TraceOutput) -> None:
        # Can't use regular assignment for class attributes since we override
        # `__setattr__` below
        object.__setattr__(self, "_ty", ty)
        object.__setattr__(self, "_wire", wire)

    @hide_trace
    def __getattr__(self, key: str) -> Any:
        # We can only access methods
        func = ENGINE.get_instance_func(self._ty, key)
        if func is None:
            raise GuppyComptimeError(
                f" Expression of enum type `{self._ty}` has no method `{key}`. "
                "It may be a variant field, but variant fields are inaccessible"
            )
        return lambda *xs: TracingDefMixin(func)(self, *xs)

    @hide_trace
    def __setattr__(self, key: str, value: Any) -> None:
        raise AttributeError("Enum variants do not support attribute assignment")

    @hide_trace
    def __iter__(self) -> Any:
        # Abstract Guppy objects are not iterable from Python since our iterator
        # protocol doesn't work during tracing.
        raise GuppyComptimeError(
            f"Expression of enum type `{self._ty}` is not iterable"
        )


@dataclass(frozen=True)
class TracingDefMixin(DunderMixin):
    """Mixin to provide tracing semantics for definitions."""

    wrapped: Definition

    def __mro_entries__(self, bases: tuple[type, ...]) -> tuple[type, ...]:
        """Resolve Guppy definitions used as Python class bases.

        This lets class creation proceed so Guppy can report unsupported
        inheritance with its regular diagnostics during struct/enum/protocol parsing.
        """
        if isinstance(self.wrapped, TypeDef):
            python_class = getattr(self.wrapped, "python_class", None)
            if isinstance(python_class, type):
                return (python_class,)
        return ()

    @property
    def id(self) -> DefId:
        return self.wrapped.id

    @hide_trace
    def __call__(self, *args: Any) -> Any:
        from guppylang_internals.tracing.function import trace_call

        if not tracing_active():
            raise GuppyComptimeError(
                f"{self.wrapped.to_caps_str()} may only be called in a Guppy context"
            )

        defn = ENGINE.get_parsed(self.wrapped.id)
        if isinstance(defn, CallableDef):
            return trace_call(defn, *args)
        elif not isinstance(defn, CheckableGenericDef):
            # Definition is non-generic, so we can use `mono_args=()` here
            defn = ENGINE.get_checked(self.wrapped.id, mono_args=())
            if isinstance(defn, TypeDef) and (
                constructor_id := DEF_STORE.type_members[defn.id].get("__new__")
            ):
                return TracingDefMixin(DEF_STORE.raw_defs[constructor_id])(*args)
        raise GuppyComptimeError(f"{defn.to_caps_str()} is not callable")

    def __getitem__(self, item: Any) -> Any:
        # If this is a type definition, then `__getitem__` might be called when
        # specifying generic arguments
        if isinstance(self.wrapped, TypeDef | ProtocolDef):
            # In the case of struct type definitions, we want to raise an error for the
            # constructor in the same way as we do for generic functions below
            if tracing_active() and isinstance(self.wrapped, RawStructDef):
                raise GuppyComptimeError(
                    "Explicitly specifying type arguments of generic structs in a "
                    "comptime context is not supported yet"
                )
            # Otherwise it doesn't really matter what we return here since we don't
            # support types as comptime values yet, so just give back the definition
            return self
        # TODO: Alternatively, it could be a type application on a generic function.
        #  Supporting those requires a comptime representation of types as values
        if tracing_active():
            defn = ENGINE.get_parsed(self.wrapped.id)
            if isinstance(defn, CallableDef) and defn.ty.parametrized:
                raise GuppyComptimeError(
                    "Explicitly specifying type arguments of generic functions in a "
                    "comptime context is not supported yet"
                )
        raise GuppyComptimeError(f"{self.wrapped.to_caps_str()} is not subscriptable")

    def to_guppy_object(self) -> GuppyObject:
        state = get_tracing_state()
        defn = ENGINE.get_parsed(self.id)
        if isinstance(defn, TypeDef):
            # If this is a type definition, then we want to return the constructor.
            # As below, we don't handle generic types yet.
            ctor = ENGINE.get_instance_func(defn, "__new__")
            if ctor is None:
                raise GuppyComptimeError(
                    f"Type `{defn.name}` has no constructor and cannot be instantiated"
                )
            defn = ctor

        # TODO: For generic functions, we need to know an instantiation for their type
        #  parameters. Maybe we should pass them to `to_guppy_object`? Either way, this
        #  will require some more plumbing of type inference information through the
        #  comptime logic. For now, let's just bail on generic functions.
        #  See https://github.com/quantinuum/guppylang/issues/1336
        if isinstance(defn, CallableDef):
            if defn.ty.parametrized:
                raise GuppyComptimeError(
                    f"Cannot infer type parameters of generic function `{defn.name}`"
                )
            wire = state.recorder.record_load_func(defn, ())
            return GuppyObject(defn.ty, wire, None)
        if isinstance(defn, ValueDef):
            return GuppyObject(defn.ty, state.recorder.record_load(defn))
        raise GuppyComptimeError(f"Cannot convert {defn} to a Guppy object")
