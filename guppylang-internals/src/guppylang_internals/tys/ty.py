from abc import ABC, abstractmethod
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from enum import Enum, Flag, auto
from functools import cached_property, total_ordering
from typing import TYPE_CHECKING, Any, ClassVar, Literal, TypeGuard, assert_never, cast

import hugr.std.float
import hugr.std.int
from hugr import tys as ht

from guppylang_internals.definition.common import DefId
from guppylang_internals.error import GuppyError, InternalGuppyError
from guppylang_internals.span import DUMMY_SPAN
from guppylang_internals.tys.arg import Argument, ConstArg, TypeArg
from guppylang_internals.tys.common import (
    ToHugr,
    ToHugrContext,
    Transformable,
    Transformer,
    Visitor,
)
from guppylang_internals.tys.const import (
    ComptimeConstValue,
    Const,
    ConstValue,
    ExistentialConstVar,
)
from guppylang_internals.tys.param import ConstParam, Parameter
from guppylang_internals.tys.protocol import ProtocolInst
from guppylang_internals.tys.var import BoundVar, ExistentialVar

if TYPE_CHECKING:
    from guppylang_internals.definition.enum import CheckedEnumDef, EnumVariant
    from guppylang_internals.definition.struct import CheckedStructDef
    from guppylang_internals.definition.ty import OpaqueTypeDef
    from guppylang_internals.definition.util import CheckedField
    from guppylang_internals.definition.value import CallableDef
    from guppylang_internals.tys.subst import Inst, PartialInst, Subst


# Names of the custom modified definition methods. Used in the @guppy.unitary decorator.
CALL_DAGGERED_METHOD = "daggered"
CALL_CONTROLLED_METHOD = "controlled"
CALL_CTRL_DAGGERED_METHOD = "ctrl_daggered"
CALL_POWERED_METHOD = "powered"
CALL_POWER_DAGGERED_METHOD = "power_daggered"
CALL_CTRL_POWERED_METHOD = "ctrl_powered"
CALL_CTRL_POWER_DAGGERED_METHOD = "ctrl_power_daggered"


@dataclass(frozen=True)
class TypeBase(ToHugr[ht.Type], Transformable["Type"], ABC):
    """Abstract base class for all Guppy types.

    Note that all subclasses are expected to be immutable.
    """

    @cached_property
    @abstractmethod
    def copyable(self) -> bool:
        """Whether objects of this type can be implicitly copied."""

    @cached_property
    @abstractmethod
    def droppable(self) -> bool:
        """Whether objects of this type can be dropped."""

    @property
    def linear(self) -> bool:
        """Whether this type should be treated linearly."""
        return not self.copyable and not self.droppable

    @property
    def affine(self) -> bool:
        """Whether this type should be treated in an affine way."""
        return not self.copyable and self.droppable

    @cached_property
    def hugr_bound(self) -> ht.TypeBound:
        """The Hugr bound of this type, i.e. `Any` or `Copyable`."""
        if self.linear or self.affine:
            return ht.TypeBound.Linear
        return ht.TypeBound.Copyable

    @abstractmethod
    def cast(self) -> "Type":
        """Casts an implementor of `TypeBase` into a `Type`.

        This enforces that all implementors of `TypeBase` can be embedded into the
        `Type` union type.
        """

    @cached_property
    def unsolved_vars(self) -> set[ExistentialVar]:
        """The existential type variables contained in this type."""
        return set()

    @cached_property
    def bound_vars(self) -> set[BoundVar]:
        """The bound type variables contained in this type."""
        return set()

    def substitute(self, subst: "Subst") -> "Type":
        """Substitutes existential variables in this type."""
        from guppylang_internals.tys.subst import Substituter

        return self.transform(Substituter(subst))

    def to_arg(self) -> TypeArg:
        """Wraps this constant into a type argument."""
        return TypeArg(self.cast())

    def __str__(self) -> str:
        """Returns a human-readable representation of the type."""
        from guppylang_internals.tys.printing import TypePrinter

        # We use a custom printer that takes care of inserting parentheses and choosing
        # unique names
        return TypePrinter().visit(cast("Type", self))


@dataclass(frozen=True)
class ParametrizedTypeBase(TypeBase, ABC):
    """Abstract base class for types that depend on parameters.

    For example, `list`, `tuple`, etc. require arguments in order to be turned into a
    proper type.

    Note that all subclasses are expected to be immutable.
    """

    args: Sequence[Argument]

    def __post_init__(self) -> None:
        # Make sure that we don't have nested generic functions
        for arg in self.args:
            match arg:
                case TypeArg(ty=FunctionType(parametrized=True)):
                    raise InternalGuppyError(
                        "Tried to construct a higher-rank polymorphic type!"
                    )

    @cached_property
    def unsolved_vars(self) -> set[ExistentialVar]:
        """The existential type variables contained in this type."""
        return set().union(*(arg.unsolved_vars for arg in self.args))

    @cached_property
    def bound_vars(self) -> set[BoundVar]:
        """The bound type variables contained in this type."""
        return set().union(*(arg.bound_vars for arg in self.args))

    @cached_property
    def hugr_bound(self) -> ht.TypeBound:
        """The Hugr bound of this type, i.e. `Any` or `Copyable`."""
        return ht.TypeBound.join(
            super().hugr_bound,
            *(arg.ty.hugr_bound for arg in self.args if isinstance(arg, TypeArg)),
        )

    def visit(self, visitor: Visitor) -> None:
        """Accepts a visitor on this type."""
        if not visitor.visit(self):
            for arg in self.args:
                visitor.visit(arg)


