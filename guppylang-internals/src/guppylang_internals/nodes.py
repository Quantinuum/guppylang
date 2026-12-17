"""Custom AST nodes used by Guppy"""

import ast
from collections.abc import Iterable, Mapping
from enum import Enum
from typing import TYPE_CHECKING, Any, assert_never

from guppylang_internals.ast_util import AstNode, set_location_from
from guppylang_internals.definition.common import DefId
from guppylang_internals.definition.value import CallableDef
from guppylang_internals.engine import ENGINE
from guppylang_internals.span import Span, to_span
from guppylang_internals.tys import Effect
from guppylang_internals.tys.const import BoundConstVar, Const
from guppylang_internals.tys.subst import Inst
from guppylang_internals.tys.ty import (
    FunctionType,
    NestedFunctionDefType,
    StructType,
    TupleType,
    Type,
    UnitaryFlags,
)

if TYPE_CHECKING:
    from guppylang_internals.cfg.cfg import CFG
    from guppylang_internals.checker.cfg_checker import CheckedCFG
    from guppylang_internals.checker.core import Place, Variable
    from guppylang_internals.definition.util import CheckedField


class PlaceNode(ast.expr):
    place: "Place"

    _fields = ("place",)

    def __init__(self, place: "Place") -> None:
        super().__init__()
        self.place = place

    # See MakeIter for explanation
    __reduce__ = object.__reduce__
    __reduce_ex__ = object.__reduce_ex__


class CoercedAssign(ast.expr):
    """An assignment target with a conversion applied to its incoming value.

    The conversion only refers to ``tmp_rhs_var``, whose value is supplied by the
    assignment compiler. Only the real destination is an AST child: assignment
    target traversals must not treat the synthetic conversion input as a user
    variable read or an additional target. The compiler handles the conversion
    explicitly after binding the incoming wire.
    """

    target: PlaceNode
    coerced_value: ast.expr
    tmp_rhs_var: PlaceNode

    _fields = ("target",)

    def __init__(
        self, target: PlaceNode, coerced_value: ast.expr, tmp_rhs_var: PlaceNode
    ) -> None:
        super().__init__()
        self.target = target
        self.coerced_value = coerced_value
        self.tmp_rhs_var = tmp_rhs_var

    __reduce__ = object.__reduce__
    __reduce_ex__ = object.__reduce_ex__


class GlobalName(ast.Name):
    id: str
    def_id: "DefId"

    _fields = (
        "id",
        "def_id",
    )
    _field_types = getattr(ast.Name, "_field_types", {}) | {
        "def_id": "DefId",
    }

    def __init__(self, id: str, def_id: "DefId") -> None:
        # Python 3.15 validates subclass-defined AST fields in the base constructor,
        # but typeshed still exposes `ast.Name.__init__` without custom kwargs.
        super().__init__(id=id, def_id=def_id)  # type: ignore[call-arg]
        self.id = id
        self.def_id = def_id

    # See MakeIter for explanation
    __reduce__ = object.__reduce__
    __reduce_ex__ = object.__reduce_ex__


class DummyGenericParamValue(ast.Name):
    """Dummy node that is inserted for uses of generic const parameters as values.

    Note that this node is only used during the first parametric check of generic
    functions where all const type parameters are treated as opaque values. When
    checking the concrete monomorphic instantiations that are used in the final program,
    these dummy nodes will never be emitted.
    """

    id: str
    var: BoundConstVar

    _fields = (
        "id",
        "var",
    )
    _field_types = getattr(ast.Name, "_field_types", {}) | {
        "var": BoundConstVar,
    }

    def __init__(self, id: str, var: BoundConstVar) -> None:
        super().__init__(id=id, var=var)  # type: ignore[call-arg]
        self.id = id
        self.var = var

    # See MakeIter for explanation
    __reduce__ = object.__reduce__
    __reduce_ex__ = object.__reduce_ex__


