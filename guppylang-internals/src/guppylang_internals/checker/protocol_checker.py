from abc import ABC
from collections.abc import Mapping
from dataclasses import dataclass

from guppylang_internals.checker.errors.type_errors import (
    AmbiguousProtocol,
    CouldntInferProtoArgs,
    DoesntImplementProtocol,
    FirstArgNotProtocol,
    ProtocolMemberMissing,
    SignatureDoesntMatchProto,
    UnitaryFlagMismatchHint,
)
from guppylang_internals.definition.common import DefId
from guppylang_internals.definition.protocol import CheckedProtocolDef
from guppylang_internals.engine import ENGINE
from guppylang_internals.error import GuppyError
from guppylang_internals.span import ToSpan
from guppylang_internals.tys.arg import Argument, ConstArg, TypeArg
from guppylang_internals.tys.const import BoundConstVar
from guppylang_internals.tys.protocol import ProtocolInst
from guppylang_internals.tys.subst import Inst, Subst, Substituter
from guppylang_internals.tys.ty import (
    BoundTypeVar,
    FunctionType,
    Type,
    unify,
    unify_type_args,
)


@dataclass(frozen=True)
class ImplProofBase(ABC):
    """Base class for "ImplProofs" - proofs that the `proto` protocol instantiation is
    implemented by type `ty`."""

    proto: ProtocolInst
    ty: Type


@dataclass(frozen=True)
class ConcreteImplProof(ImplProofBase):
    #: For each protocol member, the concrete function that implements it together with
    #: an instantiation of the type parameters of the implementation. This could refer
    #: to bound variables specified by the protocol method.
    #: If we have a protocol `def foo[T](x: T, y: int)` and implementation
    #: `def foo[A, B](x: A, y: B)`, then the instantiation will specify `A := T` and
    #: `B := int`.
    member_impls: Mapping[str, tuple[DefId, Inst]]


@dataclass(frozen=True)
class AssumptionImplProof(ImplProofBase):
    #: Proof by assumption. The protocol is a BoundTypeVar that explicitly implements
    #: the protocol instantiation we're looking for.
    ty: BoundTypeVar


type ImplProof = ConcreteImplProof | AssumptionImplProof


def _instantiate_self(
    proto_func: FunctionType, proto_inst: ProtocolInst, impl_ty: Type
) -> FunctionType:
    """Given a generic protocol method signature, `proto_func`, instantiate its
    variables, by instantiating the first (self) arg to `impl_ty` and the other type
    vars according the type args in `proto_inst`.

    Invariant: proto_func must have non-zero inputs, and the first input must be a
    BoundVar representing the "self" of the protocol method.
    """
    self_ty = proto_func.inputs[0].ty
    assert isinstance(self_ty, BoundTypeVar)
    for proto_bound in self_ty.implements:
        if proto_bound.def_id == proto_inst.def_id:
            # A mutable PartialInst
            partial_inst: list[Argument | None] = [None for _ in proto_func.params]
            # Instantiate all self type occurrences in protocol methods with the type we
            # assume is implementing the protocol.
            for proto_arg, bound_arg in zip(
                proto_inst.type_args, proto_bound.type_args, strict=True
            ):
                match bound_arg:
                    case TypeArg(ty=BoundTypeVar(idx=idx)):
                        partial_inst[idx] = proto_arg
                    case ConstArg(const=BoundConstVar(idx=idx)):
                        partial_inst[idx] = proto_arg
            partial_inst[self_ty.idx] = impl_ty.to_arg()
            return proto_func.instantiate_partial(partial_inst)
    from guppylang_internals.engine import ENGINE

    protocol = ENGINE.get_parsed(proto_inst.def_id)
    raise GuppyError(FirstArgNotProtocol(None, protocol.name))


