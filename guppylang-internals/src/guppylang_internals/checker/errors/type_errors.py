from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property
from typing import TYPE_CHECKING, ClassVar

from guppylang_internals.diagnostic import Error, Help, Note

if TYPE_CHECKING:
    from guppylang_internals.definition.util import CheckedField
    from guppylang_internals.tys.const import Const
    from guppylang_internals.tys.param import TypeParam
    from guppylang_internals.tys.protocol import ProtocolInst
    from guppylang_internals.tys.ty import FunctionType, Type, UnitaryFlags


def _render_type_pair(first: Type, second: Type) -> tuple[str, str]:
    """Qualify colliding user-defined type names when modules disambiguate them."""
    from guppylang_internals.engine import DEF_STORE
    from guppylang_internals.tys.printing import TypePrinter

    first_printer = TypePrinter()
    second_printer = TypePrinter()
    plain = first_printer.visit(first), second_printer.visit(second)

    def_ids = {name: set(ids) for name, ids in first_printer.def_ids.items()}
    for name, ids in second_printer.def_ids.items():
        def_ids.setdefault(name, set()).update(ids)
    qualify = frozenset(name for name, ids in def_ids.items() if len(ids) > 1)
    if not qualify:
        return plain

    # Qualification must distinguish every definition sharing a colliding name.
    # Otherwise, keep the established plain rendering for the entire pair.
    for name in qualify:
        rendered_names = set()
        for def_id in def_ids[name]:
            frame = DEF_STORE.frames.get(def_id)
            module_name = frame.f_globals.get("__name__") if frame else None
            rendered_names.add(f"{module_name}.{name}" if module_name else name)
        if len(rendered_names) != len(def_ids[name]):
            return plain

    return (
        TypePrinter(qualify=qualify).visit(first),
        TypePrinter(qualify=qualify).visit(second),
    )


@dataclass(frozen=True)
class TypeMismatchError(Error):
    title: ClassVar[str] = "Type mismatch"
    span_label: ClassVar[str] = (
        "Expected {kind} of type `{rendered_expected}`, got `{rendered_actual}`"
    )

    expected: Type
    actual: Type
    kind: str = "expression"

    @cached_property
    def _rendered_type_pair(self) -> tuple[str, str]:
        return _render_type_pair(self.expected, self.actual)

    @property
    def rendered_expected(self) -> str:
        return self._rendered_type_pair[0]

    @property
    def rendered_actual(self) -> str:
        return self._rendered_type_pair[1]

    @dataclass(frozen=True)
    class CantInferParam(Note):
        message: ClassVar[str] = (
            "Couldn't infer an instantiation for type variable `?{type_var}` "
            "(higher-rank polymorphic types are not supported)"
        )
        type_var: str

    @dataclass(frozen=True)
    class CantInstantiateFreeVars(Note):
        message: ClassVar[str] = (
            "Can't instantiate parameter `{param}` with type `{illegal_inst}` "
            "containing free variables"
        )
        param: str
        illegal_inst: Type | Const


@dataclass(frozen=True)
class UnitaryFlagMismatchHint(Note):
    expected: UnitaryFlags
    actual: UnitaryFlags
    name: str

    @property
    def rendered_message(self) -> str:
        from guppylang_internals.tys.ty import UnitaryFlags

        if self.actual == UnitaryFlags.NoFlags:
            return (
                f"Function `{self.name}` is not {self.expected.context()}. Consider "
                f"declaring it with `{self.expected.hint_rendering()}` or adding "
                f"{self.expected.custom_hint_rendering()}"
            )
        missing = self.expected & ~self.actual
        return (
            f"Function `{self.name}` is only "
            f"{self.actual.context()}. Consider declaring it with "
            f"`{missing.hint_rendering()}` or adding "
            f"{missing.custom_hint_rendering()}"
        )