@dataclass(frozen=True)
class BoundTypeVar(TypeBase, BoundVar):
    """Bound type variable, referencing a parameter of kind `Type`.

    For example, in the function type `forall T. list[T] -> T` we represent `T` as a
    `BoundTypeVar(idx=0)`.

    A bound type variables can be instantiated with a `TypeArg` argument.
    """

    copyable: bool
    droppable: bool
    implements: Sequence[ProtocolInst] = field(default_factory=tuple)

    @property
    def bound_vars(self) -> set[BoundVar]:
        """The bound type variables contained in this type."""
        return {self}

    def cast(self) -> "Type":
        """Casts an implementor of `TypeBase` into a `Type`."""
        return self

    def to_hugr(self, ctx: ToHugrContext) -> ht.Type:
        """Computes the Hugr representation of the type."""
        raise InternalGuppyError(
            "Tried to convert generic variable to Hugr. This should have been "
            "monomorphized away."
        )

    def visit(self, visitor: Visitor) -> None:
        """Accepts a visitor on this type."""
        visitor.visit(self)

    def transform(self, transformer: Transformer) -> "Type":
        """Accepts a transformer on this type."""
        return transformer.transform(self) or self

    def __str__(self) -> str:
        """Returns a human-readable representation of the type."""
        return self.display_name


@dataclass(frozen=True)
class ExistentialTypeVar(ExistentialVar, TypeBase):
    """Existential type variable.

    For example, the empty list literal `[]` is typed as `list[?T]` where `?T` stands
    for an existential type variable.

    During type checking we try to solve all existential type variables and substitute
    them with concrete types.
    """

    copyable: bool
    droppable: bool
    implements: Sequence[ProtocolInst] = field(default_factory=tuple)

    @classmethod
    def fresh(
        cls,
        display_name: str,
        copyable: bool,
        droppable: bool,
        implements: Sequence[ProtocolInst] = (),
    ) -> "ExistentialTypeVar":
        return ExistentialTypeVar(
            display_name, next(cls._fresh_id), copyable, droppable, implements
        )

    @cached_property
    def unsolved_vars(self) -> set[ExistentialVar]:
        """The existential type variables contained in this type."""
        return {self}

    @cached_property
    def hugr_bound(self) -> ht.TypeBound:
        """The Hugr bound of this type, i.e. `Any`, `Copyable`, or `Equatable`."""
        raise InternalGuppyError(
            "Tried to compute bound of unsolved existential type variable"
        )

    def cast(self) -> "Type":
        """Casts an implementor of `TypeBase` into a `Type`."""
        return self

    def to_hugr(self, ctx: ToHugrContext) -> ht.Type:
        """Computes the Hugr representation of the type."""
        raise InternalGuppyError(
            "Tried to convert unsolved existential type variable to Hugr"
        )

    def visit(self, visitor: Visitor) -> None:
        """Accepts a visitor on this type."""
        visitor.visit(self)

    def transform(self, transformer: Transformer) -> "Type":
        """Accepts a transformer on this type."""
        return transformer.transform(self) or self


@dataclass(frozen=True)
class NoneType(TypeBase):
    """Type of `None`."""

    copyable: bool = field(default=True, init=True)
    droppable: bool = field(default=True, init=True)
    hugr_bound: ht.TypeBound = field(default=ht.TypeBound.Copyable, init=False)

    def cast(self) -> "Type":
        """Casts an implementor of `TypeBase` into a `Type`."""
        return self

    def to_hugr(self, ctx: ToHugrContext) -> ht.Tuple:
        """Computes the Hugr representation of the type."""
        return ht.Tuple()

    def visit(self, visitor: Visitor) -> None:
        """Accepts a visitor on this type."""
        visitor.visit(self)

    def transform(self, transformer: Transformer) -> "Type":
        """Accepts a transformer on this type."""
        return transformer.transform(self) or self


@dataclass(frozen=True)
class NumericType(TypeBase):
    """Numeric types like `int` and `float`."""

    kind: "Kind"

    @total_ordering
    class Kind(Enum):
        """The different kinds of numeric types."""

        Nat = auto()
        Int = auto()
        Float = auto()

        def __lt__(self, other: "NumericType.Kind") -> bool:
            return self.value < other.value

    INT_WIDTH: ClassVar[int] = 6

    @property
    def copyable(self) -> bool:
        """Whether objects of this type can be implicitly copied."""
        return True

    @property
    def droppable(self) -> bool:
        """Whether objects of this type can be dropped."""
        return True

    def cast(self) -> "Type":
        """Casts an implementor of `TypeBase` into a `Type`."""
        return self

    def to_hugr(self, ctx: ToHugrContext) -> ht.ExtType:
        """Computes the Hugr representation of the type."""
        match self.kind:
            case NumericType.Kind.Nat | NumericType.Kind.Int:
                return hugr.std.int.int_t(NumericType.INT_WIDTH)
            case NumericType.Kind.Float:
                return hugr.std.float.FLOAT_T

    @property
    def hugr_bound(self) -> ht.TypeBound:
        """The Hugr bound of this type, i.e. `Any` or `Copyable`"""
        return ht.TypeBound.Copyable

    def visit(self, visitor: Visitor) -> None:
        """Accepts a visitor on this type."""
        visitor.visit(self)

    def transform(self, transformer: Transformer) -> "Type":
        """Accepts a transformer on this type."""
        return transformer.transform(self) or self


