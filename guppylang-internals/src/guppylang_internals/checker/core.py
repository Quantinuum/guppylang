import ast
import copy
import itertools
from collections.abc import Hashable, Iterable, Iterator
from dataclasses import dataclass, field, replace
from functools import cache, cached_property
from types import FrameType
from typing import (
    TYPE_CHECKING,
    Any,
    NamedTuple,
    assert_never,
    overload,
)

from guppylang_internals.ast_util import AstNode, name_nodes_in_ast
from guppylang_internals.checker.modifier import (
    NO_CALL_MODIFIERS,
    ModifierContext,
)
from guppylang_internals.definition.common import (
    DefId,
    Definition,
    ParsedDef,
)
from guppylang_internals.engine import BUILTIN_DEFS, DEF_STORE, ENGINE, MonoDefId
from guppylang_internals.error import InternalGuppyError, RequiresMonomorphizationError
from guppylang_internals.frame_util import FrameSnapshot
from guppylang_internals.tys.arg import Argument, ConstArg, TypeArg
from guppylang_internals.tys.const import (
    BoundConstVar,
    ComptimeConstValue,
    ConstValue,
    ExistentialConstVar,
)
from guppylang_internals.tys.ty import (
    InputFlags,
    StructType,
    Type,
)

if TYPE_CHECKING:
    from guppylang_internals.definition.util import CheckedField
    from guppylang_internals.tys.parsing import TypeParsingCtx


_RESERVED_KEYWORDS = frozenset({"comptime", "py", "dagger", "control", "power"})


#: A "place" is a description for a storage location of a local value that users
#: can refer to in their program.
#:
#: Roughly, these are values that can be lowered to a static wire within the Hugr
#: representation. The most basic example of a place is a single local variable. Beyond
#: that, we also treat some projections of local variables (e.g. nested struct field
#: accesses) as places.
#:
#: All places are equipped with a unique id, a type and an optional definition AST
#: location. During linearity checking, they are tracked separately.
type Place = "Variable | FieldAccess | SubscriptAccess | TupleAccess"

#: Unique identifier for a `Place`.
type PlaceId = "Variable.Id | FieldAccess.Id | SubscriptAccess.Id | TupleAccess.Id"


@dataclass(frozen=True)
class Variable:
    """A place identifying a local variable."""

    name: str
    ty: Type
    defined_at: AstNode | None
    flags: InputFlags = InputFlags.NoFlags

    # Remember if a variable is a function input. This way, we can e.g. suggest to add a
    # `@comptime` annotation to users when appropriate
    is_func_input: bool = field(default=False, kw_only=True)

    @dataclass(frozen=True)
    class Id:
        """Identifier for variable places."""

        name: str

    @cached_property
    def id(self) -> "Variable.Id":
        """The unique `PlaceId` identifier for this place."""
        return Variable.Id(self.name)

    @cached_property
    def root(self) -> "Variable":
        """The root variable of this place."""
        return self

    @property
    def describe(self) -> str:
        """A human-readable description of this place for error messages."""
        return f"Variable `{self}`"

    def __str__(self) -> str:
        """String representation of this place."""
        return self.name

    def replace_defined_at(self, node: AstNode | None) -> "Variable":
        """Returns a new `Variable` instance with an updated definition location."""
        return replace(self, defined_at=node)

    def add_flags(self, flags: InputFlags) -> "Variable":
        """Returns a new `Variable` instance with added flags."""
        return replace(self, flags=self.flags | flags)

    def remove_flags(self, flags: InputFlags) -> "Variable":
        """Returns a new `Variable` instance with removed flags"""
        return replace(self, flags=self.flags & ~flags)