def check_protocol(
    ty: Type, protocol: ProtocolInst, loc: ToSpan | None = None
) -> tuple[ImplProof, Subst]:
    """Check that `ty` implements `protocol`, returning a proof and substitution.

    The returned substitution will contain solutions for all existential variables in
    `protocol`."""

    # Invariant: `ty` and `protocol` might have unsolved variables.
    protocol_def = ENGINE.get_checked(protocol.def_id, protocol.type_args)
    assert isinstance(protocol_def, CheckedProtocolDef)

    # If `ty` is a bound type variable, we try to handle the case
    # `def foo[T, MyProto: Proto[T]](MyProto, ...) -> ...`
    # ... we must assume that bound variable `MyProto` implements `Proto[T]`
    # when `check_protocol` is invoked for this definition.
    if isinstance(ty, BoundTypeVar):
        # Iterate over all of the "must implement" bounds for `ty`, and collect
        # the ones that result in an implementation of `protocol`.
        # We hope there's only one answer!
        candidates: list[tuple[ProtocolInst, Subst]] = []
        for impl in ty.implements:
            if impl.def_id == protocol.def_id:
                subst = unify_type_args(protocol.type_args, impl.type_args, {})
                if subst is not None:
                    candidates.append((impl, subst))
        if len(candidates) == 0:
            raise GuppyError(
                DoesntImplementProtocol(
                    loc or protocol_def.defined_at, str(ty), str(protocol)
                )
            )
        elif len(candidates) > 1:
            raise GuppyError(
                AmbiguousProtocol(
                    loc or protocol_def.defined_at, str(ty), protocol_def.name
                )
            )
        [(_, subst)] = candidates
        new_ty = ty.substitute(subst)
        assert isinstance(new_ty, BoundTypeVar)
        return AssumptionImplProof(
            protocol.transform(Substituter(subst)),
            new_ty,
        ), subst

    # Otherwise, check that all required protocol methods are implemented
    subst = {}
    member_impls: dict[str, tuple[DefId, Inst]] = {}
    for name in protocol_def.member_defs:
        proto_sig = protocol_def.member_sig(name)
        is_static = ENGINE.is_def_static(protocol_def.member_defs[name])
        if not is_static and (
            not proto_sig.inputs or not isinstance(proto_sig.inputs[0].ty, BoundTypeVar)
        ):
            raise GuppyError(FirstArgNotProtocol(None, protocol_def.name))
        loc = loc or ENGINE.get_parsed(protocol_def.member_defs[name]).defined_at
        member_impls[name], subst = check_protocol_member_implemented(
            ty, protocol, protocol_def, name, proto_sig, is_static, subst, loc
        )
    subst = check_protocol_solved(protocol, protocol_def, subst, loc)
    return ConcreteImplProof(
        protocol.transform(Substituter(subst)), ty, member_impls
    ), subst


def check_protocol_member_implemented(
    ty: Type,
    protocol: ProtocolInst,
    protocol_def: CheckedProtocolDef,
    name: str,
    proto_sig: FunctionType,
    is_static: bool,
    subst: Subst,
    loc: ToSpan | None,
) -> tuple[tuple[DefId, Inst], Subst]:
    """Checks that a type implements a single member `name` required by a protocol.

    The returned substitution may contain solutions for existential variables in
    `protocol` that could be inferred.
    """
    if not is_static:
        proto_sig = _instantiate_self(proto_sig, protocol, ty)

    func = ENGINE.get_instance_func(ty, name)
    if not func:
        raise GuppyError(
            ProtocolMemberMissing(
                loc,
                impl_name=str(ty),
                proto_name=protocol_def.name,
                member_name=name,
            )
        )
    # Make type variables in implementation signature existential for unification.
    impl_sig, ex_impl_vars = func.ty.unquantified()
    # Make parameters in protocol signature unbound for unification.
    proto_sig = FunctionType(
        proto_sig.inputs,
        proto_sig.output,
        unitary_flags=proto_sig.unitary_flags,
        params=[],
    )
    # Try to unify both signatures.
    subst = unify(proto_sig, impl_sig, subst)
    if subst is None:
        err = SignatureDoesntMatchProto(loc, name)
        err.add_sub_diagnostic(
            SignatureDoesntMatchProto.SigMismatch(None, protocol, proto_sig, impl_sig)
        )
        raise GuppyError(err)
    # The implementation must provide (at least) the unitary flags required by the
    # protocol member.
    if proto_sig.unitary_flags not in func.ty.unitary_flags:
        err = DoesntImplementProtocol(loc, str(ty), protocol_def.name)
        err.add_sub_diagnostic(
            UnitaryFlagMismatchHint(
                None, proto_sig.unitary_flags, func.ty.unitary_flags, func.name
            )
        )
        raise GuppyError(err)
    if any(x not in subst for x in ex_impl_vars):
        err = CouldntInferProtoArgs(loc, protocol_def.name)
        bad_args = [arg for arg in ex_impl_vars if arg not in subst]
        for arg in bad_args:
            err.add_sub_diagnostic(CouldntInferProtoArgs.UnresolvedArg(None, str(arg)))
        raise GuppyError(err)
    # Turn these into type vars
    impl_vars: Inst = tuple(subst[var].to_arg() for var in ex_impl_vars)
    return (func.id, impl_vars), subst


def check_protocol_solved(
    protocol: ProtocolInst,
    protocol_def: CheckedProtocolDef,
    subst: Subst,
    loc: ToSpan | None,
) -> Subst:
    """Checks that the given substitution solves all existential variables in
    `protocol`.

    Returns a substitution restricted to only those variables.
    """
    if any(x not in subst for arg in protocol.type_args for x in arg.unsolved_vars):
        raise GuppyError(CouldntInferProtoArgs(loc, protocol_def.name))
    return {x: subst[x] for arg in protocol.type_args for x in arg.unsolved_vars}