class InputFlags(Flag):
    """Flags that can be set on inputs of function types.

    In the future, we could add  additional flags like `Frozen`.
    """

    NoFlags = 0
    Inout = auto()
    Owned = auto()
    Comptime = auto()


class UnitaryFlags(Flag):
    """Flags that can be set on functions to indicate their unitary properties.

    The flags indicate under which conditions a function can be used
    in a unitary context.
    """

    NoFlags = 0
    Control = auto()
    Dagger = auto()

    Unitary = Control | Dagger

    def hint_rendering(self) -> str:
        """Return the corresponding decorator flag"""
        match self:
            case UnitaryFlags.NoFlags:
                return "None"
            case UnitaryFlags.Unitary:
                return "unitary=True"
            case UnitaryFlags.Dagger:
                return "daggerable=True"
            case UnitaryFlags.Control:
                return "controllable=True"
            case _:
                assert_never(self)

    def accumulate(self, other: "UnitaryFlags") -> "UnitaryFlags":
        """Accumulates another set of unitary flags into this one."""
        result = self | other
        if self & UnitaryFlags.Dagger and other & UnitaryFlags.Dagger:
            result &= ~UnitaryFlags.Dagger
        return result

    def context(self) -> str:
        """Returns a description of the contexts allowed by this flag."""
        match self:
            case UnitaryFlags.Dagger:
                return "daggerable"
            case UnitaryFlags.Control:
                return "controllable"
            case UnitaryFlags.Unitary:
                return "unitary"
            case UnitaryFlags.NoFlags:
                raise AssertionError("Expected a non-empty unitary flag")
            case _:
                assert_never(self)

    def callable_name(
        self,
    ) -> Literal[
        "Function",
        "Unitary",
        "Daggerable",
        "Controllable",
    ]:
        """Returns the name of the corresponding Callable variant for this flag."""
        match self:
            case UnitaryFlags.NoFlags:
                return "Function"
            case UnitaryFlags.Unitary:
                return "Unitary"
            case UnitaryFlags.Dagger:
                return "Daggerable"
            case UnitaryFlags.Control:
                return "Controllable"
            case _:
                assert_never(self)

    def custom_implementation_names(self) -> list[str]:
        """Returns the name of the corresponding custom implementation for this flag."""
        match self:
            case UnitaryFlags.Unitary:
                return [CALL_CTRL_DAGGERED_METHOD, CALL_CONTROLLED_METHOD]
            case UnitaryFlags.Dagger:
                return [CALL_DAGGERED_METHOD]
            case UnitaryFlags.Control:
                return [CALL_CONTROLLED_METHOD]
            case UnitaryFlags.NoFlags:
                raise AssertionError("Expected a non-empty unitary flag")
            case _:
                assert_never(self)

    def custom_hint_rendering(self) -> str:
        """Render the custom implementations required by this flag for a hint."""
        names = self.custom_implementation_names()
        if len(names) == 1:
            return f"a custom `{names[0]}` implementation"
        if len(names) == 2:
            return (
                "custom "
                + " and ".join(f"`{name}`" for name in names)
                + " implementations"
            )
        raise AssertionError(
            f"Unexpected number of custom implementation names: {len(names)}"
        )


@dataclass(frozen=True)
class FuncInput:
    """A single input of a function type."""

    ty: "Type"
    flags: InputFlags

    #: Name of this input, or `None` if it is an unnamed argument (e.g. inside a
    #: `Callable`). We use `compare=False` because names are not visible to the caller.
    name: str | None = field(default=None, compare=False)


