"""Type checking and synthesizing code for expressions.

Operates on expressions in a basic block after CFG construction. In particular, we
assume that expressions that involve control flow (i.e. short-circuiting and ternary
expressions) have been removed during CFG construction.

Furthermore, we assume that assignment expressions with the walrus operator := have
been turned into regular assignments and are no longer present. As a result, expressions
are assumed to be side effect free, in the sense that they do not modify the variables
available in the type checking context.

We may alter/desugar AST nodes during type checking. In particular, we turn `ast.Name`
nodes into either `LocalName` or `GlobalName` nodes and `ast.Call` nodes are turned into
`LocalCall` or `GlobalCall` nodes. Furthermore, all nodes in the resulting AST are
annotated with their type.

Expressions can be checked against a given type by the `ExprChecker`, raising a type
error if the expressions doesn't have the expected type. Checking is used for annotated
assignments, return values, and function arguments. Alternatively, the `ExprSynthesizer`
can be used to infer a type for an expression.
"""

import ast
import copy
import sys
import traceback
from collections.abc import Iterable, Mapping, Sequence
from contextlib import suppress
from dataclasses import replace
from enum import Enum, auto
from types import ModuleType
from typing import TYPE_CHECKING, Any, NoReturn

from guppylang_internals.ast_util import (
    AstNode,
    AstVisitor,
    breaks_in_loop,
    fake_call,
    frozenlist,
    get_type,
    get_type_opt,
    return_nodes_in_ast,
    with_loc,
    with_type,
)
from guppylang_internals.cfg.builder import is_tmp_var, tmp_vars
from guppylang_internals.checker.core import (
    ComptimeVariable,
    Context,
    DummyEvalDict,
    FieldAccess,
    Locals,
    Place,
    PythonObject,
    SetitemCall,
    SubscriptAccess,
    TupleAccess,
    Variable,
)
from guppylang_internals.checker.errors.comptime_errors import (
    ComptimeExprEvalError,
    ComptimeExprIncoherentListError,
    ComptimeExprNotCPythonError,
    ComptimeExprNotStaticError,
    ComptimeExprTypeVarError,
    ComptimeExprUnboundGenericError,
    ComptimeGuppyObjectError,
    ComptimeUnknownError,
    UnsupportedPythonValueError,
)
from guppylang_internals.checker.errors.generic import (
    ExpectedError,
    UnexpectedError,
    UnsupportedError,
)
from guppylang_internals.checker.errors.linearity import NonDroppableForBreakError
from guppylang_internals.checker.errors.type_errors import (
    AttributeNotFoundError,
    BadProtocolError,
    BinaryOperatorNotDefinedError,
    CallOnInstanceHelp,
    ConstMismatchError,
    IllegalConstant,
    InstanceMemberOnClassError,
    IntOverflowError,
    KindMismatch,
    ModuleMemberNotFoundError,
    NonLinearInstantiateError,
    NotCallableError,
    ParameterInferenceError,
    TupleIndexOutOfBoundsError,
    TypeApplyNotGenericError,
    TypeInferenceError,
    TypeMismatchError,
    TypeParamBoundErrorNote,
    UnaryOperatorNotDefinedError,
    WrongNumberOfArgsError,
)
from guppylang_internals.definition.common import CheckableGenericDef, DefId, Definition
from guppylang_internals.definition.parameter import ParamDef
from guppylang_internals.definition.ty import TypeDef
from guppylang_internals.definition.value import CallableDef, ValueDef
from guppylang_internals.engine import DEF_STORE, ENGINE
from guppylang_internals.error import (
    GuppyComptimeError,
    GuppyError,
    GuppyTypeError,
    GuppyTypeInferenceError,
    InternalGuppyError,
    RequiresMonomorphizationError,
    saved_exception_hook,
)
from guppylang_internals.experimental import (
    are_capturing_closures_enabled,
    check_function_tensors_enabled,
    check_lists_enabled,
)
from guppylang_internals.nodes import (
    ComptimeExpr,
    DesugaredGenerator,
    DesugaredGeneratorExpr,
    DesugaredListComp,
    DummyGenericParamValue,
    FieldAccessAndDrop,
    FunctionCoercion,
    GlobalCall,
    GlobalName,
    IterNext,
    LocalCall,
    MakeIter,
    PartialApply,
    PlaceNode,
    SubscriptAccessAndDrop,
    TensorCall,
    TupleAccessAndDrop,
    TypeApply,
)
from guppylang_internals.span import Span, to_span
from guppylang_internals.tys import Effect
from guppylang_internals.tys.arg import Argument, ConstArg, TypeArg
from guppylang_internals.tys.builtin import (
    CallableProtocolInst,
    ModifiableFunctionProtocolInst,
    bool_type,
    float_type,
    frozenarray_type,
    get_element_type,
    int_type,
    is_bool_type,
    is_frozenarray_type,
    is_list_type,
    is_sized_iter_type,
    list_type,
    nat_type,
    option_type,
    string_type,
)
from guppylang_internals.tys.const import (
    BoundConstVar,
    ComptimeConstValue,
    Const,
    ConstValue,
    ExistentialConstVar,
)
from guppylang_internals.tys.param import (
    ConstParam,
    Parameter,
    TypeParam,
    check_all_args,
)
from guppylang_internals.tys.parsing import arg_from_ast
from guppylang_internals.tys.protocol import ProtocolInst
from guppylang_internals.tys.subst import Inst, Subst
from guppylang_internals.tys.ty import (
    BoundTypeVar,
    EnumType,
    ExistentialTypeVar,
    FuncInput,
    FunctionDefType,
    FunctionType,
    InputFlags,
    NestedFunctionDefType,
    NoneType,
    NumericType,
    OpaqueType,
    StructType,
    TupleType,
    Type,
    TypeBase,
    UnitaryFlags,
    can_adapt_function,
    function_tensor_signature,
    needs_adaptation,
    ownership_differs,
    parse_function_tensor,
    unify,
    unify_const,
)
from guppylang_internals.tys.var import ExistentialVar

if TYPE_CHECKING:
    from guppylang_internals.diagnostic import Error, SubDiagnostic


# Mapping from unary AST op to dunder method and display name
unary_table: dict[type[ast.unaryop], tuple[str, str]] = {
    ast.UAdd:   ("__pos__",    "+"),
    ast.USub:   ("__neg__",    "-"),
    ast.Invert: ("__invert__", "~"),
}  # fmt: skip

# Mapping from binary AST op to left dunder method, right dunder method and display name
AstOp = ast.operator | ast.cmpop
binary_table: dict[type[AstOp], tuple[str, str, str]] = {
    ast.Add:      ("__add__",      "__radd__",      "+"),
    ast.Sub:      ("__sub__",      "__rsub__",      "-"),
    ast.Mult:     ("__mul__",      "__rmul__",      "*"),
    ast.Div:      ("__truediv__",  "__rtruediv__",  "/"),
    ast.FloorDiv: ("__floordiv__", "__rfloordiv__", "//"),
    ast.Mod:      ("__mod__",      "__rmod__",      "%"),
    ast.Pow:      ("__pow__",      "__rpow__",      "**"),
    ast.LShift:   ("__lshift__",   "__rlshift__",   "<<"),
    ast.RShift:   ("__rshift__",   "__rrshift__",   ">>"),
    ast.BitOr:    ("__or__",       "__ror__",       "|"),
    ast.BitXor:   ("__xor__",      "__rxor__",      "^"),
    ast.BitAnd:   ("__and__",      "__rand__",      "&"),
    ast.MatMult:  ("__matmul__",   "__rmatmul__",   "@"),
    ast.Eq:       ("__eq__",       "__eq__",        "=="),
    ast.NotEq:    ("__ne__",       "__ne__",        "!="),
    ast.Lt:       ("__lt__",       "__gt__",        "<"),
    ast.LtE:      ("__le__",       "__ge__",        "<="),
    ast.Gt:       ("__gt__",       "__lt__",        ">"),
    ast.GtE:      ("__ge__",       "__le__",        ">="),
}  # fmt: skip


def resolve_callable_signature(ty: BoundTypeVar) -> FunctionType | None:
    """Combine modifier flags from callable bounds with matching signatures."""
    protocols = [
        p
        for p in ty.implements
        if isinstance(p, CallableProtocolInst | ModifiableFunctionProtocolInst)
    ]

    if not protocols:
        return None

    sig = protocols[0].sig
    base_sig = sig.with_unitary_flags(UnitaryFlags.NoFlags)
    combined_flags = sig.unitary_flags

    for protocol in protocols[1:]:
        other_sig = protocol.sig.with_unitary_flags(UnitaryFlags.NoFlags)

        # Combine modifier capabilities only for identical callable signatures.
        if base_sig == other_sig:
            combined_flags |= protocol.sig.unitary_flags
        else:
            assert base_sig == other_sig, (
                "Callable signatures should have been validated in parse_parameter"
            )

    return sig.with_unitary_flags(combined_flags)


class ExprUse(Enum):
    """Whether an expression supplies a value or is the target of a call."""

    VALUE = auto()
    CALLEE = auto()


def record_function_load(node: ast.expr, ty: Type, ctx: Context) -> None:
    """Records function loading as an owner -> (definition, type arguments) edge.
    Functions are loaded when they are used as values, such as `g = f`, `consume(f)`,
    and `return f`.

    Called for expressions used as values, even when they do not load a function
    definition. For example, in `f = factory()`, the RHS may return a function but
    is a call result rather than a reference to that function's definition (The load
    edge is already recorded from the return statement of factory). We filter by
    function type first, then by node type to record only references that identify a
    concrete function definition.
    """
    match ty:
        case FunctionDefType(args=args):
            # Includes nested function items and their type arguments.
            inst = args
        case FunctionType():
            # Method references (obj.static_method or obj.static_method) and
            # coercion against the  return annotation (e.g. e.g. `return f`)
            # produces the FunctionType directly. It stores no inst args.
            inst = ()
        case _:
            return

    assert ctx.current_caller is not None

    match node:
        case GlobalName(def_id=def_id):
            from guppylang_internals.definition.overloaded import (
                OverloadedFunctionDef,
                OverloadHigherOrderError,
            )

            defn = ENGINE.get_parsed(def_id)
            # Reject values before the overload's dummy signature can cause a
            # misleading type mismatch. Direct calls do not register loads.
            if isinstance(defn, OverloadedFunctionDef):
                raise GuppyError(OverloadHigherOrderError(node, defn.name))
            # Function-valued constants also have FunctionType, but their definition
            # IDs identify constants rather than callable load targets.
            if isinstance(defn, CallableDef):
                ENGINE.register_load(ctx.current_caller, (def_id, inst))
        case TypeApply(value=GlobalName(def_id=def_id), inst=inst):
            # A specialized reference: `g = f[int]`, or `g: Function[[int], int] = f`
            # after type inference.
            assert isinstance(ENGINE.get_parsed(def_id), CallableDef)
            ENGINE.register_load(ctx.current_caller, (def_id, inst))
        case FunctionCoercion(func=func):
            record_function_load(func, get_type(func), ctx)
        case PartialApply(func=func):
            # Loading `obj.method`, produce a PartialApply(func=method)
            record_function_load(func, get_type(func), ctx)