class FunctionCoercion(ast.expr):
    """Adapts a function to a type that borrows its arguments differently.

    `func` must refer to the function by name, since the adapter emitted by the
    compiler calls it directly. See `guppylang_internals.tys.ty.needs_adaptation`.
    """

    _fields = ("func",)

    def __init__(self, func: ast.expr, source: FunctionType, target: FunctionType):
        super().__init__()
        self.func = func
        self.source_ty = source
        self.target_ty = target

    __reduce__ = object.__reduce__
    __reduce_ex__ = object.__reduce_ex__


class LocalCall(ast.expr):
    func: ast.expr
    args: list[ast.expr]

    _fields = (
        "func",
        "args",
    )

    def __init__(self, func: ast.expr, args: list[ast.expr]) -> None:
        super().__init__()
        self.func = func
        self.args = args

    # See MakeIter for explanation
    __reduce__ = object.__reduce__
    __reduce_ex__ = object.__reduce_ex__


class GlobalCall(ast.expr):
    def_id: DefId  # Allows deep-copying, whereas storing the CallableDef wouldn't
    args: list[ast.expr]
    type_args: Inst  # Inferred type arguments

    _fields = (
        "def_id",
        "args",
        "type_args",
    )

    @property
    def defn(self) -> CallableDef:
        defn = ENGINE.get_parsed(self.def_id)
        assert isinstance(defn, CallableDef)
        return defn

    def __init__(
        self, defn: CallableDef, args: list[ast.expr], type_args: Inst
    ) -> None:
        super().__init__()
        self.def_id = defn.id
        self.args = args
        self.type_args = type_args

    # See MakeIter for explanation
    __reduce__ = object.__reduce__
    __reduce_ex__ = object.__reduce_ex__


class TensorCall(ast.expr):
    """A call to a tuple of functions. Behaves like a local call, but more
    unpacking of tuples is required at compilation"""

    func: ast.expr
    args: list[ast.expr]
    tensor_ty: FunctionType

    _fields = (
        "func",
        "args",
        "tensor_ty",
    )

    def __init__(
        self, func: ast.expr, args: list[ast.expr], tensor_ty: FunctionType
    ) -> None:
        super().__init__()
        self.func = func
        self.args = args
        self.tensor_ty = tensor_ty

    # See MakeIter for explanation
    __reduce__ = object.__reduce__
    __reduce_ex__ = object.__reduce_ex__


class TypeApply(ast.expr):
    value: ast.expr
    inst: Inst

    _fields = (
        "value",
        "inst",
    )

    def __init__(self, value: ast.expr, inst: Inst) -> None:
        super().__init__()
        self.value = value
        self.inst = inst

    # See MakeIter for explanation
    __reduce__ = object.__reduce__
    __reduce_ex__ = object.__reduce_ex__


class PartialApply(ast.expr):
    """A partial function application.

    This node is emitted when methods are loaded as values, since this requires
    partially applying the `self` argument.
    """

    func: ast.expr
    args: list[ast.expr]

    _fields = (
        "func",
        "args",
    )

    def __init__(self, func: ast.expr, args: list[ast.expr]) -> None:
        super().__init__()
        self.func = func
        self.args = args

    # See MakeIter for explanation
    __reduce__ = object.__reduce__
    __reduce_ex__ = object.__reduce_ex__


class FieldAccessAndDrop(ast.expr):
    """A field access on a struct, dropping all the remaining other fields."""

    value: ast.expr
    struct_ty: "StructType"
    field: "CheckedField"

    _fields = (
        "value",
        "struct_ty",
        "field",
    )

    def __init__(
        self, value: ast.expr, struct_ty: "StructType", field: "CheckedField"
    ) -> None:
        super().__init__()
        self.value = value
        self.struct_ty = struct_ty
        self.field = field

    # See MakeIter for explanation
    __reduce__ = object.__reduce__
    __reduce_ex__ = object.__reduce_ex__


