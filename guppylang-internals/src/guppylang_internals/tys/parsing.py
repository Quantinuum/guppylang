import ast
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from types import ModuleType
from typing import TYPE_CHECKING, Any, ClassVar, Literal, TypeVar, cast

from guppylang_internals.ast_util import (
    AstNode,
    set_location_from,
    shift_loc,
)
from guppylang_internals.cfg.builder import is_comptime_expression
from guppylang_internals.checker.core import Context, Globals, Locals, PythonObject
from guppylang_internals.checker.errors.generic import ExpectedError, UnsupportedError
from guppylang_internals.checker.errors.type_errors import (
    DontReturnProtocol,
    DontUseProtocolSugar,
)
from guppylang_internals.definition.common import DefId, Definition
from guppylang_internals.definition.parameter import ParamDef
from guppylang_internals.definition.ty import TypeDef
from guppylang_internals.diagnostic import Error
from guppylang_internals.engine import ENGINE
from guppylang_internals.error import GuppyError, RequiresMonomorphizationError
from guppylang_internals.tys.arg import Argument, ConstArg, TypeArg
from guppylang_internals.tys.builtin import (
    CallableProtocolDef,
    CallableProtocolInst,
    FunctionTypeDef,
    ModifiableFunctionProtocolDef,
    ModifiableFunctionProtocolInst,
    SelfTypeDef,
    bool_type,
)
from guppylang_internals.tys.const import ComptimeConstValue, ConstValue
from guppylang_internals.tys.errors import (
    ComptimeArgShadowError,
    FlagNotAllowedError,
    FreeTypeVarError,
    FunctionTypeComptimeError,
    HigherKindedTypeVarError,
    IllegalPythonTypeArgError,
    InvalidFlagError,
    InvalidFunctionTypeError,
    InvalidTypeArgError,
    InvalidTypeError,
    LinearComptimeError,
    LinearConstParamError,
    ModuleMemberNotFoundError,
    NonLinearOwnedError,
    SelfTyNotInMethodError,
    WrongNumberOfTypeArgsError,
)
from guppylang_internals.tys.param import ConstParam, Parameter, TypeParam
from guppylang_internals.tys.protocol import ProtocolInst
from guppylang_internals.tys.ty import (
    ExistentialTypeVar,
    FuncInput,
    FunctionType,
    InputFlags,
    NoneType,
    NumericType,
    TupleType,
    Type,
    UnitaryFlags,
)

if TYPE_CHECKING:
    from guppylang_internals.definition.protocol import ParsedProtocolDef


@dataclass(frozen=True)
class UnrecognisedBound(Error):
    title: ClassVar[str] = "Unrecognised Bound"
    span_label: ClassVar[str] = "Unrecognised type `{ty}` as type bound."
    ty: str


@dataclass(frozen=True)
class IncompatibleCallableBounds(Error):
    title: ClassVar[str] = "Incompatible callable bounds"
    span_label: ClassVar[str] = (
        "Expected callable signature `{expected}`, got `{actual}`"
    )
    expected: FunctionType
    actual: FunctionType


@dataclass(frozen=True)
class TypeParsingCtx:
    """Context for parsing types from AST nodes."""

    #: The globals variable context
    globals: Globals

    #: The available type parameters indexed by name
    param_var_mapping: dict[str, Parameter] = field(default_factory=dict)

    #: Type parameters that are bound to concrete arguments
    param_inst: Mapping[str, Argument] = field(default_factory=dict)

    #: Whether a previously unseen type parameters is allowed to be bound (i.e. is
    #: allowed to be added to `param_var_mapping`
    allow_free_vars: bool = field(default=False, kw_only=True)

    #: When parsing types in the signature or body of a method, we also need access to
    #: the type this method belongs to in order to resolve `Self` annotations.
    self_ty: Type | None = field(default=None, kw_only=True)

    #: Allow protocols to be referred to by name as syntactic sugar for creating a bound
    #: variable that implements the protocol and referencing that.
    #: This is disallowed in struct fields.
    disallow_protocol_types: bool = field(default=False, kw_only=True)

    #: Whether the type we're parsing is a return type
    is_output: bool = field(default=False, kw_only=True)

    #: Whether we're currently parsing a global function signature
    is_signature: DefId | None = field(default=None, kw_only=True)