class ExprChecker(AstVisitor[tuple[ast.expr, Subst]]):
    """Checks an expression against a type and produces a new type-annotated AST.

    The type may contain free variables that the checker will try to solve. Note that
    the checker will fail, if some free variables cannot be inferred.
    """

    ctx: Context

    # Name for the kind of term we are currently checking against (used in errors).
    # For example, "argument", "return value", or in general "expression".
    _kind: str

    def __init__(self, ctx: Context) -> None:
        self.ctx = ctx
        self._kind = "expression"

    def _fail(
        self,
        expected: Type,
        actual: ast.expr | Type,
        loc: AstNode | None = None,
    ) -> NoReturn:
        """Raises a type error indicating that the type doesn't match."""
        if not isinstance(actual, TypeBase):
            loc = loc or actual
            _, actual = self._synthesize(actual, allow_free_vars=True)
        if loc is None:
            raise InternalGuppyError("Failure location is required")
        raise GuppyTypeError(TypeMismatchError(loc, expected, actual))

    def check(
        self, expr: ast.expr, ty: Type, kind: str = "expression"
    ) -> tuple[ast.expr, Subst]:
        """Checks an expression against a type.

        The type may have free type variables which will try to be resolved. Returns
        a new desugared expression with type annotations and a substitution with the
        resolved type variables.
        """
        expr, subst = self._check_expr(expr, ty, kind)
        # Call targets go through synthesis with `FunctionUse.CALLEE`; check always
        # checks values. Checking a function reference (e.g. `return f`) can produce
        # a GlobalName, which registers a load. A call (e.g. `return f()`) normally
        # produces a GlobalCall or LocalCall, which record_function_load ignores.
        record_function_load(expr, ty.substitute(subst), self.ctx)
        return expr, subst

    def _check_expr(
        self, expr: ast.expr, ty: Type, kind: str
    ) -> tuple[ast.expr, Subst]:
        # If we already have a type for the expression, we just have to match it against
        # the target
        if actual := get_type_opt(expr):
            expr, subst, inst = check_type_against(actual, ty, expr, self.ctx, kind)
            assert len(inst) == 0
            return with_type(ty.substitute(subst), expr), subst

        # When checking against a variable, we have to synthesize
        if isinstance(ty, ExistentialTypeVar):
            expr, syn_ty = self._synthesize(expr, allow_free_vars=False)
            expr, subst, inst = check_type_against(
                syn_ty, ty, expr, self.ctx, self._kind
            )
            # Apply instantiation of quantified type variables
            if inst:
                expr = make_type_apply(expr, inst)
            return with_type(ty.substitute(subst), expr), subst

        # Otherwise, invoke the visitor
        old_kind = self._kind
        self._kind = kind or self._kind
        expr, subst = self.visit(expr, ty)
        self._kind = old_kind
        return with_type(ty.substitute(subst), expr), subst

    def _synthesize(
        self,
        node: ast.expr,
        allow_free_vars: bool,
        *,
        use: ExprUse = ExprUse.VALUE,
    ) -> tuple[ast.expr, Type]:
        """
        Synthesizes the type of an expression and returns it along with a new expression
        with type annotation
        """
        return ExprSynthesizer(self.ctx).synthesize(node, allow_free_vars, use=use)

    def _check_python_value(
        self, value: Any, act: Type, node: ast.expr, ty: Type
    ) -> tuple[ast.expr, Subst] | None:
        """Tries to check a primitive Python value with inferred type `act` against an
        expected type `ty`.

        Returns the type-annotated constant and substitution on match, or `None` if
        `act` does not unify with `ty`. `act` is only a hint (e.g. from
        `python_value_to_guppy`), so we unify against `ty` and leave it to the
        caller to decide how to handle a mismatch. Never raises."""
        subst = unify(ty, act, {})
        if subst is None:
            return None
        act = act.substitute(subst)
        subst = {x: s for x, s in subst.items() if x in ty.unsolved_vars}
        return with_type(act, with_loc(node, ast.Constant(value=value))), subst

    def visit_Constant(self, node: ast.Constant, ty: Type) -> tuple[ast.expr, Subst]:
        actval = python_value_to_guppy(node.value, node, ty)
        if actval is None:
            raise GuppyError(IllegalConstant(node, type(node.value)))
        act, node.value = actval
        node, subst, inst = check_type_against(act, ty, node, self.ctx, self._kind)
        assert inst == (), "Const values are not generic"
        return node, subst

    def visit_Name(self, node: ast.Name, ty: Type) -> tuple[ast.expr, Subst]:
        """Check a name against an expected type, propagating the hint for Python
        values so that e.g. a non-negative Python int variable is accepted where a
        ``nat @comptime`` is expected (mirroring what ``visit_Constant`` does for
        literals)."""
        # Check global definitions only if the name is not defined locally.
        # This is the same name precedence as TypeSynthesiser._check_name_id.
        if (
            node.id not in self.ctx.locals
            and node.id not in self.ctx.generic_param_inst
            and node.id in self.ctx.globals
        ):
            match self.ctx.globals[node.id]:
                case PythonObject(obj=val):
                    if (actval := python_value_to_guppy(val, node, ty)) is not None:
                        act, val = actval
                        if (
                            result := self._check_python_value(val, act, node, ty)
                        ) is not None:
                            return result
        return self.generic_visit(node, ty)

    def visit_Tuple(self, node: ast.Tuple, ty: Type) -> tuple[ast.expr, Subst]:
        if not isinstance(ty, TupleType) or len(ty.element_types) != len(node.elts):
            return self._fail(ty, node)
        subst: Subst = {}
        for i, el in enumerate(node.elts):
            node.elts[i], s = self.check(el, ty.element_types[i].substitute(subst))
            subst |= s
        return node, subst

    def visit_List(self, node: ast.List, ty: Type) -> tuple[ast.expr, Subst]:
        check_lists_enabled(node)
        if not is_list_type(ty):
            return self._fail(ty, node)
        el_ty = get_element_type(ty)
        subst: Subst = {}
        for i, el in enumerate(node.elts):
            node.elts[i], s = self.check(el, el_ty.substitute(subst))
            subst |= s
        return node, subst

    def visit_DesugaredListComp(
        self, node: DesugaredListComp, ty: Type
    ) -> tuple[ast.expr, Subst]:
        if not is_list_type(ty):
            return self._fail(ty, node)
        # Check the append method now, before we need it during compilation
        func = ENGINE.get_instance_func(ty, "append")
        assert isinstance(func, CheckableGenericDef)
        node.generators, node.elt, elt_ty = synthesize_comprehension(
            node, node.generators, node.elt, self.ctx
        )
        ENGINE.register_generic_use(func, (TypeArg(elt_ty),))
        subst = unify(get_element_type(ty), elt_ty, {})
        if subst is None:
            actual = list_type(elt_ty)
            return self._fail(ty, actual, node)
        return node, subst

    def visit_Call(self, node: ast.Call, ty: Type) -> tuple[ast.expr, Subst]:
        if len(node.keywords) > 0:
            raise GuppyError(UnsupportedError(node.keywords[0], "Keyword arguments"))
        node.func, func_ty = self._synthesize(
            node.func, allow_free_vars=False, use=ExprUse.CALLEE
        )

        if isinstance(func_ty, FunctionDefType):
            node.func = function_def_value_to_function_value(node.func, func_ty)
            func_ty = func_ty.sig

        # First handle direct calls of user-defined functions and extension functions
        if isinstance(node.func, GlobalName):
            defn = self.ctx.globals[node.func.def_id]
            if isinstance(defn, CallableDef):
                try:
                    return defn.check_call(node.args, ty, node, self.ctx)
                except GuppyError as e:
                    _add_instance_call_on_type_hint(e, node.func)
                    raise

        # When calling a `PartialApply` node, we just move the args into this call
        if isinstance(node.func, PartialApply):
            node.args = [*node.func.args, *node.args]
            node.func = node.func.func
            return self.visit_Call(node, ty)

        # Otherwise, it must be a function as a higher-order value - something
        # whose type is either a FunctionType, a generic parameter with a `Callable`
        # bound, or a Tuple of FunctionTypes. Try each in turn...
        if isinstance(func_ty, FunctionType):
            args, subst, inst = check_call(func_ty, node.args, ty, node, self.ctx, None)
            register_effects(self.ctx, [Effect.ANY])  # worst-case safe approximation
            check_inst(func_ty, inst, node)
            node.func = instantiate_poly(node.func, func_ty, inst)
            return with_loc(node, LocalCall(func=node.func, args=args)), subst

        if isinstance(func_ty, BoundTypeVar) and (
            sig := resolve_callable_signature(func_ty)
        ):
            # Not yet monomorphized, so not to be compiled; effects irrelevant.
            assert self.ctx.current_caller is not None
            assert all(
                (isinstance(a, TypeArg) and isinstance(a.ty, BoundTypeVar))
                or (isinstance(a, ConstArg) and isinstance(a.const, BoundConstVar))
                for a in self.ctx.current_caller[1]
            )
            args, subst, inst = check_call(sig, node.args, ty, node, self.ctx, None)
            assert inst == (), "Callables are not generic"
            node.func = instantiate_poly(node.func, sig, inst)
            return with_loc(node, LocalCall(func=node.func, args=args)), subst

        if isinstance(func_ty, TupleType) and (
            function_elements := parse_function_tensor(func_ty)
        ):
            check_function_tensors_enabled(node.func)
            if any(f.parametrized for f in function_elements):
                raise GuppyError(
                    UnsupportedError(node.func, "Polymorphic function tensors")
                )

            tensor_ty = function_tensor_signature(function_elements)
            # (We will probably need to do better if tensors become non-experimental)
            processed_args, subst, inst = check_call(
                tensor_ty, node.args, ty, node, self.ctx, None
            )
            register_effects(self.ctx, [Effect.ANY])  # worst-case safe approximation
            assert len(inst) == 0
            return with_loc(
                node,
                TensorCall(func=node.func, args=processed_args, tensor_ty=tensor_ty),
            ), subst

        elif callee := ENGINE.get_instance_func(func_ty, "__call__"):
            if not callee.is_static:
                # Check user-written arguments before adding the implicit instance.
                check_num_args(
                    len(callee.ty.inputs) - 1, len(node.args), node, callee.ty
                )
            args = node.args if callee.is_static else [node.func, *node.args]
            return callee.check_call(args, ty, node, self.ctx)
        else:
            raise GuppyTypeError(NotCallableError(node.func, func_ty))

    def visit_ComptimeExpr(
        self, node: ComptimeExpr, ty: Type
    ) -> tuple[ast.expr, Subst]:
        """Check a reified Python value using type hints, then implicit coercions."""
        python_val = eval_comptime_expr(node, self.ctx)
        actval = python_value_to_guppy(python_val, node.value, ty)
        if actval is None:
            raise GuppyError(UnsupportedPythonValueError(node.value, type(python_val)))
        act, val = actval
        if (result := self._check_python_value(val, act, node.value, ty)) is None:
            expr = with_type(act, with_loc(node, ast.Constant(value=val)))
            if coerced := try_coerce_to(act, ty, expr, self.ctx):
                return coerced, {}
            self._fail(ty, act, node)
        expr, subst = result
        return with_loc(node, expr), subst

    def generic_visit(self, node: ast.expr, ty: Type) -> tuple[ast.expr, Subst]:
        # Try to synthesize and then check if we can unify it with the given type
        node, synth = self._synthesize(node, allow_free_vars=False)
        node, subst, inst = check_type_against(synth, ty, node, self.ctx, self._kind)

        # Apply instantiation of quantified type variables
        if inst:
            node = make_type_apply(node, inst)

        return node, subst