class SubscriptAccessAndDrop(ast.expr):
    """A subscript element access on an object, dropping all the remaining items."""

    item: "Variable"
    item_expr: ast.expr
    getitem_expr: ast.expr
    original_expr: ast.Subscript

    _fields = ("item", "item_expr", "getitem_expr", "original_expr")

    def __init__(
        self,
        item: "Variable",
        item_expr: ast.expr,
        getitem_expr: ast.expr,
        original_expr: ast.Subscript,
    ) -> None:
        super().__init__()
        self.item = item
        self.item_expr = item_expr
        self.getitem_expr = getitem_expr
        self.original_expr = original_expr

    # See MakeIter for explanation
    __reduce__ = object.__reduce__
    __reduce_ex__ = object.__reduce_ex__


class TupleAccessAndDrop(ast.expr):
    """A subscript element access on a tuple, dropping all the remaining items."""

    value: ast.expr
    tuple_ty: TupleType
    index: int

    _fields = ("value", "tuple_ty", "index")

    def __init__(self, value: ast.expr, tuple_ty: TupleType, index: int) -> None:
        super().__init__()
        self.value = value
        self.tuple_ty = tuple_ty
        self.index = index

    # See MakeIter for explanation
    __reduce__ = object.__reduce__
    __reduce_ex__ = object.__reduce_ex__


class MakeIter(ast.expr):
    """Creates an iterator using the `__iter__` magic method.

    This node is inserted in `for` loops and list comprehensions.
    """

    value: ast.expr
    unwrap_size_hint: bool

    # Node that triggered the creation of this iterator. For example, a for loop stmt.
    # It is not mentioned in `_fields` so that it is not visible to AST visitors
    origin_node: ast.AST

    _fields = ("value",)

    def __init__(
        self, value: ast.expr, origin_node: ast.AST, unwrap_size_hint: bool = True
    ) -> None:
        super().__init__()
        self.value = value
        self.origin_node = origin_node
        self.unwrap_size_hint = unwrap_size_hint

    # Needed for the deepcopy to work correctly, ast.AST's deepcopy logic
    # reconstructs nodes using _fields only.
    # If you store extra attributes or rely overwriting the __init__,
    # deepcopy will crash with a constructor mismatch.
    # Overriding __reduce__ forces deepcopy to copy the instance dictionary instead
    __reduce_ex__ = object.__reduce_ex__
    __reduce__ = object.__reduce__


class IterNext(ast.expr):
    """Obtains the next element of an iterator using the `__next__` magic method.

    This node is inserted in `for` loops and list comprehensions.
    """

    value: ast.expr

    _fields = ("value",)

    def __init__(self, value: ast.expr) -> None:
        super().__init__()
        self.value = value

    # See MakeIter for explanation
    __reduce__ = object.__reduce__
    __reduce_ex__ = object.__reduce_ex__


class DesugaredGenerator(ast.expr):
    """A single desugared generator in a list comprehension.

    Stores assignments of the original generator targets as well as dummy variables for
    the iterator and hasnext test.
    """

    iter_assign: ast.Assign
    next_call: ast.expr
    iter: ast.expr
    target: ast.expr
    ifs: list[ast.expr]

    used_outer_places: "list[Place]"

    _fields = (
        "iter_assign",
        "next_call",
        "iter",
        "target",
        "ifs",
    )

    def __init__(
        self,
        iter_assign: ast.Assign,
        next_call: ast.expr,
        iter: ast.expr,
        target: ast.expr,
        ifs: list[ast.expr],
        used_outer_places: "list[Place]",
    ) -> None:
        super().__init__()
        self.iter_assign = iter_assign
        self.next_call = next_call
        self.iter = iter
        self.target = target
        self.ifs = ifs
        self.used_outer_places = used_outer_places

    # See MakeIter for explanation
    __reduce__ = object.__reduce__
    __reduce_ex__ = object.__reduce_ex__