def arg_from_ast(node: AstNode, ctx: TypeParsingCtx) -> Argument:
    """Turns an AST expression into an argument."""
    from guppylang_internals.checker.cfg_checker import VarNotDefinedError

    # A single (possibly qualified) identifier
    if defn := try_parse_defn(node, ctx):
        return _arg_from_instantiated_defn(defn, [], node, ctx)

    # An identifier referring to a quantified variable
    if isinstance(node, ast.Name):
        if node.id in ctx.param_inst:
            return ctx.param_inst[node.id]
        if node.id in ctx.param_var_mapping:
            return ctx.param_var_mapping[node.id].to_bound()
        if node.id in ctx.globals:
            defn_or_python_obj = ctx.globals[node.id]
            if isinstance(defn_or_python_obj, PythonObject):
                return check_comptime_value(defn_or_python_obj.obj, node)

        raise GuppyError(VarNotDefinedError(node, node.id))

    # A parametrised type, e.g. `list[??]`
    if isinstance(node, ast.Subscript) and (defn := try_parse_defn(node.value, ctx)):
        arg_nodes = (
            node.slice.elts if isinstance(node.slice, ast.Tuple) else [node.slice]
        )
        return _arg_from_instantiated_defn(defn, arg_nodes, node, ctx)

    # We allow tuple types to be written as `(int, bool)`
    if isinstance(node, ast.Tuple):
        ty = TupleType([type_from_ast(el, ctx) for el in node.elts])
        return TypeArg(ty)

    # Literals
    if isinstance(node, ast.Constant):
        match node.value:
            # `None` is represented as a `ast.Constant` node with value `None`
            case None:
                return TypeArg(NoneType())
            case bool(v):
                return ConstArg(ConstValue(bool_type(), v))
            # Integer literals are turned into nat args.
            # TODO: To support int args, we need proper inference logic here
            #   See https://github.com/quantinuum/guppylang/issues/1030
            case int(v) if v >= 0:
                nat_ty = NumericType(NumericType.Kind.Nat)
                return ConstArg(ConstValue(nat_ty, v))
            case float(v):
                float_ty = NumericType(NumericType.Kind.Float)
                return ConstArg(ConstValue(float_ty, v))
            # String literals are ignored for now since they could also be stringified
            # types.
            # TODO: To support string args, we need proper inference logic here
            #   See https://github.com/quantinuum/guppylang/issues/1030
            case str(_):
                pass

    # Comptime-expressions can also be used to specify static numbers
    if comptime_expr := is_comptime_expression(node):
        from guppylang_internals.checker.expr_checker import eval_comptime_expr

        param_inst = dict(ctx.param_inst) | {
            x: param.to_bound() for x, param in ctx.param_var_mapping.items()
        }
        try:
            v = eval_comptime_expr(
                comptime_expr, Context(ctx.globals, Locals({}), param_inst)
            )
        except RequiresMonomorphizationError:
            # If we're checking a function body, we can reraise and wait for the
            # monomorphisation
            if not ctx.is_signature:
                raise
            # When parsing signatures, we need to encode it as a `ComptimeConstValue`
            ty = ExistentialTypeVar.fresh("T", True, True)
            params = sorted(ctx.param_var_mapping.values(), key=lambda param: param.idx)
            return ConstArg(
                ComptimeConstValue(
                    ty,
                    comptime_expr,
                    params,
                    [None] * len(ctx.param_var_mapping),
                    ctx.is_signature,
                )
            )
        return check_comptime_value(v, node)

    # Finally, we also support delayed annotations in strings
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        node = _parse_delayed_annotation(node.value, node)
        return arg_from_ast(node, ctx)

    raise GuppyError(InvalidTypeArgError(node))