@dataclass(frozen=True, kw_only=True)
class ComptimeVariable(Variable):
    """A place identifying a variable that is passed from a compile-time context."""

    # Store the static value of the variable.
    static_value: Any

    def __deepcopy__(self, memo: dict[int, Any]) -> "ComptimeVariable":
        # Copy checker data while preserving the referenced Python runtime value.
        # Values that define a custom __getattr__ that in turn access internal fields
        # (such as `GuppyStructObject`) would recurse infinitely on completely
        # uninitialized objects (such as those produced by the standard deepcopy
        # strategy). We avoid this entirely by not even trying to copy the value, even
        # though this might be slightly unsafe as we are not guaranteed the Python value
        # is immutable. However, we should not mutate the value in place anyway since it
        # is supplied by the user and mutation would not be very nice ...
        return replace(
            self,
            ty=copy.deepcopy(self.ty, memo),
            defined_at=copy.deepcopy(self.defined_at, memo),
        )


@dataclass(frozen=True)
class FieldAccess:
    """A place identifying a field access on a local struct."""

    parent: Place
    field: "CheckedField"
    exact_defined_at: AstNode | None

    @dataclass(frozen=True)
    class Id:
        """Identifier for field places."""

        parent: PlaceId
        field: str

    def __post_init__(self) -> None:
        # Check that the field access is consistent
        assert self.struct_ty.field_dict[self.field.name] == self.field

    @cached_property
    def id(self) -> "FieldAccess.Id":
        """The unique `PlaceId` identifier for this place."""
        return FieldAccess.Id(self.parent.id, self.field.name)

    @cached_property
    def root(self) -> "Variable":
        """The root variable of this place."""
        return self.parent.root

    @property
    def ty(self) -> Type:
        """The type of this place."""
        return self.field.ty

    @cached_property
    def struct_ty(self) -> StructType:
        """The type of the struct whose field is accessed."""
        assert isinstance(self.parent.ty, StructType)
        return self.parent.ty

    @cached_property
    def defined_at(self) -> AstNode | None:
        """Optional location where this place was last assigned to."""
        return self.exact_defined_at or self.parent.defined_at

    @cached_property
    def describe(self) -> str:
        """A human-readable description of this place for error messages."""
        return f"Field `{self}`"

    def __str__(self) -> str:
        """String representation of this place."""
        return f"{self.parent}.{self.field.name}"

    def replace_defined_at(self, node: AstNode | None) -> "FieldAccess":
        """Returns a new `FieldAccess` instance with an updated definition location."""
        return replace(self, exact_defined_at=node)


class SetitemCall(NamedTuple):
    """
    Represents a `__setitem__` call for assigning values to array elements.

    Holds the expression corresponding to the `__setitem__` call and the variable
    holding the value to be written to the subscript.
    """

    #: Expression corresponding to the `__setitem__` call.
    call: ast.expr

    #: Variable holding the value that should be written to the subscript.
    #: This variable *must be* assigned before compiling the call!
    value_var: Variable


@dataclass(frozen=True)
class SubscriptAccess:
    """A place identifying a subscript `place[item]` access."""

    parent: Place
    item: Variable
    ty: Type
    item_expr: ast.expr
    getitem_call: ast.expr | None = None
    setitem_call: SetitemCall | None = None

    @dataclass(frozen=True)
    class Id:
        """Identifier for subscript places."""

        parent: PlaceId
        item: Variable.Id

    @cached_property
    def id(self) -> "SubscriptAccess.Id":
        """The unique `PlaceId` identifier for this place."""
        return SubscriptAccess.Id(self.parent.id, self.item.id)

    @cached_property
    def defined_at(self) -> AstNode | None:
        """Optional location where this place was last assigned to."""
        return self.parent.defined_at

    @cached_property
    def root(self) -> "Variable":
        """The root variable of this place."""
        return self.parent.root

    @property
    def describe(self) -> str:
        """A human-readable description of this place for error messages."""
        return f"Subscript `{self}`"

    def __str__(self) -> str:
        """String representation of this place."""
        return f"{self.parent}[...]"


def contains_subscript(place: Place) -> SubscriptAccess | None:
    """Checks if a place contains a subscript access and returns the rightmost one."""
    while not isinstance(place, Variable):
        if isinstance(place, SubscriptAccess):
            return place
        place = place.parent
    return None