@dataclass(frozen=True, init=False)
class FunctionType(ParametrizedTypeBase):
    """Type of (potentially generic) functions."""

    inputs: Sequence[FuncInput]
    output: "Type"
    params: Sequence[Parameter]
    comptime_args: Sequence[ConstArg]

    # Contains a list of TypeArgs (corresponding to the function inputs and output) and
    # ConstArgs (corresponding to the comptime arguments)
    args: Sequence[Argument] = field(init=False)
    copyable: bool = field(default=True, init=True)
    droppable: bool = field(default=True, init=True)
    hugr_bound: ht.TypeBound = field(default=ht.TypeBound.Copyable, init=False)

    unitary_flags: UnitaryFlags = field(default=UnitaryFlags.NoFlags, init=True)

    def __init__(
        self,
        inputs: Sequence[FuncInput],
        output: "Type",
        params: Sequence[Parameter] | None = None,
        comptime_args: Sequence[ConstArg] | None = None,
        unitary_flags: UnitaryFlags = UnitaryFlags.NoFlags,
    ) -> None:
        # We need a custom __init__ to set the args
        args: list[Argument] = [TypeArg(inp.ty) for inp in inputs]
        args.append(TypeArg(output))

        # If no explicit comptime args are provided, assume that all of them are bound
        params = params or []
        if comptime_args is None:
            comptime_args = [
                param.to_bound()
                for param in params
                if isinstance(param, ConstParam) and param.from_comptime_arg
            ]
        args += comptime_args

        # Either all inputs must have unique names, or none of them have names
        names = {inp.name for inp in inputs if inp.name is not None}
        if len(names) not in (0, len(inputs)):
            raise InternalGuppyError(
                "Tried to construct FunctionType with invalid input names"
            )

        object.__setattr__(self, "args", args)
        object.__setattr__(self, "comptime_args", comptime_args)
        object.__setattr__(self, "inputs", inputs)
        object.__setattr__(self, "output", output)
        object.__setattr__(self, "params", params)
        object.__setattr__(self, "unitary_flags", unitary_flags)

    @property
    def parametrized(self) -> bool:
        """Whether the function is parameterized."""
        return len(self.params) > 0

    @cached_property
    def bound_vars(self) -> set[BoundVar]:
        """The bound type variables contained in this type."""
        if self.parametrized:
            # Ensures that we don't look inside quantifiers
            return set()
        return super().bound_vars

    @cached_property
    def input_names(self) -> Sequence[str] | None:
        """Names of all inputs or `None` if there are unnamed inputs."""
        names: list[str] = []
        for inp in self.inputs:
            if inp.name is None:
                return None
            names.append(inp.name)
        return names

    def cast(self) -> "Type":
        """Casts an implementor of `TypeBase` into a `Type`."""
        return self

    def to_hugr(self, ctx: ToHugrContext) -> ht.FunctionType:
        """Computes the Hugr representation of the type."""
        if self.parametrized:
            raise InternalGuppyError(
                "Tried to convert parameterized function type to Hugr. Use "
                "`to_hugr_poly` instead"
            )
        return self._to_hugr_function_type(ctx)

    def to_hugr_poly(self, ctx: ToHugrContext) -> ht.PolyFuncType:
        """Computes the Hugr `PolyFuncType` representation of the type."""
        if self.parametrized:
            raise InternalGuppyError(
                "Tried to convert parameterized function type to Hugr. This should "
                "have been monomorphized away."
            )
        func_ty = self._to_hugr_function_type(ctx)
        return ht.PolyFuncType(params=[], body=func_ty)

    def _to_hugr_function_type(self, ctx: ToHugrContext) -> ht.FunctionType:
        """Helper method to compute the Hugr `FunctionType` representation of the type.

        The resulting `FunctionType` can then be embedded into a Hugr `Type` or a Hugr
        `PolyFuncType`.
        """
        ins = [
            inp.ty.to_hugr(ctx)
            for inp in self.inputs
            # Comptime inputs are turned into generic args, so are not included here
            if InputFlags.Comptime not in inp.flags
        ]
        outs = [
            *(t.to_hugr(ctx) for t in type_to_row(self.output)),
            # We might have additional borrowed args that will be also outputted
            *(
                inp.ty.to_hugr(ctx)
                for inp in self.inputs
                if InputFlags.Inout in inp.flags
            ),
        ]
        return ht.FunctionType(input=ins, output=outs)

    def visit(self, visitor: Visitor) -> None:
        """Accepts a visitor on this type."""
        if not visitor.visit(self):
            for inp in self.inputs:
                inp.ty.visit(visitor)
            self.output.visit(visitor)

    def transform(self, transformer: Transformer) -> "Type":
        """Accepts a transformer on this type."""
        return transformer.transform(self) or FunctionType(
            [replace(inp, ty=inp.ty.transform(transformer)) for inp in self.inputs],
            self.output.transform(transformer),
            self.params,
            comptime_args=self.comptime_args,
            unitary_flags=self.unitary_flags,
        )

    def instantiate_partial(self, args: "PartialInst") -> "FunctionType":
        """Instantiates a subset of the function parameters with concrete types."""
        from guppylang_internals.tys.subst import Instantiator

        assert len(args) == len(self.params)

        full_inst: list[Argument] = []
        remaining_params: list[Parameter] = []
        for param, arg in zip(self.params, args, strict=True):
            # If no instantiation for this param is provided, it should stay around.
            # However, we have to down-shift the de Bruijn index.
            if arg is None:
                param = param.with_idx(len(remaining_params))
                remaining_params.append(param.instantiate_bounds(full_inst))
                arg = param.to_bound()
            full_inst.append(arg)

        inst = Instantiator(full_inst)
        return FunctionType(
            [replace(inp, ty=inp.ty.transform(inst)) for inp in self.inputs],
            self.output.transform(inst),
            remaining_params,
            # Comptime type arguments also need to be instantiated
            comptime_args=[
                cast("ConstArg", arg.transform(inst)) for arg in self.comptime_args
            ],
            unitary_flags=self.unitary_flags,
        )

    def instantiate(self, args: "Inst") -> "FunctionType":
        """Instantiates all function parameters with concrete types."""
        return self.instantiate_partial(args)

    def unquantified(self) -> tuple["FunctionType", Sequence[ExistentialVar]]:
        """Instantiates all parameters with existential variables."""
        from guppylang_internals.tys.subst import Instantiator

        args: list[Argument] = []
        exes = []
        for param in self.params:
            arg, ex = param.to_existential()
            inst = Instantiator(args)
            exes.append(ex.transform(inst))
            args.append(arg.transform(inst))

        return self.instantiate(tuple(args)), exes

    def with_unitary_flags(self, flags: UnitaryFlags) -> "FunctionType":
        """Returns a copy of this function type with the specified unitary flags."""
        # N.B. we can't use `dataclasses.replace` here since `FunctionType` has a custom
        # constructor
        return FunctionType(
            self.inputs,
            self.output,
            self.params,
            self.comptime_args,
            flags,
        )


