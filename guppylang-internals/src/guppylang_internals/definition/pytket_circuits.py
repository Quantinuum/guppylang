import ast
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any, cast, override

import hugr.build.function as hf
from guppylang.defs import GuppyDefinition
from hugr import Node, Wire, envelope, val
from hugr import tys as ht
from hugr.build.dfg import DefinitionBuilder, OpVar
from hugr.debug_info import DILocation, DISubprogram
from hugr.envelope import EnvelopeConfig
from hugr.metadata import HugrDebugInfo
from hugr.std.float import FLOAT_T

from guppylang_internals.ast_util import AstNode, has_empty_body, with_loc
from guppylang_internals.checker.core import Context, Globals
from guppylang_internals.checker.errors.comptime_errors import PytketSignatureMismatch
from guppylang_internals.checker.expr_checker import (
    check_call,
    make_global_call,
    resolve_named_args,
    synthesize_call,
)
from guppylang_internals.checker.func_checker import (
    check_signature,
)
from guppylang_internals.compiler.builder import FunctionBuilder
from guppylang_internals.compiler.builder.ops import unpack_tuple
from guppylang_internals.compiler.core import CompilerContext, DFContainer
from guppylang_internals.debug_mode import debug_mode_enabled
from guppylang_internals.definition.common import (
    CompilableDef,
    ParsableDef,
)
from guppylang_internals.definition.declaration import BodyNotEmptyError
from guppylang_internals.definition.function import (
    PyFunc,
    compile_call,
    load,
    make_subprogram_record,
    parse_py_func,
)
from guppylang_internals.definition.ty import TypeDef
from guppylang_internals.definition.value import (
    CallableDef,
    CallableEffects,
    CallReturnWires,
    CompiledCallableDef,
    CompiledHugrNodeDef,
)
from guppylang_internals.engine import ENGINE
from guppylang_internals.error import GuppyError, InternalGuppyError
from guppylang_internals.metadata.common import MetadataUnitaryFlags
from guppylang_internals.metadata.debug_info_util import make_location_record
from guppylang_internals.span import SourceMap, Span
from guppylang_internals.std._internal.compiler.array import (
    array_new,
    array_unpack,
)
from guppylang_internals.std._internal.compiler.quantum import from_halfturns_unchecked
from guppylang_internals.tys import Effect
from guppylang_internals.tys.builtin import array_type, bool_type, float_type
from guppylang_internals.tys.subst import Subst
from guppylang_internals.tys.ty import (
    FuncInput,
    FunctionType,
    InputFlags,
    Type,
    UnitaryFlags,
    row_to_type,
)


@dataclass(frozen=True)
class RawPytketDef(ParsableDef):
    """A raw function stub definition describing the signature of a circuit.

    Args:
        id: The unique definition identifier.
        name: The name of the function stub.
        defined_at: The AST node where the stub was defined.
        python_func: The Python function stub.
        input_circuit: The user-provided pytket circuit.
    """

    python_func: PyFunc
    input_circuit: Any

    description: str = field(default="pytket circuit", init=False)

    @override
    def parse(self, globals: Globals, sources: SourceMap) -> "ParsedPytketDef":
        """Parses and checks the user-provided signature matches the user-provided
        circuit.
        """
        # Retrieve stub signature.
        func_ast, _ = parse_py_func(self.python_func, sources)
        if not has_empty_body(func_ast):
            # Function stub should have empty body.
            raise GuppyError(BodyNotEmptyError(func_ast.body[0], self.name, "declared"))

        unitary_flags = _infer_unitary_flags_from_circuit(self.input_circuit)
        stub_signature = check_signature(
            func_ast, globals, self.id, unitary_flags=unitary_flags
        )

        # Compare signatures.
        circuit_signature = _signature_from_circuit(self.input_circuit, unitary_flags)
        if not (
            circuit_signature.inputs == stub_signature.inputs
            and circuit_signature.output == stub_signature.output
        ):
            err = PytketSignatureMismatch(func_ast, self.name)
            err.add_sub_diagnostic(
                PytketSignatureMismatch.TypeHint(None, circ_sig=circuit_signature)
            )
            raise GuppyError(err)
        return ParsedPytketDef(
            self.id,
            self.name,
            func_ast,
            stub_signature,
            self.input_circuit,
            False,
            None,
            unitary_flags_value=unitary_flags.value,
            is_static=False,
        )