@dataclass(frozen=True)
class FunctionPointerNotModifiableHint(Note):
    message: ClassVar[str] = "Only statically known functions can be modified"


@dataclass(frozen=True)
class ConstMismatchError(Error):
    title: ClassVar[str] = "Value mismatch"
    span_label: ClassVar[str] = "Expected constant `{expected}`, got `{actual}`"

    expected: Const
    actual: Const


@dataclass(frozen=True)
class AssignFieldTypeMismatchError(Error):
    title: ClassVar[str] = "Type mismatch"
    span_label: ClassVar[str] = (
        "Cannot assign expression of type `{rendered_actual}` to field `{field.name}` "
        "of type `{rendered_field_type}`"
    )
    actual: Type
    field: CheckedField

    @cached_property
    def _rendered_type_pair(self) -> tuple[str, str]:
        return _render_type_pair(self.actual, self.field.ty)

    @property
    def rendered_actual(self) -> str:
        return self._rendered_type_pair[0]

    @property
    def rendered_field_type(self) -> str:
        return self._rendered_type_pair[1]


@dataclass(frozen=True)
class AssignSubscriptTypeMismatchError(Error):
    title: ClassVar[str] = "Type mismatch"
    span_label: ClassVar[str] = (
        "Cannot assign expression of type `{rendered_actual}` to array element of type "
        "`{rendered_expected}`"
    )
    actual: Type
    expected: Type

    @cached_property
    def _rendered_type_pair(self) -> tuple[str, str]:
        return _render_type_pair(self.actual, self.expected)

    @property
    def rendered_actual(self) -> str:
        return self._rendered_type_pair[0]

    @property
    def rendered_expected(self) -> str:
        return self._rendered_type_pair[1]


@dataclass(frozen=True)
class NonLinearInstantiateError(Error):
    title: ClassVar[str] = "Not defined for linear argument"
    span_label: ClassVar[str] = (
        "Cannot instantiate {expected} type parameter `{param.name}` in type "
        "`{func_ty}` with non-{expected} type `{ty}`"
    )
    param: TypeParam
    func_ty: FunctionType
    ty: Type

    @property
    def expected(self) -> str:
        return "copyable" if self.param.must_be_copyable else "droppable"


@dataclass(frozen=True)
class TypeParamBoundErrorNote(Note):
    message: ClassVar[str] = (
        "Cannot instantiate `{param.name} := {ty}` in `{func_ty}` since `{ty}` is not "
        "implicitly {bound}"
    )
    param: TypeParam
    func_ty: FunctionType
    ty: Type
    bound: str


@dataclass(frozen=True)
class TypeInferenceError(Error):
    title: ClassVar[str] = "Cannot infer type"
    span_label: ClassVar[str] = (
        "Cannot infer type variables in expression of type `{unsolved_ty}`"
    )
    unsolved_ty: Type


@dataclass(frozen=True)
class ParameterInferenceError(Error):
    title: ClassVar[str] = "Cannot infer generic parameter"
    span_label: ClassVar[str] = (
        "Cannot infer generic parameter `{param}` of this function"
    )
    param: str

    @dataclass(frozen=True)
    class SignatureHint(Note):
        message: ClassVar[str] = "Function signature is `{sig}`"
        sig: FunctionType


@dataclass(frozen=True)
class IllegalConstant(Error):
    title: ClassVar[str] = "Unsupported constant"
    span_label: ClassVar[str] = "Type `{python_ty.__name__}` is not supported"
    python_ty: type


@dataclass(frozen=True)
class ModuleMemberNotFoundError(Error):
    title: ClassVar[str] = "Not found in module"
    span_label: ClassVar[str] = "Module `{module_name}` has no member `{member}`"
    module_name: str
    member: str


@dataclass(frozen=True)
class StructImmutableError(Error):
    title: ClassVar[str] = "Immutable"
    span_label: ClassVar[str] = "Struct `{ty}` is immutable"
    ty: Type