def check_comptime_value(v: Any, node: AstNode) -> Argument:
    """Checks if a Python value is a valid type argument."""
    if isinstance(v, int):
        nat_ty = NumericType(NumericType.Kind.Nat)
        return ConstArg(ConstValue(nat_ty, v))
    else:
        err = IllegalPythonTypeArgError(node, v)
        if isinstance(v, TypeVar):
            # Users coming from Python may try to use a regular `typing.TypeVar`
            err.add_sub_diagnostic(
                IllegalPythonTypeArgError.UseTypeParamSyntax(None, v.__name__)
            )
        raise GuppyError(err)


def try_parse_defn(node: AstNode, ctx: TypeParsingCtx) -> Definition | None:
    """Tries to parse a (possibly qualified) name into a global definition."""
    from guppylang.defs import GuppyDefinition

    from guppylang_internals.checker.cfg_checker import VarNotDefinedError
    from guppylang_internals.definition.protocol import ParsedProtocolDef

    match node:
        case ast.Name(id=x):
            if x not in ctx.globals:
                return None
            defn = ctx.globals[x]
            if isinstance(defn, PythonObject):
                return None
            if ctx.disallow_protocol_types and isinstance(defn, ParsedProtocolDef):
                raise GuppyError(DontUseProtocolSugar(node, node.id))
            return defn
        case ast.Attribute(value=ast.Name(id=module_name) as value, attr=x):
            if module_name not in ctx.globals:
                raise GuppyError(VarNotDefinedError(value, module_name))
            match ctx.globals[module_name]:
                case PythonObject(ModuleType() as module):
                    if x in module.__dict__:
                        val = module.__dict__[x]
                        if isinstance(val, GuppyDefinition):
                            return cast("Definition", ENGINE.get_parsed(val.id))
                    raise GuppyError(
                        ModuleMemberNotFoundError(node, module.__name__, x)
                    )
                case _:
                    raise GuppyError(ExpectedError(value, "a module"))
        case _:
            return None