class DesugaredGeneratorExpr(ast.expr):
    """A desugared generator expression."""

    elt: ast.expr
    generators: list[DesugaredGenerator]

    _fields = (
        "elt",
        "generators",
    )

    def __init__(self, elt: ast.expr, generators: list[DesugaredGenerator]) -> None:
        super().__init__()
        self.elt = elt
        self.generators = generators

    # See MakeIter for explanation
    __reduce__ = object.__reduce__
    __reduce_ex__ = object.__reduce_ex__


class DesugaredListComp(ast.expr):
    """A desugared list comprehension."""

    elt: ast.expr
    generators: list[DesugaredGenerator]

    _fields = (
        "elt",
        "generators",
    )

    def __init__(self, elt: ast.expr, generators: list[DesugaredGenerator]) -> None:
        super().__init__()
        self.elt = elt
        self.generators = generators

    # See MakeIter for explanation
    __reduce__ = object.__reduce__
    __reduce_ex__ = object.__reduce_ex__


class DesugaredArrayComp(ast.expr):
    """A desugared array comprehension."""

    elt: ast.expr
    generator: DesugaredGenerator
    length: Const
    elt_ty: Type

    _fields = (
        "elt",
        "generator",
        "length",
        "elt_ty",
    )

    def __init__(
        self, elt: ast.expr, generator: DesugaredGenerator, length: Const, elt_ty: Type
    ) -> None:
        super().__init__()
        self.elt = elt
        self.generator = generator
        self.length = length
        self.elt_ty = elt_ty

    # See MakeIter for explanation
    __reduce__ = object.__reduce__
    __reduce_ex__ = object.__reduce_ex__


class ComptimeExpr(ast.expr):
    """A compile-time evaluated `py(...)` expression."""

    value: ast.expr

    _fields = ("value",)

    def __init__(self, value: ast.expr) -> None:
        super().__init__()
        self.value = value

    # See MakeIter for explanation
    __reduce__ = object.__reduce__
    __reduce_ex__ = object.__reduce_ex__


class AbortKind(Enum):
    ExitShot = 0  # Exit the current shot
    Panic = 1  # Panic the program ending all shots

    @property
    def op_name(self) -> str:
        match self:
            case AbortKind.ExitShot:
                return "exit"
            case AbortKind.Panic:
                return "panic"
            case _:
                assert_never(self)

    @property
    def effects(self) -> Iterable[Effect]:
        match self:
            case AbortKind.ExitShot:
                return [Effect.OUTPUT]
            case AbortKind.Panic:
                return [Effect.PANIC]
            case _:
                assert_never(self)


class AbortExpr(ast.expr):
    """A `panic(msg, *args)` or `exit(msg, *args)` expression ."""

    kind: AbortKind
    signal: ast.expr
    msg: ast.expr
    values: list[ast.expr]

    _fields = ("kind", "signal", "msg", "values")

    def __init__(
        self, kind: AbortKind, signal: ast.expr, msg: ast.expr, values: list[ast.expr]
    ) -> None:
        super().__init__()
        self.kind = kind
        self.signal = signal
        self.msg = msg
        self.values = values

    # See MakeIter for explanation
    __reduce__ = object.__reduce__
    __reduce_ex__ = object.__reduce_ex__


class BarrierExpr(ast.expr):
    """A `barrier(*args)` expression."""

    args: list[ast.expr]
    func_ty: FunctionType
    _fields = ("args", "func_ty")

    def __init__(self, args: list[ast.expr], func_ty: FunctionType) -> None:
        super().__init__()
        self.args = args
        self.func_ty = func_ty

    # See MakeIter for explanation
    __reduce__ = object.__reduce__
    __reduce_ex__ = object.__reduce_ex__