class ExprSynthesizer(AstVisitor[tuple[ast.expr, Type]]):
    ctx: Context

    def __init__(self, ctx: Context) -> None:
        self.ctx = ctx
        self._use: ExprUse | None = None

    def synthesize(
        self,
        node: ast.expr,
        allow_free_vars: bool = False,
        *,
        use: ExprUse = ExprUse.VALUE,
    ) -> tuple[ast.expr, Type]:
        """Tries to synthesize a type for the given expression.

        Also returns a new desugared expression with type annotations.
        """
        previous_use = self._use
        self._use = use
        try:
            if (ty := get_type_opt(node)) is None:
                node, ty = self.visit(node)
                if ty.unsolved_vars and not allow_free_vars:
                    raise GuppyError(TypeInferenceError(node, ty))
                node = with_type(ty, node)
            if use is ExprUse.VALUE:
                record_function_load(node, ty, self.ctx)
            return node, ty
        finally:
            self._use = previous_use

    def _check(
        self, expr: ast.expr, ty: Type, kind: str = "expression"
    ) -> tuple[ast.expr, Subst]:
        """Checks an expression against a given type"""
        return ExprChecker(self.ctx).check(expr, ty, kind)

    def visit_Constant(self, node: ast.Constant) -> tuple[ast.expr, Type]:
        tyval = python_value_to_guppy(node.value, node)
        if tyval is None:
            raise GuppyError(IllegalConstant(node, type(node.value)))
        ty, node.value = tyval
        return node, ty

    def _check_generic_param(self, name: str, node: ast.expr) -> tuple[ast.expr, Type]:
        """Helper method to check a generic parameter (ConstParam or TypeParam)."""
        arg = self.ctx.generic_param_inst[name]
        match arg:
            case ConstArg(const=const):
                match const:
                    case ConstValue(value=v, ty=ty):
                        ast_node = with_loc(node, ast.Constant(value=v))
                        return ast_node, ty
                    case BoundConstVar(ty=ty) as var:
                        # This means we're currently doing a parametric check of a
                        # generic function where the const variables are kept as opaque
                        # values. In that case, we just return a dummy node, knowing
                        # that it won't be emitted when checking the actual monomorphic
                        # instantiations later.
                        return with_loc(node, DummyGenericParamValue(name, var)), ty
                    case ComptimeConstValue():
                        raise InternalGuppyError(
                            "Comptime consts should have been resolved at this point"
                        )
                    case ExistentialConstVar():
                        raise InternalGuppyError("Unexpected existential variable")
            case TypeArg():
                raise GuppyError(ExpectedError(node, "a value", got=f"type `{name}`"))

    def visit_Name(self, node: ast.Name) -> tuple[ast.expr, Type]:
        return self._check_name_id(node.id, node)

    def _check_name_id(
        self, name_id: str, node: ast.Name, allow_enum: bool = False
    ) -> tuple[ast.expr, Type]:
        """Helper method to check a name by its identifier, used for both `ast.Name` and
        `ast.Attribute` nodes. If allow_enum is False, we raise an error if the name
        corresponds to an guppy.enum class, since enum classes cannot be used as values,
        e.g: `x = Color` raises an error, while `x = Color.Red()` is fine."""
        if name_id in self.ctx.locals:
            var = self.ctx.locals[name_id]
            return with_loc(node, PlaceNode(place=var)), var.ty
        elif name_id in self.ctx.generic_param_inst:
            return self._check_generic_param(name_id, node)
        elif name_id in self.ctx.globals:
            match self.ctx.globals[name_id]:
                case Definition() as defn:
                    if not allow_enum:
                        from guppylang_internals.definition.enum import (
                            CheckedEnumDef,
                            ParsedEnumDef,
                        )

                        if isinstance(defn, ParsedEnumDef | CheckedEnumDef):
                            if len(defn.variants) == 0:
                                raise GuppyError(
                                    UnexpectedError(node, "empty enum initialization")
                                )
                            err = ExpectedError(
                                node,
                                "a value",
                                got=f"a guppy enum class `{defn.name}`",
                            )
                            err.add_sub_diagnostic(ExpectedError.EnumHelp(None))
                            raise GuppyError(err)
                    return self._check_global(defn, name_id, node)
                case PythonObject(obj=val):
                    if tyval := python_value_to_guppy(val, node):
                        ty, val = tyval
                        return with_loc(node, ast.Constant(value=val)), ty
                    raise GuppyError(UnsupportedPythonValueError(node, type(val)))

        raise InternalGuppyError(
            f"Variable `{name_id}` is not defined in `TypeSynthesiser`."
            "This should have been caught by program analysis!"
        )

    def _check_global(
        self, defn: Definition, name: str, node: ast.expr
    ) -> tuple[ast.expr, Type]:
        from guppylang_internals.definition.enum import ParsedEnumDef

        """Checks a global definition in an expression position."""
        match defn:
            case CallableDef() as defn:
                ty = FunctionDefType(defn.id)
                return with_loc(node, make_global_name(name, defn.id)), ty
            case ValueDef() as defn:
                return with_loc(node, make_global_name(name, defn.id)), defn.ty
            # We need a special case for enums since they don't have a `__new__` method,
            # but they have a special constructor for each variant.
            # A new enum is defined as `EnumName.Variant()`, however, since we are
            # visiting `EnumName` we do not know which variant is being instantiated.
            # Luckily, all the variant constructors have the same output type (the enum
            # type), so we can pick the first constructor to get the output type.
            case ParsedEnumDef() as defn:
                if len(defn.variants) == 0:
                    raise GuppyError(UnexpectedError(node, "empty enum initialization"))
                constr = ENGINE.get_instance_func(
                    defn, next(iter(defn.variants.keys()))
                )
                if constr is None:
                    raise InternalGuppyError(
                        "Valid variants should be available in `ctx.globals`"
                    )
                return with_loc(node, make_global_name(name, defn.id)), constr.ty.output
            # For types, we return their `__new__` constructor
            case TypeDef() as defn:
                if constr := ENGINE.get_instance_func(defn, "__new__"):
                    return with_loc(node, make_global_name(name, constr.id)), constr.ty
                else:
                    err = ExpectedError(
                        node,
                        "an instantiable definition",
                        got=f"{defn.description} `{name}`",
                    )
                    err.add_sub_diagnostic(ExpectedError.NotInstantiable(None, name))

            # Handle parameter definitions (e.g., nat_var) that may be imported
            case ParamDef():
                # Check if this parameter is in our generic_params
                # (e.g., used in type signature)
                if name in self.ctx.generic_param_inst:
                    return self._check_generic_param(name, node)
                # If not in generic_params, it's being used outside its scope
                err = ExpectedError(node, "a value", got=f"{defn.description} `{name}`")
            case defn:
                err = ExpectedError(node, "a value", got=f"{defn.description} `{name}`")

        raise GuppyError(err)

    def visit_Attribute(self, node: ast.Attribute) -> tuple[ast.expr, Type]:
        from guppylang.defs import GuppyDefinition

        from guppylang_internals.engine import ENGINE

        # A `value.attr` attribute access. Unfortunately, the `attr` is just a string,
        # not an AST node, so we have to compute its span by hand. This is fine since
        # linebreaks are not allowed in the identifier following the `.`
        # The only exception are attributes accesses that are generated during
        # desugaring (for example for iterators in `for` loops). Since those just
        # inherit the span of the sugared code, we could have line breaks there.
        # See https://github.com/quantinuum/guppylang/issues/1301
        span = to_span(node)
        if span.start.line == span.end.line:
            attr_span = Span(span.end.shift_left(len(node.attr)), span.end)
        else:
            attr_span = span
        if module := self._is_python_module(node.value):
            if node.attr in module.__dict__:
                val = module.__dict__[node.attr]
                if isinstance(val, GuppyDefinition):
                    defn = ENGINE.get_parsed(val.id)
                    qual_name = f"{module.__name__}.{defn.name}"
                    return self._check_global(defn, qual_name, node)
            raise GuppyError(
                ModuleMemberNotFoundError(attr_span, module.__name__, node.attr)
            )

        if isinstance(node.value, ast.Name):
            # If node.value is a Name, we manually visit it. This is necessary since a
            # Name can be a EnumDef only if it is in a attribute access, thus we
            # manually need to call the helper instead of relying on the standard
            # visit_Name (that is called through synthesize)
            ty = get_type_opt(node.value)

            if node.value.id not in self.ctx.locals:
                if node.value.id in self.ctx.generic_param_inst:
                    typearg = self.ctx.generic_param_inst[node.value.id]
                    if isinstance(typearg, TypeArg):
                        match typearg.ty:
                            case BoundTypeVar() as ty:
                                # staticmethods on protocols currently unsupported
                                raise GuppyError(
                                    UnsupportedError(node, "staticmethods on protocols")
                                )
                                # return self._check_bound_type_method(ty, node)
                            case _ as ty:
                                # case for when the type is known
                                if func := ENGINE.get_instance_func(ty, node.attr):
                                    return with_loc(
                                        node, make_global_name(node.attr, func.id)
                                    ), func.ty
                elif node.value.id in self.ctx.globals:
                    defn = self.ctx.globals[node.value.id]
                    if (
                        isinstance(defn, TypeDef)
                        and (func := ENGINE.get_instance_func(defn, node.attr))
                        is not None
                    ):
                        return with_loc(
                            node, make_global_name(node.attr, func.id)
                        ), func.ty

            if ty is None:
                node.value, ty = self._check_name_id(
                    node.value.id, node.value, allow_enum=True
                )
                if ty.unsolved_vars:
                    raise GuppyError(TypeInferenceError(node, ty))
                node.value = with_type(ty, node.value)
        else:
            node.value, ty = self.synthesize(node.value)

        # flag used for error messages, None if the error is not related to enums
        is_enum_class = None
        if isinstance(ty, StructType) and node.attr in ty.field_dict:
            field = ty.field_dict[node.attr]
            expr: ast.expr
            if isinstance(node.value, PlaceNode):
                # Field access on a place is itself a place
                expr = PlaceNode(place=FieldAccess(node.value.place, field, None))
            else:
                # If the struct is not in a place, then there is no way to address the
                # other fields after this one has been projected (e.g. `f().a` makes
                # you loose access to all fields besides `a`).
                expr = FieldAccessAndDrop(value=node.value, struct_ty=ty, field=field)
            return with_loc(node, expr), field.ty
        elif isinstance(ty, BoundTypeVar):
            from guppylang_internals.definition.protocol import CheckedProtocolDef

            valid_proto_impls = self._protos_with_method_impl_by_ty(ty, node.attr)
            match valid_proto_impls:
                case []:
                    raise GuppyError(AttributeNotFoundError(node, ty, node.attr))
                case [proto_impl]:
                    proto_def = ENGINE.get_checked(
                        proto_impl.def_id, proto_impl.type_args
                    )
                    assert isinstance(proto_def, CheckedProtocolDef)
                    member_ty = proto_def.member_sig(node.attr)

                    if ENGINE.is_def_static(proto_def.member_defs[node.attr]):
                        # return with_loc(
                        #     node,
                        #     GlobalName(
                        #         id=node.attr, def_id=proto_def.member_defs[node.attr]
                        #     ),
                        # ), member_ty
                        raise GuppyError(
                            UnsupportedError(node, "staticmethods on protocols")
                        )
                    else:
                        name_node = with_type(
                            member_ty,
                            with_loc(
                                node,
                                make_global_name(
                                    node.attr,
                                    proto_def.member_defs[node.attr],
                                ),
                            ),
                        )
                        ty_without_self = FunctionType(
                            member_ty.inputs[1:], member_ty.output, member_ty.params
                        )
                    return with_loc(
                        node, PartialApply(func=name_node, args=[node.value])
                    ), ty_without_self
                case _:
                    raise RequiresMonomorphizationError

        elif isinstance(ty, EnumType):
            if node.attr in ty.variants_as_dict:
                # If we are accessing to a variant, we need to check that node.value is
                # a GlobalName corresponding to the enum class definition.
                if isinstance(node.value, GlobalName):
                    variant_constr = ENGINE.get_instance_func(ty, node.attr)
                    assert variant_constr is not None, (
                        "Valid variants should be available in `ctx.globals`"
                    )
                    return with_loc(
                        node, make_global_name(node.attr, variant_constr.id)
                    ), variant_constr.ty
                else:
                    # Not a global name, thus node.value is a instantiated variant
                    is_enum_class = False
            elif method_w_ty := self._check_method(ty, node):
                return method_w_ty[0], method_w_ty[1]
            else:
                # If node.value is a GlobalName it corresponds to the enum class
                # definition, otherwise it is an instance of the enum.
                is_enum_class = isinstance(node.value, GlobalName)

        elif isinstance(ty, FunctionType) and (
            found := self._find_instance_member_on_struct_class(node, ty)
        ):
            defn, member_kind = found
            example = f"{defn.name}(...).{node.attr}"
            if member_kind == "method":
                example += "(...)"
            err = InstanceMemberOnClassError(
                attr_span, defn.name, node.attr, member_kind
            )
            err.add_sub_diagnostic(
                CallOnInstanceHelp(None, member_kind, node.attr, example)
            )
            raise GuppyTypeError(err)

        elif method_w_ty := self._check_method(ty, node):
            return method_w_ty[0], method_w_ty[1]

        raise GuppyTypeError(
            AttributeNotFoundError(attr_span, ty, node.attr, is_enum_class)
        )

    def _find_instance_member_on_struct_class(
        self, node: ast.Attribute, ty: FunctionType
    ) -> tuple[TypeDef, str] | None:
        """Returns the struct's definition and the kind of member accessed
        ("method" or "field") if `node.value` is a bare reference to a struct
        class's own `__new__` constructor (e.g. `MyStruct`, which has type `ty`)
        and `node.attr` is an instance method or field on it - as opposed to
        `node.value` being some other function that merely happens to return a
        struct (e.g. a local `Function[[int], MyStruct]` value, or an unrelated
        global function). Returns `None` if this isn't a struct class reference,
        or if `node.attr` doesn't name a field or instance method.

        A struct class reference is identified by `node.value` being a
        `GlobalName` whose `def_id` is exactly the struct's own `__new__`
        definition - the same identity that `_check_global` assigns when a bare
        `MyStruct` name is resolved.
        """
        if not isinstance(ty.output, StructType) or not isinstance(
            node.value, GlobalName
        ):
            return None
        defn = ty.output.defn
        constr = ENGINE.get_instance_func(defn, "__new__")
        if constr is None or node.value.def_id != constr.id:
            return None
        if any(f.name == node.attr for f in defn.fields):
            return defn, "field"
        if node.attr != "__new__" and ENGINE.get_instance_func(defn, node.attr):
            return defn, "method"
        return None

    def _check_method(
        self, ty: Type, node: ast.Attribute
    ) -> tuple[ast.expr, FunctionType] | None:
        """Helper method to check if an attribute access corresponds to a method call"""
        if func := ENGINE.get_instance_func(ty, node.attr):
            name = with_type(
                func.ty, with_loc(node, make_global_name(func.name, func.id))
            )
            # TODO: Try to infer some type args based on `self`
            if ENGINE.is_def_static(func.id):
                # if this is a staticmethod do not partially apply `self`
                return with_loc(node, make_global_name(node.attr, func.id)), func.ty
            else:
                # Make a closure by partially applying the `self` argument
                # TODO: Try to infer some type args based on `self`
                result_ty = FunctionType(
                    func.ty.inputs[1:], func.ty.output, func.ty.params
                )
                return with_loc(
                    node, PartialApply(func=name, args=[node.value])
                ), result_ty
        else:
            return None

    def _protos_with_method_impl_by_ty(
        self, ty: BoundTypeVar, method_name: str
    ) -> Sequence[ProtocolInst]:
        from guppylang_internals.definition.protocol import CheckedProtocolDef

        valid_proto_impls: list[ProtocolInst] = []
        for proto in ty.implements:
            proto_def = ENGINE.get_checked(proto.def_id, proto.type_args)
            assert isinstance(proto_def, CheckedProtocolDef)
            if method_name in proto_def.member_defs:
                valid_proto_impls.append(proto)
        return valid_proto_impls

    def _check_bound_type_method(
        self, ty: BoundTypeVar, node: ast.Attribute
    ) -> tuple[ast.expr, FunctionType]:
        from guppylang_internals.definition.protocol import (
            CheckedProtocolDef,
        )

        # check for protocol methods called on the type
        valid_proto_impls = self._protos_with_method_impl_by_ty(ty, node.attr)
        match valid_proto_impls:
            case []:
                raise GuppyError(AttributeNotFoundError(node, ty, node.attr))
            case [proto_impl]:
                proto_def = ENGINE.get_checked(proto_impl.def_id, proto_impl.type_args)
                assert isinstance(proto_def, CheckedProtocolDef)
                member_ty = proto_def.member_sig(node.attr)
                return with_loc(
                    node,
                    GlobalName(
                        id=node.attr,
                        def_id=proto_def.member_defs[node.attr],
                    ),
                ), member_ty
            case _:
                raise RequiresMonomorphizationError

    def _is_python_module(self, node: ast.expr) -> ModuleType | None:
        """Checks whether an AST node corresponds to a Python module in scope."""
        if isinstance(node, ast.Name):
            x = node.id
            globals = self.ctx.globals
            if x in globals.f_locals or x in globals.f_globals:
                val = (
                    globals.f_locals[x]
                    if x in globals.f_locals
                    else globals.f_globals[x]
                )
                if isinstance(val, ModuleType):
                    return val
        return None

    def visit_Tuple(self, node: ast.Tuple) -> tuple[ast.expr, Type]:
        elems = [self.synthesize(elem) for elem in node.elts]

        node.elts = [n for n, _ in elems]
        return node, TupleType([ty for _, ty in elems])

    def visit_List(self, node: ast.List) -> tuple[ast.expr, Type]:
        check_lists_enabled(node)
        if len(node.elts) == 0:
            unsolved_ty = list_type(ExistentialTypeVar.fresh("T", True, True))
            raise GuppyTypeInferenceError(TypeInferenceError(node, unsolved_ty))
        node.elts[0], el_ty = self.synthesize(node.elts[0])
        node.elts[1:] = [self._check(el, el_ty)[0] for el in node.elts[1:]]
        return node, list_type(el_ty)

    def visit_DesugaredListComp(self, node: DesugaredListComp) -> tuple[ast.expr, Type]:
        node.generators, node.elt, elt_ty = synthesize_comprehension(
            node, node.generators, node.elt, self.ctx
        )
        result_ty = list_type(elt_ty)
        # Check the append method now, before we need it during compilation
        func = ENGINE.get_instance_func(result_ty, "append")
        assert isinstance(func, CheckableGenericDef)
        ENGINE.register_generic_use(func, (TypeArg(elt_ty),))
        return node, result_ty

    def visit_DesugaredGeneratorExpr(
        self, node: DesugaredGeneratorExpr
    ) -> tuple[ast.expr, Type]:
        # This is a generator in an arbitrary expression position. We don't support
        # generators as first-class value yet, so we always error out here. Special
        # cases where generator are allowed need to explicitly check for them (e.g. see
        # the handling of array comprehensions in the compiler for the `array` function)
        raise GuppyError(UnsupportedError(node, "Generator expressions"))

    def visit_UnaryOp(self, node: ast.UnaryOp) -> tuple[ast.expr, Type]:
        # We need to synthesise the argument type, so we can look up dunder methods
        node.operand, op_ty = self.synthesize(node.operand)

        # Special case for the `not` operation since it is not implemented via a dunder
        # method or control-flow
        if isinstance(node.op, ast.Not):
            node.operand, bool_ty = to_bool(node.operand, op_ty, self.ctx)
            return node, bool_ty

        # Check all other unary expressions by calling out to instance dunder methods
        op, display_name = unary_table[node.op.__class__]
        func = ENGINE.get_instance_func(op_ty, op)
        if func is None:
            raise GuppyTypeError(
                UnaryOperatorNotDefinedError(node.operand, op_ty, display_name)
            )
        return func.synthesize_call([node.operand], node, self.ctx)

    def _synthesize_binary(
        self,
        left_expr: ast.expr,
        right_expr: ast.expr,
        op: AstOp,
        node: ast.BinOp | ast.Compare,
    ) -> tuple[ast.expr, Type]:
        """Helper method to compile binary operators by calling out to dunder methods.

        For example, first try calling `__add__` on the left operand. If that fails, try
        `__radd__` on the right operand.
        """
        if op.__class__ not in binary_table:
            raise GuppyTypeError(UnsupportedError(node, "Operator", singular=True))
        lop, rop, display_name = binary_table[op.__class__]
        left_expr, left_ty = self.synthesize(left_expr)
        right_expr, right_ty = self.synthesize(right_expr)

        if func := ENGINE.get_instance_func(left_ty, lop):
            with suppress(GuppyError):
                return func.synthesize_call([left_expr, right_expr], node, self.ctx)

        if func := ENGINE.get_instance_func(right_ty, rop):
            with suppress(GuppyError):
                return func.synthesize_call([right_expr, left_expr], node, self.ctx)

        raise GuppyTypeError(
            # TODO: Is there a way to get the span of the operator?
            BinaryOperatorNotDefinedError(node, left_ty, right_ty, display_name)
        )

    def synthesize_instance_func(
        self,
        node: ast.expr,
        args: list[ast.expr],
        func_name: str,
        description: str,
        exp_sig: FunctionType | None = None,
        give_reason: bool = False,
    ) -> tuple[ast.expr, Type]:
        """Helper method for expressions that are implemented via instance methods.

        Raises a `GuppyTypeError` if the given instance method is not defined. The error
        message can be customized by passing an `err` string and an optional error
        reason can be printed.

        Optionally, the signature of the instance function can also be checked against a
        given expected signature.
        """
        node, ty = self.synthesize(node)

        # First try the normal lookup for methods defined directly on a concrete type.
        func = ENGINE.get_instance_func(ty, func_name)

        # A bound type variable such as `T: Booleable` does not have concrete instance
        # methods itself. Instead, the method may be provided by one of its protocol
        # bounds.
        if func is None and isinstance(ty, BoundTypeVar):
            from guppylang_internals.definition.protocol import CheckedProtocolDef

            proto_impls = self._protos_with_method_impl_by_ty(ty, func_name)

            match proto_impls:
                case []:
                    # Leave `func` as None so the existing missing-method error below
                    # is produced.
                    pass

                case [proto_impl]:
                    proto_def = ENGINE.get_checked(
                        proto_impl.def_id,
                        proto_impl.type_args,
                    )
                    assert isinstance(proto_def, CheckedProtocolDef)

                    member_id = proto_def.member_defs[func_name]
                    member_def = ENGINE.get_parsed(member_id)
                    assert isinstance(member_def, CallableDef)

                    func = member_def

                case _:
                    raise RequiresMonomorphizationError

        if func is None:
            err = BadProtocolError(node, ty, description)
            if give_reason and exp_sig is not None:
                err.add_sub_diagnostic(
                    BadProtocolError.MethodMissing(None, func_name, exp_sig)
                )
            raise GuppyTypeError(err)
        try:
            args, res_ty = func.synthesize_call([node, *args], node, self.ctx)
            if not (exp_sig and unify(exp_sig.output, res_ty, {}) is None):
                return args, res_ty
        except GuppyError:
            if not (exp_sig and unify(exp_sig, func.ty.unquantified()[0], {}) is None):
                raise
        # Improve/standardize the error message
        err = BadProtocolError(node, ty, description)
        err.add_sub_diagnostic(
            BadProtocolError.BadSignature(None, ty, func_name, exp_sig, func.ty)
        )
        raise GuppyError(err) from None

    def visit_BinOp(self, node: ast.BinOp) -> tuple[ast.expr, Type]:
        return self._synthesize_binary(node.left, node.right, node.op, node)

    def visit_Compare(self, node: ast.Compare) -> tuple[ast.expr, Type]:
        if len(node.comparators) != 1 or len(node.ops) != 1:
            raise InternalGuppyError(
                "BB contains chained comparison. Should have been removed during CFG "
                "construction."
            )
        left_expr, [op], [right_expr] = node.left, node.ops, node.comparators
        return self._synthesize_binary(left_expr, right_expr, op, node)

    def visit_Subscript(self, node: ast.Subscript) -> tuple[ast.expr, Type]:
        # Preserve self._use through type application.
        assert self._use is not None
        node.value, ty = self.synthesize(node.value, use=self._use)
        # Special case for subscripts on functions: Those are type applications
        if isinstance(ty, FunctionDefType):
            ty = ty.sig
        if isinstance(ty, FunctionType):
            inst = check_type_apply(ty, node, self.ctx)
            return instantiate_poly(node.value, ty, inst), ty.instantiate(inst)
        item_expr, item_ty = self.synthesize(node.slice)
        # Special case for tuples: Index needs to be known statically in order to infer
        # element type of subscript
        if isinstance(ty, TupleType):
            match item_expr:
                case ast.Constant(value=int(idx)):
                    if 0 <= idx < len(ty.element_types):
                        result_ty = ty.element_types[idx]
                        expr: ast.expr
                        if isinstance(node.value, PlaceNode):
                            tuple_place = TupleAccess(
                                node.value.place, result_ty, idx, None
                            )
                            expr = PlaceNode(place=tuple_place)
                        else:
                            expr = TupleAccessAndDrop(node.value, ty, idx)
                        return with_loc(node, expr), result_ty
                    else:
                        raise GuppyError(
                            TupleIndexOutOfBoundsError(
                                item_expr, idx, len(ty.element_types)
                            )
                        )
                case _:
                    raise GuppyTypeError(ExpectedError(item_expr, "an integer literal"))
        # Otherwise, it's a regular __getitem__ subscript
        # Give the item a unique name so we can refer to it later in case we also want
        # to compile a call to `__setitem__`
        item = Variable(next(tmp_vars), item_ty, item_expr)
        item_node = with_type(item_ty, with_loc(item_expr, PlaceNode(place=item)))
        # Check a call to the `__getitem__` instance function
        exp_sig = FunctionType(
            [
                FuncInput(ty, InputFlags.Inout),
                FuncInput(
                    ExistentialTypeVar.fresh("Key", True, True), InputFlags.NoFlags
                ),
            ],
            ExistentialTypeVar.fresh("Val", True, True),
        )
        getitem_expr, result_ty = self.synthesize_instance_func(
            node.value, [item_node], "__getitem__", "subscriptable", exp_sig
        )
        # Subscripting a place is itself a place
        if isinstance(node.value, PlaceNode):
            place = SubscriptAccess(
                node.value.place, item, result_ty, item_expr, getitem_expr
            )
            expr = PlaceNode(place=place)
        else:
            # If the subscript is not on a place, then there is no way to address the
            # other indices after this one has been projected out (e.g. `f()[0]` makes
            # you loose access to all elements besides 0).
            expr = SubscriptAccessAndDrop(
                item=item,
                item_expr=item_expr,
                getitem_expr=getitem_expr,
                original_expr=node,
            )
        return with_loc(node, expr), result_ty

    def visit_Call(self, node: ast.Call) -> tuple[ast.expr, Type]:
        if len(node.keywords) > 0:
            raise GuppyError(UnsupportedError(node.keywords[0], "Keyword arguments"))
        node.func, ty = self.synthesize(node.func, use=ExprUse.CALLEE)

        if isinstance(ty, FunctionDefType):
            node.func = function_def_value_to_function_value(node.func, ty)
            ty = ty.sig

        # First handle direct calls of user-defined functions and extension functions
        if isinstance(node.func, GlobalName):
            defn = self.ctx.globals[node.func.def_id]
            if isinstance(defn, CallableDef):
                try:
                    return defn.synthesize_call(node.args, node, self.ctx)
                except GuppyError as e:
                    _add_instance_call_on_type_hint(e, node.func)
                    raise

        # When calling a `PartialApply` node, we just move the args into this call
        if isinstance(node.func, PartialApply):
            node.args = [*node.func.args, *node.args]
            node.func = node.func.func
            return self.visit_Call(node)

        # Otherwise, it must be a function as a higher-order value, or a tensor
        if isinstance(ty, FunctionType):
            args, return_ty, inst = synthesize_call(ty, node.args, node, self.ctx, None)
            register_effects(self.ctx, [Effect.ANY])  # worst-case safe approximation
            node.func = instantiate_poly(node.func, ty, inst)
            return with_loc(node, LocalCall(func=node.func, args=args)), return_ty

        if isinstance(ty, BoundTypeVar) and (sig := resolve_callable_signature(ty)):
            # Not yet monomorphized, so not to be compiled; effects irrelevant.
            args, return_ty, inst = synthesize_call(
                sig, node.args, node, self.ctx, None
            )
            assert inst == (), "Callables are not generic"
            node.func = instantiate_poly(node.func, sig, inst)
            call = LocalCall(func=node.func, args=args)
            return with_loc(node, call), return_ty

        if isinstance(ty, TupleType) and (function_elems := parse_function_tensor(ty)):
            check_function_tensors_enabled(node.func)
            if any(f.parametrized for f in function_elems):
                raise GuppyError(
                    UnsupportedError(node.func, "Polymorphic function tensors")
                )

            tensor_ty = function_tensor_signature(function_elems)
            args, return_ty, inst = synthesize_call(
                tensor_ty, node.args, node, self.ctx, None
            )
            register_effects(self.ctx, [Effect.ANY])  # worst-case safe approximation
            # (we'll need to do better if tensored functions become non-experimental)
            assert len(inst) == 0

            return with_loc(
                node, TensorCall(func=node.func, args=args, tensor_ty=tensor_ty)
            ), return_ty

        elif f := ENGINE.get_instance_func(ty, "__call__"):
            if not f.is_static:
                # Check user-written arguments before adding the implicit instance.
                check_num_args(len(f.ty.inputs) - 1, len(node.args), node, f.ty)
            args = node.args if f.is_static else [node.func, *node.args]
            return f.synthesize_call(args, node, self.ctx)
        else:
            raise GuppyTypeError(NotCallableError(node.func, ty))

    def visit_MakeIter(self, node: MakeIter) -> tuple[ast.expr, Type]:
        node.value, ty = self.synthesize(node.value)
        flags = InputFlags.Owned if not ty.copyable else InputFlags.NoFlags
        exp_sig = FunctionType(
            [FuncInput(ty, flags)], ExistentialTypeVar.fresh("Iter", True, True)
        )
        expr, ty = self.synthesize_instance_func(
            node.value, [], "__iter__", "iterable", exp_sig, True
        )
        # Unwrap the size hint if present
        if is_sized_iter_type(ty) and node.unwrap_size_hint:
            expr, ty = self.synthesize_instance_func(expr, [], "unwrap_iter", "")

        # If the iterator was created by a `for` loop, we can add some extra checks to
        # produce nicer errors for linearity violations. Namely, `break` and `return`
        # are not allowed when looping over a non-copyable iterator (`continue` is
        # allowed)
        if not ty.droppable and isinstance(node.origin_node, ast.For):
            breaks = breaks_in_loop(node.origin_node) or return_nodes_in_ast(
                node.origin_node
            )
            if breaks:
                err = NonDroppableForBreakError(breaks[0])
                err.add_sub_diagnostic(
                    NonDroppableForBreakError.NonDroppableIteratorType(node, ty)
                )
                raise GuppyTypeError(err)
        return expr, ty

    def visit_IterNext(self, node: IterNext) -> tuple[ast.expr, Type]:
        node.value, ty = self.synthesize(node.value)
        flags = InputFlags.Owned if not ty.copyable else InputFlags.NoFlags
        exp_sig = FunctionType(
            [FuncInput(ty, flags)],
            option_type(TupleType([ExistentialTypeVar.fresh("T", True, True), ty])),
        )
        return self.synthesize_instance_func(
            node.value, [], "__next__", "an iterator", exp_sig, True
        )

    def visit_ListComp(self, node: ast.ListComp) -> tuple[ast.expr, Type]:
        raise InternalGuppyError(
            "BB contains `ListComp`. Should have been removed during CFG"
            f"construction: `{ast.unparse(node)}`"
        )

    def visit_ComptimeExpr(self, node: ComptimeExpr) -> tuple[ast.expr, Type]:
        python_val = eval_comptime_expr(node, self.ctx)
        if tyval := python_value_to_guppy(python_val, node):
            ty, val = tyval
            return with_loc(node, ast.Constant(value=val)), ty

        raise GuppyError(UnsupportedPythonValueError(node.value, type(python_val)))

    def visit_NamedExpr(self, node: ast.NamedExpr) -> tuple[ast.expr, Type]:
        raise InternalGuppyError(
            "BB contains `NamedExpr`. Should have been removed during CFG"
            f"construction: `{ast.unparse(node)}`"
        )

    def visit_BoolOp(self, node: ast.BoolOp) -> tuple[ast.expr, Type]:
        raise InternalGuppyError(
            "BB contains `BoolOp`. Should have been removed during CFG construction: "
            f"`{ast.unparse(node)}`"
        )

    def visit_IfExp(self, node: ast.IfExp) -> tuple[ast.expr, Type]:
        raise InternalGuppyError(
            "BB contains `IfExp`. Should have been removed during CFG construction: "
            f"`{ast.unparse(node)}`"
        )

    def generic_visit(self, node: ast.expr) -> NoReturn:
        """Called if no explicit visitor function exists for a node."""
        raise GuppyError(UnsupportedError(node, "This expression", singular=True))