@dataclass(frozen=True)
class AttributeNotFoundError(Error):
    title: ClassVar[str] = "Attribute not found"
    span_label: ClassVar[str] = "`{ty}` has no {element_name} `{attribute}`"
    ty: Type
    attribute: str
    is_enum_class: bool | None = None  # Used only when `ty` is an EnumType

    @property
    def element_name(self) -> str:
        from guppylang_internals.tys.ty import EnumType, StructType

        if isinstance(self.ty, StructType):
            return "field or method"
        elif isinstance(self.ty, EnumType):
            assert self.is_enum_class is not None
            if self.is_enum_class:
                return "variant"
            else:
                return "method"
        else:
            return "attribute"


@dataclass(frozen=True)
class InstanceMemberOnClassError(Error):
    title: ClassVar[str] = "Instance {member_kind} accessed on class"
    span_label: ClassVar[str] = (
        "`{attribute}` is an instance {member_kind} of `{ty_name}`, not a "
        "static {member_kind}"
    )
    ty_name: str
    attribute: str
    member_kind: str  # "method" or "field"


@dataclass(frozen=True)
class CallOnInstanceHelp(Help):
    message: ClassVar[str] = (
        "`{member_name}` is an instance {member_kind}. "
        "Maybe you meant to access it on an instance, e.g. `{example}`?"
    )
    member_kind: str  # "method" or "field"
    member_name: str
    example: str


@dataclass(frozen=True)
class UnaryOperatorNotDefinedError(Error):
    title: ClassVar[str] = "Operator not defined"
    span_label: ClassVar[str] = "Unary operator `{op}` not defined for `{ty}`"
    ty: Type
    op: str


@dataclass(frozen=True)
class BinaryOperatorNotDefinedError(Error):
    title: ClassVar[str] = "Operator not defined"
    span_label: ClassVar[str] = (
        "Binary operator `{op}` not defined for `{left_ty}` and `{right_ty}`"
    )
    left_ty: Type
    right_ty: Type
    op: str


@dataclass(frozen=True)
class BadProtocolError(Error):
    title: ClassVar[str] = "Not {is_not}"
    span_label: ClassVar[str] = "Expression of type `{ty}` is not {is_not}"
    ty: Type
    is_not: str

    @dataclass(frozen=True)
    class MethodMissing(Help):
        message: ClassVar[str] = "Implement missing method: `{method}: {signature}`"
        method: str
        signature: FunctionType

    @dataclass(frozen=True)
    class BadSignature(Help):
        message: ClassVar[str] = (
            "Fix signature of method `{ty}.{method}`:  Expected `{exp_signature}`, got "
            "`{act_signature}`"
        )
        ty: Type
        method: str
        exp_signature: FunctionType
        act_signature: FunctionType


@dataclass(frozen=True)
class MissingReturnValueError(Error):
    title: ClassVar[str] = "Missing return value"
    span_label: ClassVar[str] = "Expected return value of type `{ty}`"
    ty: Type


@dataclass(frozen=True)
class TypeApplyNotGenericError(Error):
    title: ClassVar[str] = "Not generic"
    span_label: ClassVar[str] = (
        "{thing} is not generic, so no type parameters can be provided"
    )
    func_name: str | None

    @property
    def thing(self) -> str:
        return f"`{self.func_name}`" if self.func_name else "This function"


@dataclass(frozen=True)
class NotCallableError(Error):
    title: ClassVar[str] = "Not callable"
    span_label: ClassVar[str] = "Expected a function, got expression of type `{actual}`"
    actual: Type