class StateOutputExpr(ast.expr):
    """A `state_output(tag, *args)` expression."""

    tag_value: Const
    tag_expr: ast.expr
    args: list[ast.expr]
    func_ty: FunctionType
    #: Array length in case this is an array output, otherwise `None`
    array_len: Const | None
    _fields = ("tag_value", "tag_expr", "args", "func_ty", "has_array_input")

    def __init__(
        self,
        tag_value: Const,
        tag_expr: ast.expr,
        args: list[ast.expr],
        func_ty: FunctionType,
        array_len: Const | None,
    ) -> None:
        super().__init__()
        self.tag_value = tag_value
        self.tag_expr = tag_expr
        self.args = args
        self.func_ty = func_ty
        self.array_len = array_len

    # See MakeIter for explanation
    __reduce__ = object.__reduce__
    __reduce_ex__ = object.__reduce_ex__


AnyCall = LocalCall | GlobalCall | TensorCall | BarrierExpr | StateOutputExpr


class InoutReturnSentinel(ast.expr):
    """An invisible expression corresponding to an implicit use of borrowed vars
    whenever a function returns."""

    var: "Place | str"

    _fields = ("var",)

    def __init__(self, var: "Place | str") -> None:
        super().__init__()
        self.var = var

    # See MakeIter for explanation
    __reduce__ = object.__reduce__
    __reduce_ex__ = object.__reduce_ex__


class UnpackPattern(ast.expr):
    """The LHS of an unpacking assignment like `a, *bs, c = ...` or
    `[a, *bs, c] = ...`."""

    #: Patterns occurring on the left of the starred target
    left: list[ast.expr]

    #: The starred target or `None` if there is none
    starred: ast.expr | None

    #: Patterns occurring on the right of the starred target. This will be an empty list
    #: if there is no starred target
    right: list[ast.expr]

    _fields = ("left", "starred", "right")

    def __init__(
        self, left: list[ast.expr], starred: ast.expr | None, right: list[ast.expr]
    ) -> None:
        super().__init__()
        self.left = left
        self.starred = starred
        self.right = right

    # See MakeIter for explanation
    __reduce__ = object.__reduce__
    __reduce_ex__ = object.__reduce_ex__


class TupleUnpack(ast.expr):
    """The LHS of an unpacking assignment of a tuple."""

    #: The (possibly starred) unpacking pattern
    pattern: UnpackPattern

    _fields = ("pattern",)

    def __init__(self, pattern: UnpackPattern) -> None:
        super().__init__()
        self.pattern = pattern

    # See MakeIter for explanation
    __reduce__ = object.__reduce__
    __reduce_ex__ = object.__reduce_ex__


class ArrayUnpack(ast.expr):
    """The LHS of an unpacking assignment of an array."""

    #: The (possibly starred) unpacking pattern
    pattern: UnpackPattern

    #: Length of the array
    length: int

    #: Element type of the array
    elt_type: Type

    _fields = ("pattern",)

    def __init__(self, pattern: UnpackPattern, length: int, elt_type: Type) -> None:
        super().__init__()
        self.pattern = pattern
        self.length = length
        self.elt_type = elt_type

    # See MakeIter for explanation
    __reduce__ = object.__reduce__
    __reduce_ex__ = object.__reduce_ex__


class IterableUnpack(ast.expr):
    """The LHS of an unpacking assignment of an iterable type."""

    #: The (possibly starred) unpacking pattern
    pattern: UnpackPattern

    #: Comprehension that collects the RHS iterable into an array
    compr: DesugaredArrayComp

    #: Dummy variable that the RHS should be bound to. This variable is referenced in
    #: `compr`
    rhs_var: PlaceNode

    # Don't mention the comprehension in _fields to avoid visitors recursing it
    _fields = ("pattern",)

    def __init__(
        self, pattern: UnpackPattern, compr: DesugaredArrayComp, rhs_var: PlaceNode
    ) -> None:
        super().__init__()
        self.pattern = pattern
        self.compr = compr
        self.rhs_var = rhs_var

    # See MakeIter for explanation
    __reduce__ = object.__reduce__
    __reduce_ex__ = object.__reduce_ex__