@dataclass(frozen=True)
class RawLoadPytketDef(ParsableDef):
    """A raw definition for loading pytket circuits without explicit function stub.

    Args:
        id: The unique definition identifier.
        name: The name of the circuit function.
        defined_at: The AST node of the definition (here always None).
        source_span: The source span where the circuit was loaded.
        input_circuit: The user-provided pytket circuit.
        use_arrays: Whether the circuit function should use arrays as input types.
    """

    source_span: Span | None
    input_circuit: Any
    use_arrays: bool

    description: str = field(default="pytket circuit", init=False)

    @override
    def parse(self, globals: Globals, sources: SourceMap) -> "ParsedPytketDef":
        """Creates a function signature based on the user-provided circuit."""
        unitary_flags = _infer_unitary_flags_from_circuit(self.input_circuit)
        circuit_signature = _signature_from_circuit(
            self.input_circuit, unitary_flags, self.use_arrays
        )

        return ParsedPytketDef(
            self.id,
            self.name,
            self.defined_at,
            circuit_signature,
            self.input_circuit,
            self.use_arrays,
            self.source_span,
            unitary_flags.value,
            is_static=False,
        )


@dataclass(frozen=True)
class ParsedPytketDef(CallableDef, CompilableDef, CallableEffects):
    """A circuit definition with signature.

    Args:
        id: The unique definition identifier.
        name: The name of the function.
        defined_at: The AST node of the function stub, if there is one.
        ty: The type of the function.
        input_circuit: The user-provided pytket circuit.
        use_arrays: Whether the circuit function should use arrays as input types.
        unitary_flags_value: The integer value of the unitary flags for this circuit.
    """

    input_circuit: Any
    use_arrays: bool

    source_span: Span | None  # Only set for load_pytket for debug purposes.

    unitary_flags_value: int

    description: str = field(default="pytket circuit", init=False)

    @override
    @property
    def call_effects(self) -> Iterable[Effect]:
        # borrow-array unpacks can panic - only present if self.use_arrays.
        # Additionally, rotation parameters are converted via from_halfturns_unchecked,
        # which can also panic; we only know whether such parameters exist from metadata
        # supplied with the hugr builder at compilation time, so be conservative.
        return [Effect.PANIC]

    @override
    def compile_outer(
        self, module: DefinitionBuilder[OpVar], ctx: CompilerContext
    ) -> "CompiledPytketDef":
        """Adds a Hugr `FuncDefn` node for this function to the Hugr."""
        from pytket.circuit import Circuit  # Decoupled import
        from tket._state import CompilationState  # Decoupled import

        # Type mismatch should have been raised in decorator
        assert isinstance(self.input_circuit, Circuit)
        # TODO extract the correct entry point from the module
        circ = envelope.read_envelope(
            CompilationState.from_tket1(self.input_circuit).to_bytes(
                EnvelopeConfig.BINARY
            )
        ).modules[0]

        from hugr.ops import FuncDefn

        for _, data in circ.nodes():
            if isinstance(data.op, FuncDefn):
                data.op.f_name = ctx.register_and_mangle_link_name(data.op.f_name)
        mapping = module.hugr.insert_hugr(circ)
        hugr_func = mapping[circ.entrypoint]

        func_type = self.ty.to_hugr_poly(ctx)
        outer_func = module.module_root_builder().define_function(
            ctx.register_and_mangle_link_name(self.name),
            func_type.body.input,
            func_type.body.output,
        )

        hugr_func_metadata = module.hugr[hugr_func].metadata
        outer_func_metadata = module.hugr[outer_func].metadata
        hugr_func_metadata[MetadataUnitaryFlags] = self.unitary_flags_value
        outer_func_metadata[MetadataUnitaryFlags] = self.unitary_flags_value

        # Add circuit function definition metadata (we can't add metadata to the
        # internal circuit function as we don't have that information).
        # Depending on how the circuit was loaded, we have either a function stub node
        # or a load statememnt source span to obtain debug info from.
        if debug_mode_enabled():
            # Function stub case.
            if self.defined_at is not None:
                assert isinstance(self.defined_at, ast.FunctionDef)
                func_metadata = make_subprogram_record(
                    self.defined_at, ctx, is_decl=True
                )
            # Load pytket case,
            elif self.source_span is not None:
                file_idx = ctx.metadata_file_table.get_index(self.source_span.file)
                func_metadata = DISubprogram(
                    file=file_idx,
                    line_no=self.source_span.start.line,
                    scope_line=None,
                )
            outer_func_metadata[HugrDebugInfo] = func_metadata
        outer_func = FunctionBuilder(outer_func)
        # Number of qubit inputs in the outer function.
        offset = (
            len(self.input_circuit.q_registers)
            if self.use_arrays
            else self.input_circuit.n_qubits
        )

        input_list: list[Wire] = []
        if self.use_arrays:
            # If the input is given as arrays, we need to unpack each element in
            # them into separate wires.
            for i, q_reg in enumerate(self.input_circuit.q_registers):
                reg_wire = outer_func.inputs()[i]
                elem_wires = outer_func.add_op(
                    array_unpack(ht.Qubit, q_reg.size), reg_wire
                )
                input_list.extend(elem_wires)

        else:
            # Otherwise pass inputs directly.
            input_list = list(outer_func.inputs()[:offset])

        # Initialise every input bit in the circuit as false.
        # TODO: Provide the option for the user to pass this input as well.
        bool_wires = [
            outer_func.load(val.FALSE) for _ in range(self.input_circuit.n_bits)
        ]

        # Symbolic parameters (if present) get passed after qubits and bools.
        num_params = len(self.input_circuit.free_symbols())
        has_params = num_params != 0
        if has_params and "TKET1.input_parameters" not in hugr_func_metadata:
            raise InternalGuppyError(
                "Parameter metadata is missing from pytket circuit HUGR"
            ) from None
        param_wires: list[Wire] = []
        # We assume they are given in lexicographic order by the user, then we
        # wire them up according to the metadata order.
        if has_params:
            lex_params: list[Wire] = list(outer_func.inputs()[offset:])
            if self.use_arrays:
                unpack_result = outer_func.add_op(
                    array_unpack(ht.Tuple(float_type().to_hugr(ctx)), num_params),
                    lex_params[0],
                )
                lex_params = list(unpack_result)
            param_order = cast(
                "list[str]", hugr_func_metadata["TKET1.input_parameters"]
            )
            lex_names = sorted(param_order)
            name_to_param = dict(zip(lex_names, lex_params, strict=True))
            angle_wires = [name_to_param[name] for name in param_order]
            # Need to convert all angles to rotations.
            for angle in angle_wires:
                [halfturns] = outer_func.add_op(unpack_tuple([FLOAT_T]), angle)
                rotation = outer_func.add_op(from_halfturns_unchecked(), halfturns)
                param_wires.append(rotation)

        # Pass all arguments to call node.
        # Pytket circuits can contain `unwrap` operations which can panic.
        call_node = outer_func.call(
            hugr_func,
            *(input_list + bool_wires + param_wires),
            effects=self.call_effects,
        )
        # Add debug info metadata to the call node inside the outer function definition.
        if debug_mode_enabled():
            call_metadata = outer_func._raw.hugr[call_node].metadata
            # Function stub case.
            if self.defined_at is not None:
                call_metadata[HugrDebugInfo] = make_location_record(self.defined_at)
            # Load pytket case,
            elif self.source_span is not None:
                call_metadata[HugrDebugInfo] = DILocation(
                    column=self.source_span.start.column,
                    line_no=self.source_span.start.line,
                )

        # Pytket circuit hugr has qubit and bool wires in the opposite
        # order to Guppy output wires.
        output_list: list[Wire] = list(call_node.outputs())
        wires = (
            output_list[self.input_circuit.n_qubits :]
            + output_list[: self.input_circuit.n_qubits]
        )

        if self.use_arrays:
            array_wires: list[Wire] = []
            wire_idx = 0
            # First pack bool results into an array.
            for c_reg in self.input_circuit.c_registers:
                array_wires.append(
                    outer_func.add_op(
                        array_new(ht.Bool, c_reg.size),
                        *wires[wire_idx : wire_idx + c_reg.size],
                    )
                )
                wire_idx = wire_idx + c_reg.size
            # Then the borrowed qubits also need to be put back into arrays.
            for q_reg in self.input_circuit.q_registers:
                array_wires.append(
                    outer_func.add_op(
                        array_new(ht.Qubit, q_reg.size),
                        *wires[wire_idx : wire_idx + q_reg.size],
                    )
                )
                wire_idx = wire_idx + q_reg.size
            wires = array_wires

        outer_func = outer_func.set_outputs(*wires)

        return CompiledPytketDef(
            self.id,
            self.name,
            self.defined_at,
            self.ty,
            self.input_circuit,
            self.use_arrays,
            self.source_span,
            self.unitary_flags_value,
            outer_func,
            is_static=False,
        )

    @override
    def check_call(
        self,
        args: list[ast.expr],
        named_args: list[ast.keyword],
        ty: Type,
        node: ast.Call,
        ctx: Context,
    ) -> tuple[ast.expr, Subst]:
        """Checks the return type of a function call against a given type."""
        # Use default implementation from the expression checker
        args = resolve_named_args(args, named_args, self.ty.input_name_positions, self)
        args, subst, inst = check_call(self.ty, args, ty, node, ctx, self)
        node = with_loc(node, make_global_call(self, args, inst))
        return node, subst

    @override
    def synthesize_call(
        self,
        args: list[ast.expr],
        named_args: list[ast.keyword],
        node: AstNode,
        ctx: Context,
    ) -> tuple[ast.expr, Type]:
        """Synthesizes the return type of a function call."""
        # Use default implementation from the expression checker
        args = resolve_named_args(args, named_args, self.ty.input_name_positions, self)
        args, ty, inst = synthesize_call(self.ty, args, node, ctx, self)
        node = with_loc(node, make_global_call(self, args, inst))
        return node, ty