@dataclass(frozen=True)
class TupleAccess:
    """A place identifying an index access on a tuple."""

    parent: Place
    elem_ty: Type
    index: int
    exact_defined_at: AstNode | None

    @dataclass(frozen=True)
    class Id:
        """Identifier for tuple places."""

        parent: PlaceId
        index: int

    @cached_property
    def id(self) -> "TupleAccess.Id":
        """The unique `PlaceId` identifier for this place."""
        return TupleAccess.Id(self.parent.id, self.index)

    @cached_property
    def root(self) -> "Variable":
        """The root variable of this place."""
        return self.parent.root

    @property
    def ty(self) -> Type:
        """The type of this place."""
        return self.elem_ty

    @cached_property
    def defined_at(self) -> AstNode | None:
        """Optional location where this place was last assigned to."""
        return self.exact_defined_at or self.parent.defined_at

    @cached_property
    def describe(self) -> str:
        """A human-readable description of this place for error messages."""
        return f"Tuple index `{self}`"

    def __str__(self) -> str:
        """String representation of this place."""
        return f"{self.parent}[{self.index}]"

    def replace_defined_at(self, node: AstNode | None) -> "TupleAccess":
        """Returns a new `TupleAccess` instance with an updated definition location."""
        return replace(self, exact_defined_at=node)


@dataclass(frozen=True)
class PythonObject:
    """Wrapper around an arbitrary Python object.

    Used to distinguish between Guppy definitions and other values when looking up
    object from the enclosing Python scope by name.
    """

    obj: Any


class Globals:
    """Wrapper around the Python scope in which a Guppy definition was defined.

    Gives access to the other globals that are in scope for that definition.
    """

    f_locals: dict[str, Any]
    f_globals: dict[str, Any]
    f_builtins: dict[str, Any]
    frame: FrameType | FrameSnapshot

    def __init__(self, frame: FrameType | FrameSnapshot) -> None:
        self.frame = frame
        self.f_locals = frame.f_locals
        self.f_globals = frame.f_globals
        self.f_builtins = frame.f_builtins

    @staticmethod
    @cache
    def builtin_defs() -> dict[str, Definition]:
        import guppylang.std.builtins
        from guppylang.defs import GuppyDefinition

        return BUILTIN_DEFS | {
            name: val.wrapped
            for name, val in guppylang.std.builtins.__dict__.items()
            if isinstance(val, GuppyDefinition)
        }

    def __contains__(self, item: DefId | str) -> bool:
        match item:
            case DefId() as def_id:
                return def_id in DEF_STORE.raw_defs
            case str(x):
                return (
                    x in self.builtin_defs()
                    or x in self.f_locals
                    or x in self.f_globals
                )
            case x:
                return assert_never(x)

    @overload
    def __getitem__(self, item: DefId) -> ParsedDef: ...

    @overload
    def __getitem__(self, item: str) -> "ParsedDef | PythonObject": ...

    def __getitem__(self, item: DefId | str) -> "ParsedDef | PythonObject":
        from guppylang.defs import GuppyDefinition

        match item:
            case DefId() as def_id:
                return ENGINE.get_parsed(def_id)
            case str(name):
                if name in self.f_locals:
                    val = self.f_locals[name]
                    if isinstance(val, GuppyDefinition):
                        return ENGINE.get_parsed(val.id)
                    # Before falling back to returning the Python object, check if we
                    # have defined the name as a builtin
                    elif name in self.builtin_defs():
                        defn = self.builtin_defs()[name]
                        return ENGINE.get_parsed(defn.id)
                    else:
                        return PythonObject(val)
                elif name in self.f_globals:
                    val = self.f_globals[name]
                    if isinstance(val, GuppyDefinition):
                        return ENGINE.get_parsed(val.id)
                    # Before falling back to returning the Python object, check if we
                    # have defined the name as a builtin
                    elif name in self.builtin_defs():
                        defn = self.builtin_defs()[name]
                        return ENGINE.get_parsed(defn.id)
                    else:
                        return PythonObject(val)
                elif name in self.builtin_defs():
                    defn = self.builtin_defs()[name]
                    return ENGINE.get_parsed(defn.id)
                else:
                    raise InternalGuppyError(f"Cannot find definition `{name}`")
            case x:
                return assert_never(x)