def _add_instance_call_on_type_hint(guppyerror: GuppyError, func: GlobalName) -> None:
    """Add hint that the caller might mean to call an instance method on an instance."""
    if (
        (parent := DEF_STORE.type_member_parents.get(func.def_id))
        and not ENGINE.is_def_static(func.def_id)
        and func.id != "__new__"
        and isinstance(guppyerror.error, WrongNumberOfArgsError)
    ):
        # if this is a non-staticmethod method which is not
        # a constructor and gets called incorrectly we can add a hint
        guppyerror.error.add_sub_diagnostic(
            CallOnInstanceHelp(
                None,
                "method",
                func.id,
                f"{DEF_STORE.raw_defs[parent].name}(...).{func.id}(...)",
            )
        )


def check_type_against(
    act: Type, exp: Type, node: ast.expr, ctx: Context, kind: str = "expression"
) -> tuple[ast.expr, Subst, Inst]:
    """Checks a type against another type.

    Returns a substitution for the free variables the expected type and an instantiation
    for the parameters in the actual type. Note that the expected type may not be
    parameterized and the actual type may not contain free unification variables.
    """
    assert not isinstance(exp, FunctionType) or not exp.parametrized
    assert not act.unsolved_vars

    # If the actual type is a function item, we coerce it early to allow for generic to
    # be inferred below
    if isinstance(act, FunctionDefType) and isinstance(exp, FunctionType):
        node = function_def_value_to_function_value(node, act)
        act = act.sig

    # The actual type may be parametrized. In that case, we have to find an
    # instantiation to avoid higher-rank types.
    subst: Subst | None
    if isinstance(act, FunctionType | FunctionDefType) and act.parametrized:
        act_sig = act if isinstance(act, FunctionType) else act.sig
        unquantified, free_vars = act.unquantified()
        subst = unify(exp, unquantified, {})
        if subst is None:
            raise GuppyTypeError(TypeMismatchError(node, exp, act, kind))
        # Check that we have found a valid instantiation for all params
        for i, v in enumerate(free_vars):
            param = act_sig.params[i].name
            if v not in subst:
                err = TypeMismatchError(node, exp, act, kind)
                err.add_sub_diagnostic(TypeMismatchError.CantInferParam(None, param))
                raise GuppyTypeInferenceError(err)
            if subst[v].unsolved_vars:
                err = TypeMismatchError(node, exp, act, kind)
                err.add_sub_diagnostic(
                    TypeMismatchError.CantInstantiateFreeVars(None, param, subst[v])
                )
                raise GuppyTypeError(err)
        inst = tuple(subst[v].to_arg() for v in free_vars)
        subst = {v: t for v, t in subst.items() if v in exp.unsolved_vars}

        # Finally, check that the instantiation respects the linearity requirements
        check_inst(act_sig, inst, node)

        # Due to way signatures with borrowed values are handled in Guppy vs. how
        # they are handled in HUGR (explicit threading), we might need to adapt
        # the function value in terms of the calling convention.
        act_inst, exp_inst = act_sig.instantiate(inst), exp.substitute(subst)
        if not needs_adaptation(act_inst, exp_inst):
            return node, subst, inst
        return adapt_function_value(node, act_inst, exp_inst, inst, kind), subst, ()

    # Otherwise, we know that `act` has no unsolved type vars, so unification is trivial
    assert not act.unsolved_vars
    subst = unify(exp, act, {})
    if subst is None:
        # Maybe we can implicitly coerce `act` to `exp`
        if coerced := try_coerce_to(act, exp, node, ctx):
            return coerced, {}, ()
        raise GuppyTypeError(TypeMismatchError(node, exp, act, kind))

    exp_inst = exp.substitute(subst)
    # If inferred types aren't copyable/droppable as required, that also shows up as a
    # difference in borrowing. Don't adapt in that case: The caller reports the
    # clearer bound error instead of a confusing type mismatch.
    if not needs_adaptation(act, exp_inst) or _violates_bounds(subst):
        return node, subst, ()
    return adapt_function_value(node, act, exp_inst, (), kind), subst, ()


