from collections.abc import Iterable
from typing import TYPE_CHECKING

from hugr import Wire
from hugr import tys as ht
from hugr.metadata import HugrDebugInfo

from guppylang_internals.compiler.builder import FunctionBuilder
from guppylang_internals.compiler.cfg_compiler import compile_cfg
from guppylang_internals.compiler.core import CompilerContext, DFContainer
from guppylang_internals.compiler.hugr_extension import PartialOp
from guppylang_internals.debug_mode import debug_mode_enabled
from guppylang_internals.error import InternalGuppyError
from guppylang_internals.experimental import check_partial_functions_enabled
from guppylang_internals.nodes import CheckedNestedFunctionDef
from guppylang_internals.tys import (
    EffectType,
    StronglyOrdered,
    WeaklyOrdered,
    extract_effect_types,
)

if TYPE_CHECKING:
    from guppylang_internals.definition.function import CheckedFunctionDef


def compile_global_func_def(
    func: "CheckedFunctionDef",
    builder: FunctionBuilder,
    ctx: CompilerContext,
) -> None:
    """Compiles a top-level function definition to Hugr."""
    cfg = compile_cfg(func.cfg, builder, builder.inputs(), ctx)
    builder.set_outputs(*cfg)
    actual_effects: frozenset[EffectType] = frozenset(builder.effects)
    declared_effects = extract_effect_types(ctx.effects[(func.id, func.mono_args)])

    def allowed_by(e: EffectType) -> Iterable[EffectType]:
        if isinstance(e, StronglyOrdered):
            # Declaring a strong effect also allows the corresponding weak effect.
            yield WeaklyOrdered(e.base)
        yield e

    allowed_effects = frozenset(e for d in declared_effects for e in allowed_by(d))
    if not allowed_effects.issuperset(actual_effects):
        surplus = actual_effects - allowed_effects
        raise InternalGuppyError(
            f"Function {func.name} compiled to have side effects {surplus}"
            " not expected during checking; callgraph analysis will be unsound."
        )
    # Inequality (actual effects < expected) does not lead to wrong behaviour,
    # merely unnecessary/extra order edges that may inhibit optimization,
    # so do not break here.


def compile_local_func_def(
    func: CheckedNestedFunctionDef,
    dfg: DFContainer,
    ctx: CompilerContext,
) -> Wire:
    """Compiles a local (nested) function definition to Hugr and loads it into a value.

    Returns the wire output of the `LoadFunc` operation.
    """
    assert func.ty.input_names is not None

    # Pick an order for the captured variables
    captured = list(func.captured.values())
    captured_types = [v.ty.to_hugr(ctx) for v, _ in captured]

    # Whether the function calls itself recursively.
    recursive = func.name in func.cfg.live_before[func.cfg.entry_bb]

    # Prepend captured variables to the function arguments
    func_ty = func.ty.to_hugr(ctx)
    closure_ty = ht.FunctionType([*captured_types, *func_ty.input], func_ty.output)
    func_builder = dfg.builder.define_function(
        func.name, closure_ty.input, closure_ty.output
    )

    if debug_mode_enabled():
        from guppylang_internals.definition.function import make_subprogram_record

        ctx.module.hugr[func_builder].metadata[HugrDebugInfo] = make_subprogram_record(
            func, ctx
        )

    # Nested functions are not generic, so no need to worry about monomorphization
    mono_args = ()

    # If we have captured variables and the body contains a recursive occurrence of
    # the function itself, then we provide the partially applied function as a local
    # variable
    if len(captured) > 0 and recursive:
        call_args: list[Wire] = list(func_builder.inputs())
        check_partial_functions_enabled()
        loaded = func_builder.load_function(func_builder, closure_ty)
        partial = func_builder.add_op(
            PartialOp.from_closure(closure_ty, captured_types),
            loaded,
            *func_builder.input_node[: len(captured)],
        )

        call_args.append(partial)
        func.cfg.input_tys.append(func.ty)

        # Compile the CFG
        cfg = compile_cfg(func.cfg, func_builder, call_args, ctx)
        func_builder.set_outputs(*cfg)
    else:
        # Otherwise, we treat the function like a normal global variable
        from guppylang_internals.definition.function import CompiledFunctionDef

        ctx.compiled[func.def_id, mono_args] = CompiledFunctionDef(
            func.def_id,
            func.name,
            func,
            func.ty,
            None,
            # Even though global, this function will be private to the built hugr,
            # so the hugr name does not really matter.
            func.name,
            mono_args,
            func.cfg,
            func_builder,
            is_static=False,
            effects=ctx.effects[(func.def_id, mono_args)],
        )
        ctx.worklist[func.def_id, mono_args] = None  # will compile the CFG later

    # Finally, load the function into the local data-flow graph
    loaded = dfg.builder.load_function(func_builder, closure_ty)
    if len(captured) > 0:
        check_partial_functions_enabled()
        loaded = dfg.builder.add_op(
            PartialOp.from_closure(closure_ty, captured_types),
            loaded,
            *(dfg[v] for v, _ in captured),
        )

    return loaded