#: Any unpacking operation.
AnyUnpack = TupleUnpack | ArrayUnpack | IterableUnpack


class NestedFunctionDef(ast.FunctionDef):
    cfg: "CFG"
    ty: FunctionType
    docstring: str | None

    _fields = (*ast.FunctionDef._fields, "docstring")
    _field_types = getattr(ast.FunctionDef, "_field_types", {}) | {
        "docstring": str | None,
    }

    def __init__(self, cfg: "CFG", ty: FunctionType, *args: Any, **kwargs: Any) -> None:
        kwargs.setdefault("docstring", None)
        super().__init__(*args, **kwargs)
        self.cfg = cfg
        self.ty = ty

    # See MakeIter for explanation
    __reduce__ = object.__reduce__
    __reduce_ex__ = object.__reduce_ex__


class CheckedNestedFunctionDef(ast.FunctionDef):
    def_id: "DefId"
    cfg: "CheckedCFG[Place]"
    ty: FunctionType

    #: Mapping from names to variables captured by this function, together with an AST
    #: node witnessing a use of the captured variable in the function body.
    captured: Mapping[str, tuple["Variable", AstNode]]

    def __init__(
        self,
        def_id: "DefId",
        cfg: "CheckedCFG[Place]",
        ty: FunctionType,
        captured: Mapping[str, tuple["Variable", AstNode]],
        *args: Any,
        **kwargs: Any,
    ) -> None:
        super().__init__(*args, **kwargs)
        self.def_id = def_id
        self.cfg = cfg
        self.ty = ty
        self.captured = captured

    @property
    def def_ty(self) -> NestedFunctionDefType:
        """The definition-specific type of this function as a local value."""
        return NestedFunctionDefType(self.def_id)

    # See MakeIter for explanation
    __reduce__ = object.__reduce__
    __reduce_ex__ = object.__reduce_ex__


class Dagger(ast.expr):
    """The dagger modifier"""

    def __init__(self, node: ast.expr) -> None:
        super().__init__()
        set_location_from(self, node)

    # See MakeIter for explanation
    __reduce__ = object.__reduce__
    __reduce_ex__ = object.__reduce_ex__


class Control(ast.Call):
    """The control modifier"""

    ctrl: list[ast.expr]
    qubit_num: int | Const | None

    _fields = (
        "func",
        "args",
        "keywords",
        "ctrl",
    )
    _field_types = getattr(ast.Call, "_field_types", {}) | {
        "ctrl": list[ast.expr],
    }

    def __init__(self, node: ast.Call, ctrl: list[ast.expr]) -> None:
        super().__init__(
            func=node.func,
            args=node.args,
            keywords=node.keywords,
            ctrl=ctrl,
        )  # type: ignore[call-arg]
        set_location_from(self, node)
        self.ctrl = ctrl
        self.qubit_num = None

    # See MakeIter for explanation
    __reduce__ = object.__reduce__
    __reduce_ex__ = object.__reduce_ex__


class Power(ast.expr):
    """The power modifier"""

    iter: ast.expr

    _fields = ("iter",)

    def __init__(self, node: ast.expr, iter: ast.expr) -> None:
        super().__init__()
        set_location_from(self, node)
        self.iter = iter

    # See MakeIter for explanation
    __reduce__ = object.__reduce__
    __reduce_ex__ = object.__reduce_ex__


Modifier = Dagger | Control | Power


class Modifiers:
    """Collects modifiers from a `with` block and derives their UnitaryFlags."""

    dagger: list[Dagger]
    control: list[Control]
    power: list[Power]

    def __init__(self) -> None:
        self.dagger = []
        self.control = []
        self.power = []

    def push(self, modifier: Modifier) -> None:
        if isinstance(modifier, Dagger):
            self.dagger.append(modifier)
        elif isinstance(modifier, Control):
            self.control.append(modifier)
        else:
            assert isinstance(modifier, Power)
            self.power.append(modifier)

    def has_dagger(self) -> bool:
        return len(self.dagger) % 2 == 1

    def has_control(self) -> bool:
        return any(len(c.ctrl) > 0 for c in self.control)

    def has_power(self) -> bool:
        return len(self.power) > 0

    def flags(self) -> UnitaryFlags:
        result = UnitaryFlags.NoFlags
        if self.has_dagger():
            result |= UnitaryFlags.Dagger
        if self.has_control():
            result |= UnitaryFlags.Control
        return result