@dataclass(frozen=True)
class CompiledPytketDef(ParsedPytketDef, CompiledCallableDef, CompiledHugrNodeDef):
    """A function definition with a corresponding Hugr node.

    Args:
        id: The unique definition identifier.
        name: The name of the function.
        defined_at: The AST node where the function was defined.
        ty: The type of the function.
        input_circuit: The user-provided pytket circuit.
        func_def: The Hugr function definition.
        use_arrays: Whether the circuit function uses arrays as input types.
        unitary_flags_value: The integer value of the unitary flags for this circuit.

    """

    func_def: hf.Function

    @property
    def hugr_node(self) -> Node:
        """The Hugr node this definition was compiled into."""
        return self.func_def.parent_node

    @override
    def load(self, dfg: DFContainer, ctx: CompilerContext, node: AstNode) -> Wire:
        """Loads the function as a value into a local Hugr dataflow graph."""
        # Use implementation from function definition.
        return load(dfg, self.func_def)

    @override
    def compile_call(
        self,
        args: list[Wire],
        dfg: DFContainer,
        ctx: CompilerContext,
        node: AstNode,
    ) -> CallReturnWires:
        """Compiles a call to the function."""
        # Use implementation from function definition.
        return compile_call(
            args, dfg, self.ty, self.func_def, node, effects=self.call_effects
        )