@dataclass
class Locals[VId: Hashable, V]:
    """Scoped mapping from program variable ids to the corresponding program variable.

    Depending on which checking phase we are in (type checking or linearity checking),
    we use this either as a mapping from strings to `Variable`s or as a mapping from
    `PlaceId`s to `Place`s.
    """

    vars: dict[VId, V]
    parent_scope: "Locals[VId, V] | None" = None

    def __getitem__(self, item: VId) -> V:
        if item not in self.vars and self.parent_scope:
            return self.parent_scope[item]

        return self.vars[item]

    def __setitem__(self, key: VId, value: V) -> None:
        self.vars[key] = value

    def __iter__(self) -> Iterator[VId]:
        parent_iter = iter(self.parent_scope) if self.parent_scope else iter(())
        return itertools.chain(iter(self.vars), parent_iter)

    def __contains__(self, item: VId) -> bool:
        return (item in self.vars) or (
            self.parent_scope is not None and item in self.parent_scope
        )

    def __copy__(self) -> "Locals[VId, V]":
        # Make a copy of the var map so that mutating the copy doesn't
        # mutate our variable mapping
        return Locals(self.vars.copy(), copy.copy(self.parent_scope))

    def keys(self) -> set[VId]:
        parent_keys = self.parent_scope.keys() if self.parent_scope else set()
        return parent_keys | self.vars.keys()

    def values(self) -> Iterable[V]:
        parent_values = (
            iter(self.parent_scope.values()) if self.parent_scope else iter(())
        )
        return itertools.chain(self.vars.values(), parent_values)

    def items(self) -> Iterable[tuple[VId, V]]:
        parent_items = (
            iter(self.parent_scope.items()) if self.parent_scope else iter(())
        )
        return itertools.chain(self.vars.items(), parent_items)


class Context(NamedTuple):
    """The type checking context."""

    globals: Globals
    locals: Locals[str, Variable]
    generic_param_inst: dict[str, Argument]

    """If not None, the call graph node for the function being checked, which also
    stores the effect constraints that function calls in this context must respect,
    together with the AST node that gives rise to said constraint."""
    current_caller: MonoDefId | None = None

    #: Active modifiers the function is being called with
    modifier_ctx: ModifierContext = NO_CALL_MODIFIERS

    #: Whether the code being checked is inside a `control` block or the body of a
    #: function with quantum inputs or outputs (or nested in such code). Operations like
    #: `global_phase` are only allowed in such scopes, since modifiers are only applied
    #: to quantum code. `None` means this depends on how the generic parameters of the
    #: function are instantiated.
    quantum_scope: bool | None = False

    #: All names that are local to the current function, including names that are not
    #: defined on the current control-flow path.
    local_names: frozenset[str] = frozenset()

    @property
    def reserved_keywords(self) -> frozenset[str]:
        """Names that Guppy handles as special syntax."""
        return _RESERVED_KEYWORDS

    def is_reserved_keyword(self, name: str) -> bool:
        """Whether `name` is handled as special syntax by Guppy."""
        return name in self.reserved_keywords

    def is_reserved_keyword_standin(self, name: str, value: Any) -> bool:
        """Whether `value` is the importable Python stand-in for `name`."""
        if not self.is_reserved_keyword(name):
            return False
        import guppylang.std.lang as lang

        return value is getattr(lang, name)

    def is_reserved_keyword_overwritten(self, name: str) -> bool:
        """Whether a reserved keyword has been shadowed in this context.

        The importable objects in `guppylang.std.lang` are only Python stand-ins for
        Guppy's special syntax, so importing one of them does not count as shadowing.
        """
        if not self.is_reserved_keyword(name):
            return False
        if name in self.local_names:
            return True
        if name not in self.globals:
            return False
        match self.globals[name]:
            case PythonObject(obj=value):
                return not self.is_reserved_keyword_standin(name, value)
            case Definition():
                return True

    @property
    def parsing_ctx(self) -> "TypeParsingCtx":
        """A type parsing context derived from this checking context."""
        from guppylang_internals.tys.parsing import TypeParsingCtx

        return TypeParsingCtx(self.globals, param_inst=self.generic_param_inst)