def _violates_bounds(subst: Subst) -> bool:
    """Whether a type variable is solved with a type that isn't copyable/droppable
    as required by the variable."""
    return any(
        isinstance(var, ExistentialTypeVar)
        and isinstance(ty, TypeBase)
        and ((var.copyable and not ty.copyable) or (var.droppable and not ty.droppable))
        for var, ty in subst.items()
    )


def adapt_function_value(
    node: ast.expr, source: Type, target: Type, inst: Inst, kind: str = "expression"
) -> ast.expr:
    """Adapts the function `node` of type `source` to the type `target`.

    The two types differ in which function arguments are borrowed, for example
    `int -> None` versus `Function[[T], None]` with `T := int`, which borrows its
    argument. The function is wrapped in a `FunctionCoercion` node so the compiler
    emits an adapter that bridges the two calling conventions. If `inst` is given, it
    is applied to the function first.

    Only functions that are referred to by name can be adapted, since the adapter has
    to call them directly. Raises a type error otherwise, or if no safe adapter exists.
    """
    # Tracing stores static function references in places. Recover the definition
    # so the adapter can call it directly.
    if (
        isinstance(source, FunctionType)
        and isinstance(node, PlaceNode)
        and isinstance(node.place, ComptimeVariable)
    ):
        from guppylang_internals.tracing.object import TracingDefMixin

        value = node.place.static_value
        if isinstance(value, TracingDefMixin):
            node = with_loc(node, make_global_name(value.wrapped.name, value.id))
    if inst and isinstance(node, GlobalName):
        # Keep the actual signature on the value loaded inside the adapter.
        node = make_type_apply(node, inst)
    node = with_type(source, node)
    # TODO: Once closures are no longer experimental, we could also adapt functions
    #  that are only known at runtime (function arguments, call results, functions
    #  stored in tuples or structs, ...) by capturing them in the adapter via a
    #  partial application. The same goes for functions that are passed to or returned
    #  from the adapted function (see `can_adapt_function`).
    if not (
        is_named_function(node)
        and isinstance(source, FunctionType)
        and isinstance(target, FunctionType)
        and can_adapt_function(source, target)
    ):
        err = TypeMismatchError(node, target, source, kind)
        add_underspecified_bounds_note(err, source, target)
        raise GuppyTypeError(err)
    return with_type(target, with_loc(node, FunctionCoercion(node, source, target)))