@dataclass(frozen=True)
class FunctionDefType(TypeBase):
    """The type of function values associated with a concrete definition.

    Unlike the `Function` type, which denotes an opaque function value, function def
    types are unique to one definition. For example, two functions `foo` and `bar` with
    the same signature will still have two different item types. However, function def
    types can be implicitly coerced into opaque `Function` values.

    The equivalent concept in Rust are "function item types":
    https://doc.rust-lang.org/reference/types/function-item.html

    Finally, users are not able to write out the type of a function item, they can only
    be produced by the compiler. In error messages, they are printed out in the
    following style: `def name(arg: ty) -> return`
    """

    def_id: DefId
    args: "Inst" = ()

    copyable: bool = field(default=True, init=True)
    droppable: bool = field(default=True, init=True)

    @property
    def defn(self) -> "CallableDef":
        """The definition object associated with this function def type."""
        from guppylang_internals.definition.value import CallableDef
        from guppylang_internals.engine import ENGINE

        defn = ENGINE.get_parsed(self.def_id)
        assert isinstance(defn, CallableDef)
        return defn

    @property
    def sig(self) -> FunctionType:
        """The signature of this function def type."""
        generic_sig = self.defn.ty
        return generic_sig.instantiate(self.args) if self.args else generic_sig

    @property
    def parametrized(self) -> bool:
        """Whether the function is parameterized."""
        return self.sig.parametrized and not self.args

    def cast(self) -> "Type":
        """Casts an implementor of `TypeBase` into a `Type`."""
        return self

    def to_hugr(self, ctx: ToHugrContext) -> ht.Type:
        """Computes the Hugr representation of the type."""
        # We can compile function items into trivial Hugr types since all required
        # information is available statically
        return ht.Unit

    def visit(self, visitor: Visitor) -> None:
        """Accepts a visitor on this type."""
        if not visitor.visit(self):
            for arg in self.args:
                visitor.visit(arg)

    def _with_args(self, args: "Inst") -> "FunctionDefType":
        """Reconstructs this function definition type with new type arguments."""
        return type(self)(self.def_id, args)

    def transform(self, transformer: Transformer) -> "Type":
        """Accepts a transformer on this type."""
        return transformer.transform(self) or self._with_args(
            tuple(arg.transform(transformer) for arg in self.args)
        )

    def unquantified(self) -> tuple["FunctionDefType", Sequence[ExistentialVar]]:
        """Instantiates all parameters with existential variables.

        The returned type is still a `FunctionDefType`, so we remember which definition
        this instantiation came from.
        """
        from guppylang_internals.tys.subst import Instantiator

        args: list[Argument] = []
        exes = []
        for param in self.defn.ty.params:
            arg, ex = param.to_existential()
            inst = Instantiator(args)
            exes.append(ex.transform(inst))
            args.append(arg.transform(inst))

        return self._with_args(tuple(args)), exes


@dataclass(frozen=True)
class NestedFunctionDefType(FunctionDefType):
    """Definition-specific type of a nested function materialized at runtime.

    Unlike global function items, we cannot compile nested function items into
    trivial Hugr types, thus we need a specific `to_hugr` implementation.
    """

    def to_hugr(self, ctx: ToHugrContext) -> ht.Type:
        """Uses the callable signature as the runtime representation."""
        return self.sig.to_hugr(ctx)


@dataclass(frozen=True, init=False)
class TupleType(ParametrizedTypeBase):
    """Type of tuples."""

    element_types: Sequence["Type"]

    def __init__(self, element_types: Sequence["Type"]) -> None:
        # We need a custom __init__ to set the args
        args = [TypeArg(ty) for ty in element_types]
        object.__setattr__(self, "args", args)
        object.__setattr__(self, "element_types", element_types)

    @property
    def copyable(self) -> bool:
        """Whether objects of this type can be implicitly copied."""
        return all(ty.copyable for ty in self.element_types)

    @property
    def droppable(self) -> bool:
        """Whether objects of this type can be dropped."""
        return all(ty.droppable for ty in self.element_types)

    def cast(self) -> "Type":
        """Casts an implementor of `TypeBase` into a `Type`."""
        return self

    def to_hugr(self, ctx: ToHugrContext) -> ht.Tuple:
        """Computes the Hugr representation of the type."""
        return ht.Tuple(*row_to_hugr(self.element_types, ctx))

    def transform(self, transformer: Transformer) -> "Type":
        """Accepts a transformer on this type."""
        return transformer.transform(self) or TupleType(
            [ty.transform(transformer) for ty in self.element_types]
        )