@dataclass(frozen=True)
class WrongNumberOfArgsError(Error):
    title: ClassVar[str] = ""  # Custom implementation in `rendered_title`
    expected: int
    actual: int
    detailed: bool = True
    is_type_apply: bool = False

    @property
    def rendered_title(self) -> str:
        return (
            f"Not enough {self.argument_kind}s"
            if self.expected > self.actual
            else f"Too many {self.argument_kind}s"
        )

    @property
    def argument_kind(self) -> str:
        return "type argument" if self.is_type_apply else "argument"

    @property
    def rendered_span_label(self) -> str:
        if not self.detailed:
            return f"Expected {self.expected}, got {self.actual}"
        diff = self.expected - self.actual
        if diff < 0:
            msg = f"Unexpected {self.argument_kind}"
            if diff < -1:
                msg += "s"
        else:
            msg = f"Missing {self.argument_kind}"
            if diff > 1:
                msg += "s"
        return f"{msg} (expected {self.expected}, got {self.actual})"

    @dataclass(frozen=True)
    class SignatureHint(Note):
        message: ClassVar[str] = "Function signature is `{sig}`"
        sig: FunctionType


@dataclass(frozen=True)
class WrongNumberOfUnpacksError(Error):
    title: ClassVar[str] = "{prefix} values to unpack"
    expected: int
    actual: int
    at_least: bool

    @property
    def prefix(self) -> str:
        return "Not enough" if self.expected > self.actual else "Too many"

    @property
    def rendered_span_label(self) -> str:
        diff = self.expected - self.actual
        if diff < 0:
            msg = "Unexpected assignment " + ("targets" if diff < -1 else "target")
            at_least = "at least " if self.at_least else ""
        else:
            msg = "Not enough assignment targets"
            assert not self.at_least
            at_least = ""
        return f"{msg} (expected {self.expected}, got {at_least}{self.actual})"


@dataclass(frozen=True)
class UnpackableError(Error):
    title: ClassVar[str] = "Unpackable"
    span_label: ClassVar[str] = "Expression of type `{ty}` cannot be unpacked"
    ty: Type

    @dataclass(frozen=True)
    class NonStaticIter(Note):
        message: ClassVar[str] = (
            "Unpacking of iterable types like `{ty}` is only allowed if the number of "
            "items yielded by the iterator is statically known. This is not the case "
            "for `{ty}`."
        )


@dataclass(frozen=True)
class StarredTupleUnpackError(Error):
    title: ClassVar[str] = "Invalid starred unpacking"
    span_label: ClassVar[str] = (
        "Expression of type `{ty}` cannot be collected into a starred assignment since "
        "the yielded items have different types"
    )
    ty: Type


@dataclass(frozen=True)
class AssignNonPlaceHelp(Help):
    message: ClassVar[str] = (
        "Consider assigning this value to a local variable first before assigning the "
        "field `{field.name}`"
    )
    field: CheckedField


@dataclass(frozen=True)
class ArrayComprUnknownSizeError(Error):
    title: ClassVar[str] = "Array comprehension with nonstatic size"
    span_label: ClassVar[str] = "Cannot infer the size of this array comprehension ..."

    @dataclass(frozen=True)
    class IfGuard(Note):
        span_label: ClassVar[str] = "since it depends on this condition"

    @dataclass(frozen=True)
    class DynamicIterator(Note):
        span_label: ClassVar[str] = (
            "since the number of elements yielded by this iterator is not statically "
            "known"
        )


@dataclass(frozen=True)
class EmptyArrayCopyableError(Error):
    title: ClassVar[str] = "Copyable elements"
    span_label: ClassVar[str] = (
        "`empty_array` cannot be used with copyable element type `{ty}`"
    )
    ty: Type

    @dataclass(frozen=True)
    class Explanation(Note):
        message: ClassVar[str] = (
            "Only arrays with non-copyable elements can be created empty. Consider "
            "constructing the array directly, e.g. via an array comprehension."
        )


@dataclass(frozen=True)
class TupleIndexOutOfBoundsError(Error):
    title: ClassVar[str] = "Tuple index out of bounds"
    span_label: ClassVar[str] = (
        "Tuple index `{index}` is out of bounds for tuple of size `{size}`"
    )
    index: int
    size: int