class DummyEvalDict(dict[str, Any]):
    """A custom dict that can be passed to `eval` to give better error messages.
    This class is used to implement the `py(...)` expression. If the user tries to
    access a Guppy variable in the Python context, we give an informative error message.
    """

    ctx: Context
    node: ast.expr

    @dataclass
    class GuppyVarUsedError(BaseException):
        """Error that is raised when the user tries to access a Guppy variable."""

        var: str
        node: ast.Name | None

    @dataclass
    class GuppyTypeVarUsedError(BaseException):
        """Error that is raised when the user tries to access a Guppy type variable."""

        var: str
        node: ast.Name | None

    @dataclass
    class UnboundGenericVarUsedError(BaseException):
        """Error that is raised when the user tries to access a generic type variable
        that is not bound in the current function."""

        var: str
        node: ast.Name | None

    class UnsolvedExistentialError(BaseException):
        """Error that is raised when the user tries to access a generic const variable
        that has not been solved yet.

        This can only happen when we're evaluating comptime expressions inside function
        signatures during type inference.
        """

    def __init__(self, ctx: Context, node: ast.expr):
        super().__init__(**(ctx.globals.f_globals | ctx.globals.f_locals))
        self.ctx = ctx
        self.node = node

    def _check_item(self, key: str) -> None:
        # Catch the user trying to access Guppy variables
        if key in self.ctx.locals:
            # Find the name node in the AST where the usage occurs
            n = next((n for n in name_nodes_in_ast(self.node) if n.id == key), None)
            raise self.GuppyVarUsedError(key, n)

    def __getitem__(self, key: str) -> Any:
        self._check_item(key)
        if key in self.ctx.generic_param_inst:
            match self.ctx.generic_param_inst[key]:
                case ConstArg(const=ConstValue(value=v)):
                    return v
                case ConstArg(const=BoundConstVar()):
                    raise RequiresMonomorphizationError
                case ConstArg(const=ExistentialConstVar()):
                    raise DummyEvalDict.UnsolvedExistentialError
                case ConstArg(const=ComptimeConstValue()):
                    raise RequiresMonomorphizationError
                case TypeArg():
                    # We cannot return values of type variables since we don't have a
                    # comptime representation of types yet.
                    # TODO: Return the instantiated type here once we have a runtime
                    #  representation of Guppy types.
                    node = next(
                        (n for n in name_nodes_in_ast(self.node) if n.id == key), None
                    )
                    raise DummyEvalDict.GuppyTypeVarUsedError(key, node)

        from guppylang.defs import GuppyTypeVarDefinition

        value = super().__getitem__(key)
        if isinstance(value, GuppyTypeVarDefinition):
            # This means the user tried to refer to a type variable that is not declared
            # by the function
            node = next((n for n in name_nodes_in_ast(self.node) if n.id == key), None)
            raise DummyEvalDict.UnboundGenericVarUsedError(key, node)
        return value

    def __delitem__(self, key: str) -> None:
        self._check_item(key)
        super().__delitem__(key)

    def __contains__(self, key: object) -> bool:
        if isinstance(key, str) and (
            key in self.ctx.locals or key in self.ctx.generic_param_inst
        ):
            return True
        return super().__contains__(key)