def is_named_function(node: ast.expr) -> bool:
    """Whether an expression refers to a function definition by name."""
    match node:
        case GlobalName(def_id=def_id) | TypeApply(value=GlobalName(def_id=def_id)):
            return isinstance(ENGINE.get_parsed(def_id), CallableDef)
    return False


def borrowing_differs(act: Type, exp: Type) -> bool:
    """Whether two types match except for which function arguments are borrowed."""
    if isinstance(act, FunctionDefType):
        act = act.sig
    return unify(exp, act, {}) is not None and needs_adaptation(act, exp)


def add_underspecified_bounds_note(err: "Error", act: Type, exp: Type) -> None:
    """Explains a mismatch between two types that only differ in which function
    arguments are borrowed, unless the types already show the difference."""
    if isinstance(act, FunctionDefType):
        act = act.sig
    # If one of the arguments is annotated as `@owned`, the difference is visible in
    # the types. Otherwise, the argument is borrowed without that being visible, which
    # only happens if its type is a generic parameter that isn't `Copy`
    if not ownership_differs(act, exp):
        err.add_sub_diagnostic(TypeMismatchError.UnderspecifiedBounds(None))


def try_coerce_to(
    act: Type, exp: Type, node: ast.expr, ctx: Context
) -> ast.expr | None:
    """Tries to implicitly coerce an expression to a different type.

    Returns the coerced expression or `None` if the type cannot be implicitly coerced.
    """
    # Function items coerce into opaque function types
    if isinstance(act, FunctionDefType) and isinstance(exp, FunctionType):
        if act.sig == exp:
            return function_def_value_to_function_value(node, act)
        if borrowing_differs(act, exp):
            # Continue with the function value, which we might be able to adapt below
            node, act = function_def_value_to_function_value(node, act), act.sig

    # Functions that are referred to by name (including specializations like
    # `f[int]`) also coerce into function types that borrow arguments differently,
    # as long as we can adapt them
    if (
        isinstance(act, FunctionType)
        and isinstance(exp, FunctionType)
        and is_named_function(node)
        and borrowing_differs(act, exp)
        and can_adapt_function(act, exp)
    ):
        return adapt_function_value(node, act, exp, ())

    # We also support implicit coercions of numeric types
    if not isinstance(act, NumericType) or not isinstance(exp, NumericType):
        return None
    # Ordering on `NumericType.Kind` defines the coercion relation
    if act.kind < exp.kind:
        name = f"__{exp.kind.name.lower()}__"
        f = ENGINE.get_instance_func(act, name)
        assert f is not None
        call = fake_call(name, node, [node])
        node, subst = f.check_call([node], exp, call, ctx)
        assert len(subst) == 0, "Coercion methods are not generic"
        return node
    return None


def coerces_to(act: Type, exp: Type) -> bool:
    """Checks whether `act` implicitly coerces to `exp`.

    Unlike `try_coerce_to`, this function just performs the check but does not emit any
    code to actually perform the coercion.
    """
    function_coercion = (
        isinstance(act, FunctionDefType)
        and isinstance(exp, FunctionType)
        and act.sig == exp
    )
    numeric_coercion = (
        isinstance(act, NumericType)
        and isinstance(exp, NumericType)
        and act.kind < exp.kind
    )
    return function_coercion or numeric_coercion


def coerce_to_common(ty1: Type, ty2: Type) -> Type | None:
    """Checks whether two types implicitly coerce to a common type.

    Returns the resulting type or `None` if there is no such type.
    """
    # First, check if one coerces to the other or vice versa
    if coerces_to(ty1, ty2):
        return ty2
    if coerces_to(ty2, ty1):
        return ty1
    # The only other supported case at the moment is coercing both to an opaque function
    if (
        isinstance(ty1, FunctionDefType)
        and isinstance(ty2, FunctionDefType)
        and ty1.sig == ty2.sig
    ):
        return ty1.sig
    return None


def function_def_value_to_function_value(
    expr: ast.expr, ty: FunctionDefType
) -> ast.expr:
    """Coerces a definition-specific function value to its opaque function type.

    Global function items can be replaced by a `GlobalName` since the definition id
    uniquely identifies them. Nested functions are materialized as local values, so
    their expression must be preserved to retain a possible closure.
    """
    if isinstance(ty, NestedFunctionDefType) and are_capturing_closures_enabled():
        # We don't record whether individual nested functions capture anything,
        # so conservatively assume it might.
        return with_type(ty.sig, expr)
    name = ENGINE.get_parsed(ty.def_id).name
    return with_type(ty.sig, with_loc(expr, make_global_name(name, ty.def_id)))


def check_type_apply(ty: FunctionType, node: ast.Subscript, ctx: Context) -> Inst:
    """Checks a `f[T1, T2, ...]` type application of a generic function."""
    func = node.value
    arg_exprs = (
        node.slice.elts
        if isinstance(node.slice, ast.Tuple) and len(node.slice.elts) > 0
        else [node.slice]
    )
    globals = ctx.globals

    if not ty.parametrized:
        func_name = globals[func.def_id].name if isinstance(func, GlobalName) else None
        raise GuppyError(TypeApplyNotGenericError(node, func_name))

    exp, act = len(ty.params), len(arg_exprs)
    assert exp > 0
    assert act > 0
    if exp != act:
        if exp < act:
            span = Span(to_span(arg_exprs[exp]).start, to_span(arg_exprs[-1]).end)
        else:
            span = Span(to_span(arg_exprs[-1]).end, to_span(node).end)
        err = WrongNumberOfArgsError(span, exp, act, detailed=True, is_type_apply=True)
        err.add_sub_diagnostic(WrongNumberOfArgsError.SignatureHint(None, ty))
        raise GuppyError(err)

    # Other call, not interested
    inst = tuple(arg_from_ast(node, ctx.parsing_ctx) for node in arg_exprs)
    check_all_args(ty.params, inst, "", node, arg_exprs)
    return inst


def check_num_args(
    exp: int, act: int, node: AstNode, sig: FunctionType | None = None
) -> None:
    """Checks that the correct number of arguments have been passed to a function."""
    if exp == act:
        return
    span, detailed = to_span(node), False
    if isinstance(node, ast.Call):
        # We can construct a nicer error span if we know it's a regular call
        detailed = True
        if exp < act:
            span = Span(to_span(node.args[exp]).start, to_span(node.args[-1]).end)
        elif act > 0:
            span = Span(to_span(node.args[-1]).end, to_span(node).end)
        else:
            span = Span(to_span(node.func).end, to_span(node).end)
    err = WrongNumberOfArgsError(span, exp, act, detailed)
    if sig:
        err.add_sub_diagnostic(WrongNumberOfArgsError.SignatureHint(None, sig))
    raise GuppyTypeError(err)


def type_check_args(
    inputs: list[ast.expr],
    func_ty: FunctionType,
    quantified_func_ty: FunctionType,
    subst: Subst,
    free_var_mapping: Mapping[ExistentialVar, Parameter],
    ctx: Context,
    node: AstNode,
) -> tuple[list[ast.expr], Subst]:
    """Checks the arguments of a function call and infers free type variables.

    We expect that parameters have been replaced with free unification variables.
    Checks that all unification variables can be inferred.
    """
    assert not func_ty.parametrized
    check_num_args(len(func_ty.inputs), len(inputs), node, func_ty)

    new_args: list[ast.expr] = []
    comptime_args = iter(func_ty.comptime_args)
    for inp, func_inp in zip(inputs, func_ty.inputs, strict=True):
        a, s = ExprChecker(ctx).check(inp, func_inp.ty.substitute(subst), "argument")
        # For each new substitution we find for any previously uninstantiated parameter,
        # we check it in order to possibly infer more substitutions through protocol
        # checking.
        for var in s:
            if var in free_var_mapping:
                param = free_var_mapping[var]
                arg = s[var].to_arg()
                match param, arg:
                    case TypeParam(), TypeArg() as arg:
                        try:
                            check_arg, check_subst = param.check_arg(arg, a)
                        except GuppyTypeError as err:
                            unsatisfied_bound = (
                                "copyable"
                                if param.must_be_copyable and not arg.ty.copyable
                                else (
                                    "droppable"
                                    if param.must_be_droppable and not arg.ty.droppable
                                    else None
                                )
                            )
                            if unsatisfied_bound is not None:
                                err.error.add_sub_diagnostic(
                                    TypeParamBoundErrorNote(
                                        None,
                                        param,
                                        quantified_func_ty,
                                        arg.ty,
                                        unsatisfied_bound,
                                    )
                                )
                            raise
                        subst |= check_subst
                        subst[var] = check_arg.ty
                    case ConstParam(), ConstArg() as arg:
                        subst[var] = param.check_arg(arg, a).const
                    case TypeParam(), _:
                        raise GuppyError(
                            KindMismatch(node, str(arg), str(param), "Type")
                        )
                    case ConstParam(), _:
                        raise GuppyError(
                            KindMismatch(node, str(arg), str(param), "Const")
                        )
        subst |= s
        if InputFlags.Inout in func_inp.flags and isinstance(a, PlaceNode):
            a.place = check_place_assignable(
                a.place, ctx, a, "able to borrow subscripted elements"
            )
        if InputFlags.Comptime in func_inp.flags:
            comptime_arg = next(comptime_args)
            const = comptime_arg.const.substitute(subst)
            s = check_comptime_arg(a, const, func_inp.ty.substitute(subst), subst)
            subst |= s
        new_args.append(a)
    assert next(comptime_args, None) is None

    # Check whether we have found instantiations for all unification variables occurring
    # in the input types
    for inp in func_ty.inputs:
        if not set.issubset(inp.ty.unsolved_vars, subst.keys()):
            raise GuppyTypeInferenceError(
                TypeInferenceError(node, inp.ty.substitute(subst))
            )

    # We also have to check that we found instantiations for all vars in the return type
    if not set.issubset(func_ty.output.unsolved_vars, subst.keys()):
        raise GuppyTypeInferenceError(
            TypeInferenceError(node, func_ty.output.substitute(subst))
        )
    return new_args, subst