def _arg_from_instantiated_defn(
    defn: Definition, arg_nodes: list[ast.expr], node: AstNode, ctx: TypeParsingCtx
) -> Argument:
    """Parses a globals definition with type args into an argument."""
    from guppylang_internals.definition.protocol import ParsedProtocolDef, ProtocolDef

    if ctx.is_output and isinstance(defn, ProtocolDef):
        err = DontReturnProtocol(node, defn.name)
        if isinstance(defn, CallableProtocolDef):
            err.add_sub_diagnostic(DontReturnProtocol.FunctionInsteadOfCallable(None))
        raise GuppyError(err)

    match defn:
        # Special cases for the `Function` type
        case FunctionTypeDef(name=name):
            return TypeArg(_parse_function_type(arg_nodes, node, ctx, name))
        # Special cases for the `Callable` protocol
        case CallableProtocolDef():
            sig = _parse_function_type(arg_nodes, node, ctx, "Callable")
            proto_inst = CallableProtocolInst(sig)
            param = TypeParam(
                len(ctx.param_var_mapping),
                name=str(proto_inst),
                must_be_copyable=True,
                must_be_droppable=True,
                must_implement=[proto_inst],
            )
            # Create a fresh parameter to take this `Callable` protocol bound.
            # If we see another callable in the signature, we *don't* want it to resolve
            # to this one.
            # Hence, the key here is assumed to be unique, which is assumed because we
            # don't otherwise have numerals as param vars.
            ctx.param_var_mapping[str(len(ctx.param_var_mapping))] = param
            return param.to_bound()
        # Special case for the `Unitary`, `Controllable`, and `Daggerable` protocols
        case ModifiableFunctionProtocolDef(flags=flags):
            sig = _parse_function_type(arg_nodes, node, ctx, flags.callable_name())
            proto_inst = ModifiableFunctionProtocolInst(sig.with_unitary_flags(flags))
            param = TypeParam(
                len(ctx.param_var_mapping),
                name=str(proto_inst),
                must_be_copyable=True,
                must_be_droppable=True,
                must_implement=[proto_inst],
            )
            # See comment in the `CallableProtocolDef` above.
            ctx.param_var_mapping[str(len(ctx.param_var_mapping))] = param
            return param.to_bound()
        # Special case for the `Self` type
        case SelfTypeDef():
            self_ty = _parse_self_type(arg_nodes, node, ctx)
            return TypeArg(self_ty)
        # Either a defined type (e.g. `int`, `bool`, ...)
        case TypeDef() as defn:
            args = [arg_from_ast(arg_node, ctx) for arg_node in arg_nodes]
            ty = defn.check_instantiate(args, node)
            return TypeArg(ty)
        # Or a parameter (e.g. `T`, `n`, ...)
        case ParamDef() as defn:
            # We don't allow parametrised variables like `T[int]`
            if arg_nodes:
                raise GuppyError(HigherKindedTypeVarError(node, defn))
            if defn.name in ctx.param_inst:
                return ctx.param_inst[defn.name]
            if defn.name not in ctx.param_var_mapping:
                if ctx.allow_free_vars:
                    ctx.param_var_mapping[defn.name] = defn.to_param(
                        len(ctx.param_var_mapping)
                    )
                else:
                    raise GuppyError(FreeTypeVarError(node, defn))
            return ctx.param_var_mapping[defn.name].to_bound()
        # Or a protocol in which case we need to desugar the annotation to a parameter
        # (e.g. `x: "MyProto"` to `[MyProto: "MyProto"]`and `x: MyProto`)
        case ParsedProtocolDef() as defn:
            return _arg_from_proto(defn, arg_nodes, node, ctx)
        case defn:
            raise GuppyError(ExpectedError(node, "a type", got=str(defn)))


def _arg_from_proto(
    proto_defn: "ParsedProtocolDef",
    arg_nodes: list[ast.expr],
    node: AstNode,
    ctx: TypeParsingCtx,
) -> Argument:
    """Parses a protocol definition with type args into an argument."""
    proto_args = [arg_from_ast(arg_node, ctx) for arg_node in arg_nodes]
    inst = proto_defn.check_instantiate(proto_args, node)
    if proto_defn.name in ctx.param_var_mapping:
        param = ctx.param_var_mapping[proto_defn.name]
    else:
        param = TypeParam(
            len(ctx.param_var_mapping),
            proto_defn.name,
            must_be_copyable=False,
            must_be_droppable=False,
            must_implement=[inst],
        )
        # Create a fresh parameter to represent this protocol bound. If we see another
        # instance of the bound in the type signature, we *don't* want it to resolve to
        # this one.
        # Hence, the key here is assumed to be unique, which is assumed because we don't
        # otherwise have numerals as param vars.
        ctx.param_var_mapping[str(len(ctx.param_var_mapping))] = param
    return param.to_bound()


def _parse_delayed_annotation(ast_str: str, node: ast.Constant) -> ast.expr:
    """Parses a delayed type annotation in a string."""
    try:
        [stmt] = ast.parse(ast_str).body
        if not isinstance(stmt, ast.Expr):
            raise GuppyError(InvalidTypeError(node))
        set_location_from(stmt, loc=node)
        shift_loc(
            stmt,
            delta_lineno=node.lineno - 1,  # -1 since lines start at 1
            delta_col_offset=node.col_offset + 1,  # +1 to remove the `"`
        )
    except (SyntaxError, ValueError):
        raise GuppyError(InvalidTypeError(node)) from None
    else:
        return stmt.value