class ModifiedBlock(ast.With):
    """Node representing an unchecked `with` block

    parameters:
    - `cfg`: the CFG of the body of the block
    - `modifiers`: the modifiers of the block
    - `first_modifier_node`: the AST node of the first modifier, used in error reporting
    - `accumulated_flags`: the UnitaryFlags accumulated from outer modified blocks
    - `original_ast_body`: the original AST body of the block, used for checking that
      the body does not contain any invalid statements. Is expected to beNone if the
      block does not have the Dagger modifier since in that case it is not needed
    """

    cfg: "CFG"
    modifiers: Modifiers
    first_modifier_node: ast.expr
    accumulated_flags: UnitaryFlags
    original_ast_body: list[ast.stmt] | None

    def __init__(
        self,
        cfg: "CFG",
        modifiers: "Modifiers",
        first_modifier_node: ast.expr,
        accumulated_flags: UnitaryFlags,
        original_ast_body: list[ast.stmt] | None,
        *args: Any,
        **kwargs: Any,
    ) -> None:
        super().__init__(*args, **kwargs)
        self.cfg = cfg
        self.modifiers = modifiers
        self.first_modifier_node = first_modifier_node
        self.accumulated_flags = accumulated_flags
        self.original_ast_body = original_ast_body

    @property
    def dagger(self) -> list[Dagger]:
        return self.modifiers.dagger

    @property
    def control(self) -> list[Control]:
        return self.modifiers.control

    @property
    def power(self) -> list[Power]:
        return self.modifiers.power

    # See MakeIter for explanation
    __reduce__ = object.__reduce__
    __reduce_ex__ = object.__reduce_ex__

    def has_dagger(self) -> bool:
        return self.modifiers.has_dagger()

    def has_control(self) -> bool:
        return self.modifiers.has_control()

    def has_power(self) -> bool:
        return self.modifiers.has_power()

    def span_ctxt_manager(self) -> Span:
        return Span(
            to_span(self.items[0].context_expr).start,
            to_span(self.items[-1].context_expr).end,
        )


class CheckedModifiedBlock(ast.With):
    cfg: "CheckedCFG[Place]"

    #: The type of the body of With block.
    ty: FunctionType
    #: Mapping from the names of the body inputs to the captured places. These are
    #: either variables or struct field projections of variables.
    captured: Mapping[str, tuple["Place", AstNode]]
    modifiers: Modifiers

    def __init__(
        self,
        cfg: "CheckedCFG[Place]",
        ty: FunctionType,
        captured: Mapping[str, tuple["Place", AstNode]],
        modifiers: Modifiers,
        *args: Any,
        **kwargs: Any,
    ) -> None:
        super().__init__(*args, **kwargs)
        self.cfg = cfg
        self.ty = ty
        self.captured = captured
        self.modifiers = modifiers

    @property
    def dagger(self) -> list[Dagger]:
        return self.modifiers.dagger

    @property
    def control(self) -> list[Control]:
        return self.modifiers.control

    @property
    def power(self) -> list[Power]:
        return self.modifiers.power

    # See MakeIter for explanation
    __reduce__ = object.__reduce__
    __reduce_ex__ = object.__reduce_ex__

    def has_dagger(self) -> bool:
        return self.modifiers.has_dagger()

    def has_control(self) -> bool:
        return self.modifiers.has_control()

    def has_power(self) -> bool:
        return self.modifiers.has_power()