def check_place_assignable(
    place: Place, ctx: Context, node: ast.expr, reason: str
) -> Place:
    """Performs additional checks for assignments to places, for example for borrowed
    place arguments after function returns.

    In particular, we need to check that places involving `place[item]` subscripts
    implement the corresponding `__setitem__` method.
    """
    match place:
        case Variable():
            return place
        case FieldAccess(parent=parent):
            return replace(
                place, parent=check_place_assignable(parent, ctx, node, reason)
            )
        case SubscriptAccess(parent=parent, item=item, ty=ty):
            # Create temporary variable for the setitem value
            tmp_var = Variable(next(tmp_vars), item.ty, node)
            # Check a call to the `__setitem__` instance function
            exp_sig = FunctionType(
                [
                    FuncInput(parent.ty, InputFlags.Inout),
                    FuncInput(
                        # Due to potential coercions that were applied during the
                        # `__getitem__` call (e.g. coercing a nat index to int), we're
                        # not allowed to rely on `item.ty` here.
                        # See https://github.com/CQCL/guppylang/issues/1356
                        ExistentialTypeVar.fresh("T", True, True),
                        InputFlags.NoFlags,
                    ),
                    FuncInput(ty, InputFlags.Owned),
                ],
                NoneType(),
            )
            setitem_args: list[ast.expr] = [
                with_type(parent.ty, with_loc(node, PlaceNode(parent))),
                with_type(item.ty, with_loc(node, PlaceNode(item))),
                with_type(ty, with_loc(node, PlaceNode(tmp_var))),
            ]
            setitem_call, _ = ExprSynthesizer(ctx).synthesize_instance_func(
                setitem_args[0],
                setitem_args[1:],
                "__setitem__",
                reason,
                exp_sig,
                True,
            )
            return replace(place, setitem_call=SetitemCall(setitem_call, tmp_var))
        case TupleAccess(parent=parent):
            return replace(
                place, parent=check_place_assignable(parent, ctx, node, reason)
            )


def check_comptime_arg(
    arg: ast.expr, exp_const: Const, ty: Type, subst: Subst | None
) -> Subst:
    """Checks that an expression can be passes as a valid `@comptime` argument.

    Also checks that the value matches the provided constant. Returns a substitution
    that solves any existential variables occurring in provided constant.
    """
    const: Const
    match arg:
        case ast.Constant(value=v):
            const = ConstValue(ty, v)
        case PlaceNode(place=ComptimeVariable(ty=ty, static_value=v)):
            const = ConstValue(ty, v)
        case DummyGenericParamValue(var=var):
            const = var
        case arg:
            # Anything else is considered unknown at comptime, but we can give some
            # nicer error hints by inspecting in more detail
            err = ComptimeUnknownError(arg, "argument")
            s: SubDiagnostic
            match arg:
                case PlaceNode(place=place) if place.root.is_func_input:
                    s = ComptimeUnknownError.InputHint(place.defined_at, place)
                case PlaceNode(place=place) if not is_tmp_var(place.root.name):
                    s = ComptimeUnknownError.VariableHint(place.defined_at, place)
                case arg:
                    s = ComptimeUnknownError.FallbackHint(arg)
            err.add_sub_diagnostic(s)
            err.add_sub_diagnostic(ComptimeUnknownError.Feedback(None))
            raise GuppyError(err)
    # Unify with expected constant to check and maybe infer some variables
    subst = unify_const(exp_const, const, subst)
    if subst is None:
        raise GuppyError(ConstMismatchError(arg, exp_const, const))
    return subst


def register_effects(ctx: Context, effects: Iterable[Effect]) -> None:
    """Registers known effects for the function currently being checked."""
    assert ctx.current_caller is not None
    ENGINE.register_effects(ctx.current_caller, effects)


def synthesize_call(
    func_ty: FunctionType,
    args: list[ast.expr],
    node: AstNode,
    ctx: Context,
    callee: CallableDef | None,
) -> tuple[list[ast.expr], Type, Inst]:
    """Synthesizes the return type of a function call.

    Returns an annotated argument list, the synthesized return type, and an
    instantiation for the quantifiers in the function type.
    """
    assert not func_ty.unsolved_vars
    check_num_args(len(func_ty.inputs), len(args), node, func_ty)

    # Replace quantified variables with free unification variables and try to infer an
    # instantiation by checking the arguments
    unquantified, free_vars = func_ty.unquantified()
    var_mapping = {}
    inst_tele: list[Argument | None] = [None for _ in free_vars]
    for ix, (var, param) in enumerate(zip(free_vars, func_ty.params, strict=True)):
        var_mapping[var] = param.instantiate_bounds(inst_tele)
        if isinstance(var, ExistentialTypeVar):
            inst_tele[ix] = TypeArg(var)
        elif isinstance(var, ExistentialConstVar):
            inst_tele[ix] = ConstArg(var)

    args, subst = type_check_args(
        args, unquantified, func_ty, {}, var_mapping, ctx, node
    )

    # Success implies that the substitution is closed
    assert all(not t.unsolved_vars for t in subst.values())
    inst = check_all_solved(subst, free_vars, func_ty, node)

    # Finally, check that the instantiation respects the linearity requirements
    check_inst(func_ty, inst, node)

    # Register this call in the callgraph.
    if callee is not None:
        ENGINE.register_call(ctx, callee, inst, node)

    return args, unquantified.output.substitute(subst), inst


def check_call(
    func_ty: FunctionType,
    inputs: list[ast.expr],
    ty: Type,
    node: AstNode,
    ctx: Context,
    callee: CallableDef | None,
    *,
    kind: str = "expression",
) -> tuple[list[ast.expr], Subst, Inst]:
    """Checks the return type of a function call against a given type.

    Returns an annotated argument list, a substitution for the free variables in the
    expected type, and an instantiation for the quantifiers in the function type.
    """
    assert not func_ty.unsolved_vars
    check_num_args(len(func_ty.inputs), len(inputs), node, func_ty)

    # When checking, we can use the information from the expected return type to infer
    # some type arguments. However, this pushes errors inwards. For example, given a
    # function `foo: forall T. T -> T`, the following type mismatch would be reported:
    #
    #       x: int = foo(None)
    #                    ^^^^  Expected argument of type `int`, got `None`
    #
    # But the following error location would be more intuitive for users:
    #
    #       x: int = foo(None)
    #                ^^^^^^^^^  Expected expression of type `int`, got `None`
    #
    # In other words, if we can get away with synthesising the call without the extra
    # information from the expected type, we should do that to improve the error.

    # TODO: The approach below can result in exponential runtime in the worst case.
    #  However the bad case, e.g. `x: int = foo(foo(...foo(?)...))`, shouldn't be common
    #  in practice. Can we do better than that?

    # synthesize_call may modify args and node in place,
    # hence we deepcopy them before passing in the function
    node_copy = copy.deepcopy(node)
    inputs_copy = copy.deepcopy(inputs)

    try:
        inputs, synth, inst = synthesize_call(func_ty, inputs, node, ctx, callee)
        subst = unify(ty, synth, {})
        if subst is None:
            raise GuppyTypeError(TypeMismatchError(node, ty, synth, kind))
        else:
            check_call_result_needs_no_adaptation(
                synth, ty.substitute(subst), subst, node, kind
            )
            return inputs, subst, inst
    except GuppyTypeInferenceError:
        pass

    # Restore the state of these values from before they were potentially
    # modified by `synthesize_call`.
    inputs = inputs_copy
    node = node_copy

    # If synthesis fails, we try again, this time also using information from the
    # expected return type
    unquantified, free_vars = func_ty.unquantified()
    subst = unify(ty, unquantified.output, {})
    if subst is None:
        raise GuppyTypeError(TypeMismatchError(node, ty, unquantified.output, kind))

    # Replace quantified variables with free unification variables and try to infer an
    # instantiation by checking the arguments
    var_mapping = {}
    inst_tele: list[Argument | None] = [None for _ in free_vars]
    for ix, (var, param) in enumerate(zip(free_vars, func_ty.params, strict=True)):
        var_mapping[var] = param.instantiate_bounds(inst_tele)
        if isinstance(var, ExistentialTypeVar):
            inst_tele[ix] = TypeArg(var)
        elif isinstance(var, ExistentialConstVar):
            inst_tele[ix] = ConstArg(var)
    # Try to infer more by checking against the arguments
    inputs, subst = type_check_args(
        inputs, unquantified, func_ty, subst, var_mapping, ctx, node
    )

    # Also make sure we found an instantiation for all free vars in the type we're
    # checking against
    if not set.issubset(ty.unsolved_vars, subst.keys()):
        unsolved = (subst.keys() - ty.unsolved_vars).pop()
        err = TypeMismatchError(node, ty, func_ty.output.substitute(subst))
        err.add_sub_diagnostic(
            TypeMismatchError.CantInferParam(None, unsolved.display_name)
        )
        raise GuppyTypeInferenceError(err)

    # Success implies that the substitution is closed
    assert all(not t.unsolved_vars for t in subst.values())
    inst = check_all_solved(subst, free_vars, func_ty, node)
    act_ty, exp_ty = unquantified.output.substitute(subst), ty.substitute(subst)
    subst = {v: t for v, t in subst.items() if v in ty.unsolved_vars}

    # Finally, check that the instantiation respects the linearity requirements
    check_inst(func_ty, inst, node)
    check_call_result_needs_no_adaptation(act_ty, exp_ty, subst, node, kind)

    # Register this call in the callgraph.
    if callee is not None:
        ENGINE.register_call(ctx, callee, inst, node)

    return inputs, subst, inst


def check_call_result_needs_no_adaptation(
    act: Type, exp: Type, subst: Subst, node: AstNode, kind: str
) -> None:
    """Checks that the result of a call borrows function arguments as expected.

    Call results are only known at runtime, so they can't be adapted (see
    `adapt_function_value`).
    """
    # See `check_type_against` for why we leave bound violations to the caller
    if needs_adaptation(act, exp) and not _violates_bounds(subst):
        err = TypeMismatchError(node, exp, act, kind)
        add_underspecified_bounds_note(err, act, exp)
        raise GuppyTypeError(err)


def check_all_solved(
    subst: Subst,
    free_vars: Sequence[ExistentialVar],
    func_ty: FunctionType,
    loc: AstNode,
) -> Inst:
    """Checks that a substitution solves all parameters of a function.

    Using 3.12 generic syntax, users can declare parameters that don't occur in the
    signature. Those will remain unsolved, even after unifying all function arguments,
    so we have to perform this extra check.

    Returns an instantiation of all free variables, or emits a user error if some are
    not solved.
    """
    for v in free_vars:
        if v not in subst:
            err = ParameterInferenceError(loc, v.display_name)
            err.add_sub_diagnostic(ParameterInferenceError.SignatureHint(None, func_ty))
            raise GuppyTypeInferenceError(err)
    return tuple(subst[v].to_arg() for v in free_vars)