def annotation_nodes(node: ast.expr) -> Iterator[ast.expr]:
    """Iterates over all the Guppy type annotations (recursively) contained in the given
    expression. Parses delayed annotations, and does not recurse into comptime
    expressions."""
    if is_comptime_expression(node):
        return

    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        node = _parse_delayed_annotation(node.value, node)

    yield node
    for child in ast.iter_child_nodes(node):
        if isinstance(child, ast.expr):
            yield from annotation_nodes(child)


def _parse_function_type(
    args: list[ast.expr],
    loc: AstNode,
    ctx: TypeParsingCtx,
    kind: Literal["Function", "Unitary", "Daggerable", "Controllable", "Callable"],
    flags: UnitaryFlags = UnitaryFlags.NoFlags,
) -> FunctionType:
    """Helper function to parse a `Function[[<arguments>], <return type>]` type."""
    err = InvalidFunctionTypeError(loc, kind)
    if len(args) != 2:
        raise GuppyError(err)
    [inputs, output] = args
    if not isinstance(inputs, ast.List):
        raise GuppyError(err)
    inputs = [parse_function_arg_annotation(inp, None, ctx) for inp in inputs.elts]
    output = type_from_ast(output, replace(ctx, is_output=True))

    return FunctionType(inputs, output, unitary_flags=flags)


def _parse_self_type(args: list[ast.expr], loc: AstNode, ctx: TypeParsingCtx) -> Type:
    """Helper function to parse a `Self` type.

    Returns the actual type `Self` refers to or emits a user error if we're not inside
    a method.
    """
    if ctx.self_ty is None:
        raise GuppyError(SelfTyNotInMethodError(loc))

    # We don't allow specifying generic arguments of `Self`. This matches the behaviour
    # of Python.
    if args:
        raise GuppyError(WrongNumberOfTypeArgsError(loc, 0, len(args), "Self"))
    return ctx.self_ty


def parse_function_arg_annotation(
    annotation: ast.expr, name: str | None, ctx: TypeParsingCtx
) -> FuncInput:
    """Parses an annotation in the input of a function type."""
    ty, flags = type_with_flags_from_ast(annotation, ctx)
    return check_function_arg(ty, flags, annotation, name, ctx)


def check_function_arg(
    ty: Type, flags: InputFlags, loc: AstNode, name: str | None, ctx: TypeParsingCtx
) -> FuncInput:
    """Given a function input type and its user-provided flags, checks if the flags
    are valid and inserts implicit flags."""
    if InputFlags.Owned in flags and ty.copyable:
        raise GuppyError(NonLinearOwnedError(loc, ty))
    if not ty.copyable and InputFlags.Owned not in flags:
        flags |= InputFlags.Inout
    if InputFlags.Comptime in flags:
        if name is None:
            raise GuppyError(FunctionTypeComptimeError(loc))

        # Make sure we're not shadowing a type variable with the same name that was
        # already used on the left. E.g
        #
        #    n = guppy.type_var("n")
        #    def foo(xs: array[int, n], n: nat @comptime)
        #
        # TODO: In principle we could lift this restriction by tracking multiple
        #  params referring to the same name in `param_var_mapping`, but not sure if
        #  this would be worth it...
        if name in ctx.param_var_mapping:
            raise GuppyError(ComptimeArgShadowError(loc, name))
        ctx.param_var_mapping[name] = ConstParam(
            len(ctx.param_var_mapping), name, ty, from_comptime_arg=True
        )
    return FuncInput(ty, flags, name)


