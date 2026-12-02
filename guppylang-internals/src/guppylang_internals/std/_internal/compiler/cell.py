"""Lower cell calls while preserving payload ownership and handle sequencing."""

from collections.abc import Sequence

from hugr import Wire
from hugr import tys as ht
from tket_exts import cell

from guppylang_internals.compiler.expr_compiler import unpack_wire
from guppylang_internals.definition.custom import CustomInoutCallCompiler
from guppylang_internals.definition.value import CallReturnWires
from guppylang_internals.error import InternalGuppyError
from guppylang_internals.tys.arg import Argument, TypeArg
from guppylang_internals.tys.common import ToHugrContext


def cell_to_hugr(type_args: Sequence[Argument], ctx: ToHugrContext) -> ht.Type:
    match type_args:
        case [TypeArg(ty)]:
            return cell.cell_t(ty.to_hugr(ctx))
        case _:
            raise InternalGuppyError("Invalid type args for Cell")


class CellCompiler(CustomInoutCallCompiler):
    """Adapt handle-first extension outputs to Guppy's trailing inout returns."""

    def __init__(self, name: str) -> None:
        self.name = name

    def compile_with_inouts(self, args: list[Wire]) -> CallReturnWires:
        # Use the concrete signature: method type variables can have different
        # declaration orders, and a tuple payload is one stored value, not a row.
        if self.name == "New":
            payload = self.ty.input[0]
        else:
            handle = self.ty.input[0]
            assert isinstance(handle, ht.ExtType)
            (element,) = handle.args
            assert isinstance(element, ht.TypeTypeArg)
            payload = element.ty
        match self.name:
            case "New":
                op = cell.new(payload)
            case "Free":
                op = cell.free(payload)
            case "Read":
                op = cell.read(payload)
            case "Swap":
                op = cell.swap(payload)
            case "Dup":
                op = cell.dup(payload)
            case "Eq":
                op = cell.eq(payload)
            case "Write":
                op = cell.write(payload)
            case "Map":
                callback = self.ty.input[1]
                assert isinstance(callback, ht.FunctionType)
                op = cell.map(payload, callback.input[1:], callback.output[1:])
            case _:
                raise InternalGuppyError(f"Unknown cell operation {self.name}")
        outputs: list[Wire] = list(
            self.builder.add_op((op, self.func.call_effects), *args)
        )
        if self.name in {"New", "Free"}:
            return CallReturnWires(regular_returns=outputs, inout_returns=[])
        if self.name == "Eq":
            left, right, result = outputs
            return CallReturnWires(
                regular_returns=[result], inout_returns=[left, right]
            )
        handle_out, *regular = outputs
        if self.name in {"Read", "Swap", "Map"}:
            [result] = regular
            regular = unpack_wire(result, self.func.ty.output, self.builder, self.ctx)
        return CallReturnWires(regular_returns=regular, inout_returns=[handle_out])