@dataclass(frozen=True)
class OpaqueType(ParametrizedTypeBase):
    """Type that is directly backed by a Hugr opaque type.

    For example, many builtin types like `int`, `float`, `list` etc. are directly backed
    by a Hugr extension.
    """

    defn: "OpaqueTypeDef"

    @property
    def copyable(self) -> bool:
        """Whether objects of this type can be implicitly copied."""
        return not self.defn.never_copyable and all(
            arg.ty.copyable for arg in self.args if isinstance(arg, TypeArg)
        )

    @property
    def droppable(self) -> bool:
        """Whether objects of this type can be dropped."""
        return not self.defn.never_droppable and all(
            arg.ty.droppable for arg in self.args if isinstance(arg, TypeArg)
        )

    @property
    def hugr_bound(self) -> ht.TypeBound:
        """The Hugr bound of this type, i.e. `Any` or `Copyable`."""
        if self.defn.bound is not None:
            return self.defn.bound
        return super().hugr_bound

    def cast(self) -> "Type":
        """Casts an implementor of `TypeBase` into a `Type`."""
        return self

    def to_hugr(self, ctx: ToHugrContext) -> ht.Type:
        """Computes the Hugr representation of the type."""
        return self.defn.to_hugr(self.args, ctx)

    def transform(self, transformer: Transformer) -> "Type":
        """Accepts a transformer on this type."""
        return transformer.transform(self) or OpaqueType(
            [arg.transform(transformer) for arg in self.args], self.defn
        )


@dataclass(frozen=True)
class StructType(ParametrizedTypeBase):
    """A struct type."""

    defn: "CheckedStructDef"

    intrinsically_copyable: bool = field(default=True, init=False)
    intrinsically_droppable: bool = field(default=True, init=False)

    @cached_property
    def fields(self) -> list["CheckedField"]:
        """The fields of this struct type."""
        from guppylang_internals.definition.util import CheckedField
        from guppylang_internals.tys.subst import Instantiator

        inst = Instantiator(
            self.args,
            # Don't throw RequiresMonomorphization errors at this point. If some struct
            # fields have generic comptime expressions, it's ok to preserve them without
            # evaluation here.
            require_monomorphization=False,
        )
        return [CheckedField(f.name, f.ty.transform(inst)) for f in self.defn.fields]

    @cached_property
    def field_dict(self) -> "dict[str, CheckedField]":
        """Mapping from names to fields of this struct type."""
        return {field.name: field for field in self.fields}

    @cached_property
    def copyable(self) -> bool:
        """Whether objects of this type can be implicitly copied."""
        return self.frozen and all(f.ty.copyable for f in self.fields)

    @cached_property
    def droppable(self) -> bool:
        """Whether objects of this type can be dropped."""
        return all(f.ty.droppable for f in self.fields)

    @property
    def frozen(self) -> bool:
        """Whether objects of this type are immutable."""
        return self.defn.frozen

    def cast(self) -> "Type":
        """Casts an implementor of `TypeBase` into a `Type`."""
        return self

    def to_hugr(self, ctx: ToHugrContext) -> ht.Tuple:
        """Computes the Hugr representation of the type."""
        return ht.Tuple(*(f.ty.to_hugr(ctx) for f in self.fields))

    def transform(self, transformer: Transformer) -> "Type":
        """Accepts a transformer on this type."""
        return transformer.transform(self) or StructType(
            [arg.transform(transformer) for arg in self.args], self.defn
        )


@dataclass(frozen=True)
class EnumType(ParametrizedTypeBase):
    """An enum (sum/tagged union) type."""

    defn: "CheckedEnumDef"

    @cached_property
    def variants_as_list(self) -> list["EnumVariant[CheckedField]"]:
        """The list variants of this enum type."""
        from guppylang_internals.definition.enum import EnumVariant
        from guppylang_internals.definition.util import CheckedField
        from guppylang_internals.tys.subst import Instantiator

        inst = Instantiator(self.args)

        # Ensure that the order is consistent
        variants_list = sorted(self.defn.variants.values(), key=lambda v: v.index)
        return [
            EnumVariant(
                variant.index,
                variant.name,
                [CheckedField(f.name, f.ty.transform(inst)) for f in variant.fields],
            )
            for variant in variants_list
        ]

    @cached_property
    def variants_as_dict(self) -> Mapping[str, "EnumVariant[CheckedField]"]:
        """The mapping from variant names to variants of this enum type."""
        return self.defn.variants

    @cached_property
    def copyable(self) -> bool:
        """Whether objects of this type can be implicitly copied.

        An enum is copyable only if ALL payload types in ALL variants are copyable.
        """
        return all(all(f.ty.copyable for f in v.fields) for v in self.variants_as_list)

    @cached_property
    def droppable(self) -> bool:
        """Whether objects of this type can be dropped.

        An enum is droppable only if ALL payload types in ALL variants are droppable.
        """
        return all(all(f.ty.droppable for f in v.fields) for v in self.variants_as_list)

    def cast(self) -> "Type":
        return self

    def to_hugr(self, ctx: ToHugrContext) -> ht.Sum:
        """Computes the Hugr representation of the type."""
        rows = [[f.ty.to_hugr(ctx) for f in v.fields] for v in self.variants_as_list]
        return ht.Sum(rows)

    def transform(self, transformer: Transformer) -> "Type":
        """Accepts a transformer on this type."""
        return transformer.transform(self) or EnumType(
            [arg.transform(transformer) for arg in self.args], self.defn
        )


#: The type of parametrized Guppy types.
type ParametrizedType = FunctionType | TupleType | OpaqueType | StructType | EnumType


#: The type of Guppy types.
#:
#: This is a type alias for a union of all Guppy types defined in this module. This
#: models an algebraic data type and enables exhaustiveness checking in pattern matches
#: etc.
#:
#: This might become obsolete in case the @sealed decorator is added:
#:   * https://peps.python.org/pep-0622/#sealed-classes-as-algebraic-data-types
#:   * https://github.com/johnthagen/sealed-typing-pep
type Type = (
    BoundTypeVar
    | ExistentialTypeVar
    | NumericType
    | NoneType
    | FunctionDefType
    | ParametrizedType
)