def _signature_from_circuit(
    input_circuit: Any,
    unitary_flags: UnitaryFlags,
    use_arrays: bool = False,
) -> FunctionType:
    """Helper function for inferring a function signature from a pytket circuit."""
    from guppylang.std.angles import angle  # Avoid circular imports
    from guppylang.std.quantum import qubit
    from pytket.circuit import Circuit  # Decoupled import

    # Type mismatch should have been raised in decorator
    assert isinstance(input_circuit, Circuit)

    assert isinstance(qubit, GuppyDefinition)
    qubit_ty = cast("TypeDef", qubit.wrapped).check_instantiate([])

    angle_defn = ENGINE.get_checked(angle.id, mono_args=())  # type: ignore[attr-defined]
    assert isinstance(angle_defn, TypeDef)
    angle_ty = angle_defn.check_instantiate([])

    if use_arrays:
        inputs = [
            FuncInput(array_type(qubit_ty, q_reg.size), InputFlags.Inout)
            for q_reg in input_circuit.q_registers
        ]
        if len(input_circuit.free_symbols()) != 0:
            inputs.append(
                FuncInput(
                    array_type(angle_ty, len(input_circuit.free_symbols())),
                    InputFlags.NoFlags,
                )
            )
        outputs = [
            array_type(bool_type(), c_reg.size) for c_reg in input_circuit.c_registers
        ]
        circuit_signature = FunctionType(
            inputs, row_to_type(outputs), unitary_flags=unitary_flags
        )
    else:
        param_inputs = [
            FuncInput(angle_ty, InputFlags.NoFlags)
            for _ in range(len(input_circuit.free_symbols()))
        ]
        circuit_signature = FunctionType(
            [FuncInput(qubit_ty, InputFlags.Inout)] * input_circuit.n_qubits
            + param_inputs,
            row_to_type([bool_type()] * input_circuit.n_bits),
            unitary_flags=unitary_flags,
        )
    return circuit_signature


def _infer_unitary_flags_from_circuit(input_circuit: Any) -> UnitaryFlags:
    """Helper function for inferring unitary flags from a pytket circuit."""

    from pytket.circuit import Circuit, OpType  # Decoupled import
    from pytket.utils.stats import gate_counts  # Decoupled import

    assert isinstance(input_circuit, Circuit)

    # Classical bits are present in the circuit, we cannot ensure unitarity.
    if input_circuit.n_bits > 0:
        return UnitaryFlags.NoFlags

    # The circuit creates or discards qubits, we cannot ensure unitarity.
    if input_circuit.created_qubits or input_circuit.discarded_qubits:
        return UnitaryFlags.NoFlags

    counter = gate_counts(input_circuit)

    # List of not unitary operations that not involve classical bits.
    for op in {OpType.Reset, OpType.Collapse}:
        if counter[op] > 0:
            return UnitaryFlags.NoFlags

    return UnitaryFlags.Unitary