def parse_parameter(
    node: ast.type_param,
    idx: int,
    globals: Globals,
    param_var_mapping: dict[str, Parameter],
    allow_free_vars: bool = False,
) -> Parameter:
    """Parses a `Variable: Bound` generic type parameter declaration."""
    if isinstance(node, ast.TypeVarTuple | ast.ParamSpec):
        raise GuppyError(UnsupportedError(node, "Variadic generic parameters"))
    assert isinstance(node, ast.TypeVar)

    match node.bound:
        # No bound means it's a linear type parameter
        case None:
            return TypeParam(
                idx, node.name, must_be_copyable=False, must_be_droppable=False
            )
        # Special `Copy` or `Drop` bounds for types
        case ast.Name(id="Copy"):
            return TypeParam(
                idx, node.name, must_be_copyable=True, must_be_droppable=False
            )
        case ast.Name(id="Drop"):
            return TypeParam(
                idx, node.name, must_be_copyable=False, must_be_droppable=True
            )
        # Copy and drop is annotated as `T: (Copy, Drop)`
        # TODO: Should we also allow `T: Copy + Drop`? Mypy would complain about it
        case ast.Tuple(elts=elts):
            bounds: list[ProtocolInst] = []
            must_be_copyable = False
            must_be_droppable = False

            first_callable_sig: FunctionType | None = None

            for elt in elts:
                match elt:
                    case ast.Name(id="Copy"):
                        must_be_copyable = True
                    case ast.Name(id="Drop"):
                        must_be_droppable = True
                    case _:
                        if proto_inst := parse_bound(
                            elt, globals, param_var_mapping, allow_free_vars
                        ):
                            if isinstance(
                                proto_inst,
                                (CallableProtocolInst, ModifiableFunctionProtocolInst),
                            ):
                                sig = proto_inst.sig.with_unitary_flags(
                                    UnitaryFlags.NoFlags
                                )

                                if (
                                    first_callable_sig is not None
                                    and sig != first_callable_sig
                                ):
                                    raise GuppyError(
                                        IncompatibleCallableBounds(
                                            elt, first_callable_sig, sig
                                        )
                                    )

                                first_callable_sig = sig

                            bounds.append(proto_inst)
                        else:
                            raise GuppyError(UnrecognisedBound(elt, ast.unparse(elt)))

            # TODO: Mirror single callable bounds as on L540 below until protocol
            # Copy/Drop semantics are fully defined
            # see https://github.com/Quantinuum/guppylang/issues/2097.
            if bounds and all(
                isinstance(p, (CallableProtocolInst, ModifiableFunctionProtocolInst))
                for p in bounds
            ):
                must_be_copyable = True
                must_be_droppable = True

            return TypeParam(
                idx,
                node.name,
                must_be_copyable=must_be_copyable,
                must_be_droppable=must_be_droppable,
                must_implement=bounds,
            )

        # Otherwise, it must be either a protocol or a const parameter
        case bound:
            if proto_inst := parse_bound(
                bound, globals, param_var_mapping, allow_free_vars
            ):
                # TODO: Copyability and droppablity should be specified by the protocol.
                #  See https://github.com/Quantinuum/guppylang/issues/2097
                #  For now, treat everything as linear *except* for Callable and
                #  modifier protocols to avoid breakage.
                must_be_copyable = must_be_droppable = isinstance(
                    proto_inst, CallableProtocolInst | ModifiableFunctionProtocolInst
                )
                return TypeParam(
                    idx,
                    node.name,
                    must_be_copyable=must_be_copyable,
                    must_be_droppable=must_be_droppable,
                    must_implement=[proto_inst],
                )
            else:
                # TODO: In the future we might want to allow stuff like
                #   `def foo[T, XS: array[T, 42]]` and so on
                ctx = TypeParsingCtx(
                    globals, param_var_mapping, {}, allow_free_vars=allow_free_vars
                )
                ty = type_from_ast(bound, ctx)
                if not ty.copyable or not ty.droppable:
                    raise GuppyError(LinearConstParamError(bound, ty))
                return ConstParam(idx, node.name, ty)