def is_type(t: Any) -> TypeGuard[Type]:
    return isinstance(
        t,
        (
            BoundTypeVar,
            ExistentialTypeVar,
            NumericType,
            NoneType,
            FunctionDefType,
            FunctionType,
            TupleType,
            OpaqueType,
            StructType,
            EnumType,
        ),
    )


#: An immutable row of Guppy types.
type TypeRow = Sequence[Type]


def row_to_type(row: TypeRow) -> Type:
    """Turns a row of types into a single type by packing into a tuple."""
    if len(row) == 0:
        return NoneType()
    elif len(row) == 1:
        return row[0]
    else:
        return TupleType(row)


def type_to_row(ty: Type) -> TypeRow:
    """Turns a type into a row of types by unpacking top-level tuples."""
    if isinstance(ty, NoneType):
        return []
    if isinstance(ty, TupleType):
        return ty.element_types
    return [ty]


def row_to_hugr(row: TypeRow, ctx: ToHugrContext) -> ht.TypeRow:
    """Computes the Hugr representation of a type row."""
    return [ty.to_hugr(ctx) for ty in row]


def rows_to_hugr(rows: Sequence[TypeRow], ctx: ToHugrContext) -> list[ht.TypeRow]:
    """Computes the Hugr representation of a sequence of rows."""
    return [row_to_hugr(row, ctx) for row in rows]


def needs_adaptation(source: Type, target: Type) -> bool:
    """Whether two unifiable types differ in which function arguments are borrowed,
    including functions nested inside other types.

    Borrowed arguments are handed back as extra Hugr outputs, so if this returns
    `True`, values of the two types have different Hugr representations.
    """
    return _input_flag_differs(source, target, InputFlags.Inout)


def ownership_differs(source: Type, target: Type) -> bool:
    """Whether two unifiable types differ in which function arguments are `@owned`,
    including functions nested inside other types."""
    return _input_flag_differs(source, target, InputFlags.Owned)


def _input_flag_differs(source: Type, target: Type, flag: InputFlags) -> bool:
    """Whether a function input has the given flag in only one of two unifiable types,
    including functions nested inside other types."""
    match source, target:
        case FunctionType(), FunctionType():
            return any(
                (flag in s.flags) != (flag in t.flags)
                or _input_flag_differs(s.ty, t.ty, flag)
                for s, t in zip(source.inputs, target.inputs, strict=True)
            ) or _input_flag_differs(source.output, target.output, flag)
        case ParametrizedTypeBase(), ParametrizedTypeBase():
            return any(
                _input_flag_differs(s.ty, t.ty, flag)
                for s, t in zip(source.args, target.args, strict=True)
                if isinstance(s, TypeArg) and isinstance(t, TypeArg)
            )
    return False


def can_adapt_function(source: FunctionType, target: FunctionType) -> bool:
    """Whether a function of type `source` can be wrapped into one of type `target`
    that borrows its arguments differently.

    The wrapper calls the function and bridges the difference by copying or dropping
    arguments, so this is only possible if the arguments in question allow that.
    """
    if (
        source.parametrized
        or target.parametrized
        or len(source.inputs) != len(target.inputs)
    ):
        return False
    if (
        target.unitary_flags & source.unitary_flags != target.unitary_flags
        or source.comptime_args != target.comptime_args
    ):
        return False
    for src, dst in zip(source.inputs, target.inputs, strict=True):
        # Functions that are passed as arguments are only known at runtime, so they
        # can't be adapted themselves (see `adapt_function_value`).
        if needs_adaptation(src.ty, dst.ty):
            return False
        src_borrow = InputFlags.Inout in src.flags
        dst_borrow = InputFlags.Inout in dst.flags
        # Borrowing a consumed input leaves an extra output to discard. Calling
        # a consuming function from a borrow must retain a copy for write-back.
        if src_borrow != dst_borrow and (
            (src_borrow and not src.ty.droppable)
            or (dst_borrow and not src.ty.copyable)
        ):
            return False
        if (src.flags & InputFlags.Comptime) != (dst.flags & InputFlags.Comptime):
            return False
    # The same goes for returned functions.
    return not needs_adaptation(source.output, target.output)


def unify(s: Type, t: Type, subst: "Subst | None") -> "Subst | None":
    """Computes a most general unifier for two types or constants.

    Return a substitutions `subst` such that `s[subst] == t[subst]` or `None` if this
    not possible.
    """
    # Make sure that s and t are either both constants or both types
    if subst is None:
        return None
    match s, t:
        case ExistentialVar(id=s_id), ExistentialVar(id=t_id) if s_id == t_id:
            return subst
        case ExistentialTypeVar() as s_var, t:
            return _unify_type_var(s_var, t, subst)
        case s, ExistentialTypeVar() as t_var:
            return _unify_type_var(t_var, s, subst)
        case BoundVar(idx=s_idx), BoundVar(idx=t_idx) if s_idx == t_idx:
            return subst
        case NumericType(kind=s_kind), NumericType(kind=t_kind) if s_kind == t_kind:
            return subst
        case NoneType(), NoneType():
            return subst
        case FunctionType() as s, FunctionType() as t if s.params == t.params:
            if len(s.inputs) != len(t.inputs):
                return None
            for a, b in zip(s.inputs, t.inputs, strict=True):
                if a.ty.linear and b.ty.linear and a.flags != b.flags:
                    return None
            return _unify_args(s, t, subst)
        case TupleType() as s, TupleType() as t:
            return _unify_args(s, t, subst)
        case OpaqueType() as s, OpaqueType() as t if s.defn.id == t.defn.id:
            return _unify_args(s, t, subst)
        case StructType() as s, StructType() as t if s.defn.id == t.defn.id:
            return _unify_args(s, t, subst)
        case EnumType() as s, EnumType() as t if s.defn.id == t.defn.id:
            return _unify_args(s, t, subst)
        case _:
            return None