def check_inst(func_ty: FunctionType, inst: Inst, node: AstNode) -> None:
    """Checks if an instantiation is valid.

    Makes sure that the linearity requirements are satisfied.
    """
    for param, arg in zip(func_ty.params, inst, strict=True):
        param = param.instantiate_bounds(inst)

        # Give a more informative error message for linearity issues
        if isinstance(param, TypeParam) and isinstance(arg, TypeArg):
            if param.must_be_copyable and not arg.ty.copyable:
                raise GuppyTypeError(
                    NonLinearInstantiateError(node, param, func_ty, arg.ty)
                )
            if param.must_be_droppable and not arg.ty.droppable:
                raise GuppyTypeError(
                    NonLinearInstantiateError(node, param, func_ty, arg.ty)
                )
        # For everything else, we fall back to the default checking implementation
        param.check_arg(arg, node)


def make_global_name(id: str, def_id: DefId) -> GlobalName:
    defn = ENGINE.get_parsed(def_id)
    if isinstance(defn, CheckableGenericDef) and not defn.params:
        # If the defn has params, it will have to be subject to a
        # TypeApply or turned into a GlobalCall, which will register.
        ENGINE.register_generic_use(defn, ())

    return GlobalName(id, def_id)


def make_global_call(
    defn: CallableDef, args: list[ast.expr], type_args: Inst
) -> GlobalCall:
    if isinstance(defn, CheckableGenericDef):
        ENGINE.register_generic_use(defn, type_args)
    return GlobalCall(defn, args, type_args)


def make_type_apply(node: ast.expr, inst: Inst) -> ast.expr:
    """Makes a new TypeApply node, registering that the target is used with the
    specified type arguments."""
    match node:
        case GlobalName(def_id=def_id):
            defn = ENGINE.get_parsed(def_id)
            assert isinstance(defn, CheckableGenericDef)
            ENGINE.register_generic_use(defn, inst)
        case _:
            raise InternalGuppyError(f"Unhandled case: applying type args to {node}")
    return with_loc(node, TypeApply(node, inst))


def instantiate_poly(node: ast.expr, ty: FunctionType, inst: Inst) -> ast.expr:
    """Instantiates quantified type arguments in a function."""
    assert len(ty.params) == len(inst)
    if len(inst) > 0:
        # Partial applications need to be instantiated on the inside
        if isinstance(node, PartialApply):
            full_ty = get_type(node.func)
            assert isinstance(full_ty, FunctionType)
            assert full_ty.params == ty.params
            node.func = instantiate_poly(node.func, full_ty, inst)
        else:
            node = make_type_apply(with_type(ty, node), inst)
        return with_type(ty.instantiate(inst), node)
    return with_type(ty, node)


def to_bool(node: ast.expr, node_ty: Type, ctx: Context) -> tuple[ast.expr, Type]:
    """Tries to turn a node into a bool"""
    if is_bool_type(node_ty):
        return node, node_ty
    synth = ExprSynthesizer(ctx)
    exp_sig = FunctionType([FuncInput(node_ty, InputFlags.Inout)], bool_type())
    try:
        return synth.synthesize_instance_func(
            node, [], "__bool__", "truthy", exp_sig, True
        )
    except GuppyError:
        if not node_ty.copyable:
            # Linear types may implement a `__consume_as_bool__` method that consumes
            # the value, instead of borrowing it.
            exp_sig = FunctionType([FuncInput(node_ty, InputFlags.Owned)], bool_type())
            return synth.synthesize_instance_func(
                node, [], "__consume_as_bool__", "truthy", exp_sig, True
            )
        raise


def synthesize_comprehension(
    node: AstNode, gens: list[DesugaredGenerator], elt: ast.expr, ctx: Context
) -> tuple[list[DesugaredGenerator], ast.expr, Type]:
    """Helper function to synthesize the element type of a list comprehension."""
    # If there are no more generators left, we can check the list element
    if not gens:
        elt, elt_ty = ExprSynthesizer(ctx).synthesize(elt)
        return gens, elt, elt_ty

    # Check the first generator
    gen, *gens = gens
    gen, inner_ctx = check_generator(gen, ctx)

    # Check remaining generators in inner context
    gens, elt, elt_ty = synthesize_comprehension(node, gens, elt, inner_ctx)

    return [gen, *gens], elt, elt_ty


def check_generator(
    gen: DesugaredGenerator, ctx: Context
) -> tuple[DesugaredGenerator, Context]:
    """Helper function to check a single generator.

    Returns the type annotated generator together with a new nested context in which the
    generator variables are bound.
    """
    from guppylang_internals.checker.stmt_checker import StmtChecker

    # Check the iterator in the outer context
    gen.iter_assign = StmtChecker(ctx).visit_Assign(gen.iter_assign)

    # The rest is checked in a new nested context to ensure that variables don't escape
    # their scope
    inner_locals: Locals[str, Variable] = Locals({}, parent_scope=ctx.locals)
    inner_ctx = Context(
        ctx.globals,
        inner_locals,
        ctx.generic_param_inst,
        current_caller=ctx.current_caller,
        modifier_ctx=ctx.modifier_ctx,
        quantum_scope=ctx.quantum_scope,
    )
    expr_sth, stmt_chk = ExprSynthesizer(inner_ctx), StmtChecker(inner_ctx)
    gen.iter, iter_ty = expr_sth.visit(gen.iter)
    gen.iter = with_type(iter_ty, gen.iter)

    # The type returned by `next_call` is `Option[tuple[elt_ty, iter_ty]]`
    gen.next_call, option_ty = expr_sth.synthesize(gen.next_call)
    next_ty = get_element_type(option_ty)
    assert isinstance(next_ty, TupleType)
    [elt_ty, _] = next_ty.element_types
    gen.target = stmt_chk._check_assign(gen.target, gen.next_call, elt_ty)

    # Check `if` guards
    for i in range(len(gen.ifs)):
        gen.ifs[i], if_ty = expr_sth.synthesize(gen.ifs[i])
        gen.ifs[i], _ = to_bool(gen.ifs[i], if_ty, inner_ctx)

    return gen, inner_ctx


def eval_comptime_expr(node: ComptimeExpr, ctx: Context) -> Any:
    """Evaluates a `comptime(...)` expression."""
    # The method we used for obtaining the Python variables in scope only works in
    # CPython (see `get_py_scope()`).
    if sys.implementation.name != "cpython":
        raise GuppyError(ComptimeExprNotCPythonError(node))

    # Ensure that any modifications to sys.excepthook performed in the `eval` call
    # (e.g. through `@hide_trace`-decorated Guppy callables) are rolled back to the
    # current exception hook when `eval` exits. Without this, exceptions raised
    # during `eval` may cause the sys.excepthook to render raw tracebacks instead
    # of formatted diagnostics.
    try:
        with saved_exception_hook():
            python_val = eval(ast.unparse(node.value), DummyEvalDict(ctx, node.value))  # noqa: S307
    except DummyEvalDict.GuppyVarUsedError as e:
        raise GuppyError(ComptimeExprNotStaticError(e.node or node, e.var)) from None
    except DummyEvalDict.GuppyTypeVarUsedError as e:
        raise GuppyError(ComptimeExprTypeVarError(e.node or node, e.var)) from None
    except DummyEvalDict.UnboundGenericVarUsedError as e:
        raise GuppyError(
            ComptimeExprUnboundGenericError(e.node or node, e.var)
        ) from None
    except GuppyComptimeError as e:
        raise GuppyError(ComptimeGuppyObjectError(node.value, str(e))) from e
    except RequiresMonomorphizationError:
        raise
    except Exception as e:
        # Remove the top frame pointing to the `eval` call from the stack trace
        tb = e.__traceback__.tb_next if e.__traceback__ else None
        tb_formatted = "".join(traceback.format_exception(type(e), e, tb))
        raise GuppyError(ComptimeExprEvalError(node.value, tb_formatted)) from e
    return python_val


def python_value_to_guppy(
    v: Any, node: ast.AST, type_hint: Type | None = None
) -> tuple[Type, Any] | None:
    """Checks that a Python value can be reified as a Guppy value.

    Returns both the corresponding Guppy type and a converted value that Guppy
    can read.

    Accepts an optional `type_hint` for the expected expression type that is used to
    infer a more precise type (e.g. distinguishing between `int` and `nat`). Note that
    invalid hints are ignored, i.e. no user error are emitted.

    Comptime values must be immutable. Both for semantics reasons (comptime
    values are copyable, and their ownership can't be restricted) and for
    implementation reasons, which assumes that comptime values are hashable. In
    addition to determining the Guppy type of the input Python value, this
    function converts mutable values to immutable ones (currently `list` ->
    `frozenlist`).

    Returns `None` if the Python value cannot be represented in Guppy.

    """
    match v:
        case bool():
            return bool_type(), v
        case str():
            return string_type(), v
        # Only resolve `int` to `nat` if the user specifically asked for it
        case int(n) if type_hint == nat_type() and n >= 0:
            _int_bounds_check(n, node, signed=False)
            return nat_type(), v
        # Otherwise, default to `int` for consistency with Python
        case int(n):
            _int_bounds_check(n, node, signed=True)
            return int_type(), v
        case float():
            return float_type(), v
        case tuple(elts):
            hints = (
                type_hint.element_types
                if isinstance(type_hint, TupleType)
                and len(elts) == len(type_hint.element_types)
                else len(elts) * [None]
            )
            tys: list[Type] = []
            vals: list[Any] = []
            for elt, hint in zip(elts, hints, strict=True):
                tyval = python_value_to_guppy(elt, node, hint)
                if tyval is None:
                    err = UnsupportedPythonValueError(node, type(elt))
                    err.add_sub_diagnostic(
                        UnsupportedPythonValueError.InContainer(None, tuple)
                    )
                    raise GuppyError(err)
                ty, val = tyval
                tys.append(ty)
                vals.append(val)
            return TupleType(tys), tuple(vals)
        case list():
            return _python_list_to_guppy(v, node, type_hint)
        # For the sake of idempotence, let's support already elaborated values
        # as well. It may not matter, but it's safer.
        case frozenlist():
            return _python_list_to_guppy(v, node, type_hint)
        case None:
            return NoneType(), v
        case _:
            return None


def _int_bounds_check(value: int, node: AstNode, signed: bool) -> None:
    bit_width = 1 << NumericType.INT_WIDTH
    if signed:
        max_v = (1 << (bit_width - 1)) - 1
        min_v = -(1 << (bit_width - 1))
    else:
        max_v = (1 << bit_width) - 1
        min_v = 0
    if value < min_v or value > max_v:
        err = IntOverflowError(node, signed, bit_width, value < min_v)
        raise GuppyTypeError(err)


def _python_list_to_guppy(
    vs: Sequence[Any], node: ast.AST, type_hint: Type | None
) -> tuple[OpaqueType, Any] | None:
    """Turns a Python list into a Guppy type.

    Returns `None` if the list contains different types or types that are not
    representable in Guppy.
    """
    if len(vs) == 0:
        return (
            frozenarray_type(ExistentialTypeVar.fresh("T", True, True), 0),
            frozenlist(()),
        )

    # All the list elements must have a unifiable types
    v, *rest = vs
    elt_hint = (
        get_element_type(type_hint)
        if type_hint and is_frozenarray_type(type_hint)
        else None
    )
    el_tyval = python_value_to_guppy(v, node, elt_hint)
    if el_tyval is None:
        err = UnsupportedPythonValueError(node, type(v))
        err.add_sub_diagnostic(UnsupportedPythonValueError.InContainer(None, list))
        raise GuppyError(err)
    (el_ty, fst_val) = el_tyval
    vals: list[Any] = [fst_val]
    for v in rest:
        tyval = python_value_to_guppy(v, node, elt_hint)
        if tyval is None:
            err = UnsupportedPythonValueError(node, type(v))
            err.add_sub_diagnostic(UnsupportedPythonValueError.InContainer(None, list))
            raise GuppyError(err)
        ty, val = tyval
        vals.append(val)
        if (subst := unify(ty, el_ty, {})) is None:
            raise GuppyError(ComptimeExprIncoherentListError(node))
        el_ty = el_ty.substitute(subst)
    return (frozenarray_type(el_ty, len(vs)), frozenlist(tuple(vals)))