def parse_bound(
    bound: ast.expr,
    globals: Globals,
    param_var_mapping: dict[str, Parameter],
    allow_free_vars: bool,
) -> ProtocolInst | None:
    from guppylang_internals.definition.protocol import ParsedProtocolDef

    ctx = TypeParsingCtx(
        globals, param_var_mapping, {}, allow_free_vars=allow_free_vars
    )

    # First, try to see if this is a protocol bound by checking if can find
    # a protocol definition with this name. In contrast to normal
    # parameters, protocol parameters could be parametrised themselves.
    proto_defn = None
    proto_args = []
    if isinstance(bound, ast.Subscript):
        proto_defn = try_parse_defn(bound.value, ctx)
        arg_nodes = (
            bound.slice.elts if isinstance(bound.slice, ast.Tuple) else [bound.slice]
        )
        # Special case for the `Callable` and modifiable function protocols
        if isinstance(proto_defn, CallableProtocolDef):
            sig = _parse_function_type(arg_nodes, bound, ctx, "Callable")
            return CallableProtocolInst(sig)
        if isinstance(proto_defn, ModifiableFunctionProtocolDef):
            sig = _parse_function_type(
                arg_nodes, bound, ctx, proto_defn.flags.callable_name()
            )
            sig = sig.with_unitary_flags(proto_defn.flags)
            return ModifiableFunctionProtocolInst(sig)
        proto_args = [arg_from_ast(arg_node, ctx) for arg_node in arg_nodes]
    else:
        proto_defn = try_parse_defn(bound, ctx)

    if isinstance(proto_defn, ParsedProtocolDef):
        checked_defn = proto_defn.check(globals)
        inst = checked_defn.check_instantiate(proto_args, bound)
        return inst
    return None


_type_param = TypeParam(0, "T", False, False)


def type_with_flags_from_ast(
    node: AstNode, ctx: TypeParsingCtx
) -> tuple[Type, InputFlags]:
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.MatMult):
        ty, flags = type_with_flags_from_ast(node.left, ctx)
        match node.right:
            case ast.Name(id="owned"):
                if ty.copyable:
                    raise GuppyError(NonLinearOwnedError(node.right, ty))
                flags |= InputFlags.Owned
            case ast.Name(id="comptime"):
                flags |= InputFlags.Comptime
                if not ty.copyable or not ty.droppable:
                    raise GuppyError(LinearComptimeError(node.right, ty))
            case _:
                raise GuppyError(InvalidFlagError(node.right))
        return ty, flags
    # We also need to handle the case that this could be a delayed string annotation
    elif isinstance(node, ast.Constant) and isinstance(node.value, str):
        node = _parse_delayed_annotation(node.value, node)
        return type_with_flags_from_ast(node, ctx)
    else:
        # Parse an argument and check that it's valid for a `TypeParam`
        arg = arg_from_ast(node, ctx)
        tyarg, _ = _type_param.check_arg(arg, node)
        return tyarg.ty, InputFlags.NoFlags


def type_from_ast(node: AstNode, ctx: TypeParsingCtx) -> Type:
    """Turns an AST expression into a Guppy type."""
    ty, flags = type_with_flags_from_ast(node, ctx)
    if flags != InputFlags.NoFlags:
        # Users shouldn't be able to set this
        # Ignore needed for Python 3.10 mypy compatibility with Flag enums
        assert InputFlags.Inout not in flags  # type: ignore[operator, unused-ignore]
        raise GuppyError(FlagNotAllowedError(node))
    return ty


def type_row_from_ast(node: ast.expr, ctx: TypeParsingCtx) -> Sequence[Type]:
    """Turns an AST expression into a Guppy type row.

    This is needed to interpret the return type annotation of functions.
    """
    # The return type `-> None` is represented in the ast as `ast.Constant(value=None)`
    if isinstance(node, ast.Constant) and node.value is None:
        return []
    ty = type_from_ast(node, ctx)
    if isinstance(ty, TupleType):
        return ty.element_types
    else:
        return [ty]