def unify_const(s: Const, t: Const, subst: "Subst | None") -> "Subst | None":
    if subst is None:
        return None

    if isinstance(s, ComptimeConstValue):
        s = s.try_resolve(require_monomorphization=True)
    if isinstance(t, ComptimeConstValue):
        t = t.try_resolve(require_monomorphization=True)

    match s, t:
        case ExistentialConstVar() as s_var, t:
            return _unify_const_var(s_var, t, subst)
        case s, ExistentialConstVar() as t_var:
            return _unify_const_var(t_var, s, subst)
        case ConstValue(value=c_value), ConstValue(value=d_value) if c_value == d_value:
            return subst
        case ConstValue(), ComptimeConstValue():
            return None
        case ComptimeConstValue(), ConstValue():
            return None
        case BoundVar(idx=s_idx), BoundVar(idx=t_idx) if s_idx == t_idx:
            return subst
        case _:
            return None


def _unify_type_var(var: ExistentialTypeVar, t: Type, subst: "Subst") -> "Subst | None":
    """Helper function for unification of type variables."""
    if var in subst:
        s = subst[var]
        assert is_type(s)
        return unify(s, t, subst)
    if isinstance(t, ExistentialTypeVar) and t in subst:
        s = subst[t]
        assert is_type(s)
        return unify(var, s, subst)
    if var in t.unsolved_vars:
        return None
    # Check that `t` implements all protocols required by `var`.
    if var.implements:
        for proto in var.implements:
            try:
                loc = DUMMY_SPAN  # We catch the error later so the span doesn't matter
                _, proto_subst = proto.check_implemented_by(t, loc)
                subst |= proto_subst
            except GuppyError:
                # At this point, we only use protocol checking to infer types. If the
                # protocol is not satisfied, we still keep going. The error will be
                # raised later when we check the inferred instantiation.
                pass
    return {var: t.substitute(subst), **subst}


def _unify_const_var(
    var: ExistentialConstVar, t: Const, subst: "Subst"
) -> "Subst | None":
    """Helper function for unification of const variables."""
    from guppylang_internals.tys.subst import Substituter

    subst = unify(var.ty, t.ty, subst)
    if subst is None:
        return None
    # Update the existential type variables according to subst
    var = replace(var, ty=var.ty.transform(Substituter(subst)))
    t = t.transform(Substituter(subst))
    if var in subst:
        return unify_const(cast("Const", subst[var]), t, subst)

    if var in t.unsolved_vars:
        return None
    return {var: t, **subst}


def _unify_args(
    s: ParametrizedType, t: ParametrizedType, subst: "Subst"
) -> "Subst | None":
    """Helper function for unification of type arguments of parameterized types."""
    if len(s.args) != len(t.args):
        return None
    for sa, ta in zip(s.args, t.args, strict=True):
        match sa, ta:
            case TypeArg(ty=sa_ty), TypeArg(ty=ta_ty):
                res = unify(sa_ty, ta_ty, subst)
                if res is None:
                    return None
                subst = res
            case ConstArg(const=sa_const), ConstArg(const=ta_const):
                res = unify_const(sa_const, ta_const, subst)
                if res is None:
                    return None
                subst = res
            case _:
                return None
    return subst


def unify_type_args(
    ss: Sequence[Argument], ts: Sequence[Argument], subst: "Subst | None"
) -> "Subst | None":
    for s, t in zip(ss, ts, strict=True):
        match s, t:
            case TypeArg(), TypeArg():
                subst = unify(s.ty, t.ty, subst)
            case ConstArg(), ConstArg():
                subst = unify_const(s.const, t.const, subst)
            case _:
                return None
    return subst


### Helpers for working with tuples of functions


def parse_function_tensor(ty: TupleType) -> list[FunctionType] | None:
    """Parses a nested tuple of function types into a flat list of functions."""
    result = []
    for el in ty.element_types:
        if isinstance(el, FunctionType):
            result.append(el)
        elif isinstance(el, FunctionDefType):
            result.append(el.sig)
        elif isinstance(el, TupleType):
            funcs = parse_function_tensor(el)
            if funcs:
                result.extend(funcs)
            else:
                return None
    return result


def function_tensor_signature(tys: list[FunctionType]) -> FunctionType:
    """Compute the combined function signature of a list of functions"""
    inputs: list[FuncInput] = []
    outputs: list[Type] = []
    for fun_ty in tys:
        assert not fun_ty.parametrized
        # Forget the function input names since they might be non-unique across the
        # tensored functions
        inputs.extend([replace(inp, name=None) for inp in fun_ty.inputs])
        outputs.extend(type_to_row(fun_ty.output))
    return FunctionType(inputs, row_to_type(outputs))