@dataclass(frozen=True)
class IntOverflowError(Error):
    title: ClassVar[str] = "Integer {over_under}flow"
    span_label: ClassVar[str] = (
        "Value does not fit into a {bits}-bit {signed_unsigned} integer"
    )
    signed: bool
    bits: int
    is_underflow: bool

    @property
    def over_under(self) -> str:
        return "under" if self.is_underflow else "over"

    @property
    def signed_unsigned(self) -> str:
        return "signed" if self.signed else "unsigned"


@dataclass(frozen=True)
class KindMismatch(Error):
    title: ClassVar[str] = "Kind mismatch"
    span_label: ClassVar[str] = (
        "`{arg}` is the wrong kind for param `{param}`. Expected a `{expected}` arg"
    )
    arg: str
    param: str
    expected: str


@dataclass(frozen=True)
class ProtocolMemberMissing(Error):
    title: ClassVar[str] = "Protocol member implementation missing"
    span_label: ClassVar[str] = (
        "Type `{impl_name}` does not have required method `{member_name}` of "
        "protocol `{proto_name}`"
    )
    impl_name: str
    proto_name: str
    member_name: str


@dataclass(frozen=True)
class DoesntImplementProtocol(Error):
    title: ClassVar[str] = "Missing protocol implementation"
    span_label: ClassVar[str] = "Type `{ty}` does not implement protocol `{protocol}`"
    ty: str
    protocol: str


@dataclass(frozen=True)
class AmbiguousProtocol(Error):
    title: ClassVar[str] = "Ambiguous protocol implementation"
    span_label: ClassVar[str] = (
        "There's more than one way for `{ty}` to implement protocol `{protocol}`"
    )
    ty: str
    protocol: str


@dataclass(frozen=True)
class FirstArgNotProtocol(Error):
    title: ClassVar[str] = "Misplaced self arg in protocol method"
    span_label: ClassVar[str] = (
        "First argument of a protocol method should have type `{protocol}`"
    )
    protocol: str


@dataclass(frozen=True)
class CouldntInferProtoArgs(Error):
    title: ClassVar[str] = "Couldn't infer arguments to protocol"
    span_label: ClassVar[str] = "Couldn't infer arguments to protocol `{protocol}`"
    protocol: str

    @dataclass(frozen=True)
    class UnresolvedArg(Note):
        span_label: ClassVar[str] = "Couldn't infer argument `{arg}`"
        arg: str


@dataclass(frozen=True)
class SignatureDoesntMatchProto(Error):
    title: ClassVar[str] = "Signature in implementation doesn't match protocol"
    span_label: ClassVar[str] = (
        "Type signature of method `{method}` differs from that required by protocol"
    )
    method: str

    @dataclass(frozen=True)
    class SigMismatch(Note):
        message: ClassVar[str] = (
            "Protocol `{protocol}` requires method `{method}` to have type signature:"
            "\n    `{required_sig}`"
            "\nbut got actual type signature:"
            "\n    `{actual_sig}`"
        )
        protocol: ProtocolInst
        required_sig: FunctionType
        actual_sig: FunctionType


@dataclass(frozen=True)
class DontUseProtocolSugar(Error):
    title: ClassVar[str] = "Protocol not allowed to be used as a type"
    span_label: ClassVar[str] = (
        "Protocols are not allowed to be used as types in struct fields. Consider"
        " adding a parameter to the struct definition, with `{proto}` as a bound."
    )
    proto: str


@dataclass(frozen=True)
class DontReturnProtocol(Error):
    title: ClassVar[str] = "Protocols are not allowed as return types"
    span_label: ClassVar[str] = (
        "`{proto}` is a protocol, which is not allowed as a return type"
    )
    proto: str

    @dataclass(frozen=True)
    class FunctionInsteadOfCallable(Help):
        message: ClassVar[str] = "Consider returning a `Function` type instead"
