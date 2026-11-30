"""Compilers building array functions on top of hugr standard operations."""

from __future__ import annotations

from typing import TYPE_CHECKING

import hugr
from hugr import Wire
from hugr import tys as ht
from hugr.std.collections.borrow_array import EXTENSION

from guppylang_internals.checker.errors.type_errors import EmptyArrayCopyableError
from guppylang_internals.compiler.builder import OpWithEffects, pure
from guppylang_internals.definition.custom import CustomCallCompiler
from guppylang_internals.definition.value import CallReturnWires
from guppylang_internals.error import GuppyTypeError, InternalGuppyError
from guppylang_internals.std._internal.compiler.arithmetic import convert_itousize
from guppylang_internals.std._internal.compiler.prelude import build_unwrap_right
from guppylang_internals.tys import Effect
from guppylang_internals.tys.arg import ConstArg, TypeArg

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from guppylang_internals.ast_util import AstNode
    from guppylang_internals.compiler.builder import DFBuilder
    from guppylang_internals.tys.ty import Type


# ------------------------------------------------------
# --------------- std.array operations -----------------
# ------------------------------------------------------


def _instantiate_array_op(
    name: str,
    elem_ty: ht.Type,
    length: ht.TypeArg,
    inp: list[ht.Type],
    out: list[ht.Type],
    effects: Sequence[Effect],
) -> OpWithEffects:
    return (
        EXTENSION.get_op(name).instantiate(
            [length, ht.TypeTypeArg(elem_ty)], ht.FunctionType(inp, out)
        ),
        effects,
    )


def array_type(elem_ty: ht.Type, length: ht.TypeArg) -> ht.ExtType:
    """Returns the hugr type of a fixed length array.

    This is the linear `borrow_array` type used by Guppy.
    """
    elem_arg = ht.TypeTypeArg(elem_ty)
    return EXTENSION.types["borrow_array"].instantiate([length, elem_arg])


def standard_array_type(elem_ty: ht.Type, length: ht.TypeArg) -> ht.ExtType:
    """Returns the hugr type of a linear fixed length array.

    This is the standard `array` type targeted by Hugr.
    """
    elem_arg = ht.TypeTypeArg(elem_ty)
    defn = hugr.std.collections.array.EXTENSION.types["array"]
    return defn.instantiate([length, elem_arg])


def array_new(elem_ty: ht.Type, length: int) -> OpWithEffects:
    """Returns an operation that creates a new fixed length array."""
    length_arg = ht.BoundedNatArg(length)
    arr_ty = array_type(elem_ty, length_arg)
    return _instantiate_array_op(
        "new_array", elem_ty, length_arg, [elem_ty] * length, [arr_ty], effects=()
    )  # never panics


def array_unpack(elem_ty: ht.Type, length: int) -> OpWithEffects:
    """Returns an operation that unpacks a fixed length array."""
    length_arg = ht.BoundedNatArg(length)
    arr_ty = array_type(elem_ty, length_arg)
    return _instantiate_array_op(
        "unpack",
        elem_ty,
        length_arg,
        [arr_ty],
        [elem_ty] * length,
        effects=[]
        if elem_ty.type_bound() == ht.TypeBound.Copyable
        else [Effect.PANIC],  # panics if any element borrowed
    )


def array_get(elem_ty: ht.Type, length: ht.TypeArg) -> OpWithEffects:
    """Returns an array `get` operation."""
    assert elem_ty.type_bound() == ht.TypeBound.Copyable
    arr_ty = array_type(elem_ty, length)
    return _instantiate_array_op(
        "get",
        elem_ty,
        length,
        [arr_ty, ht.USize()],
        [ht.Option(elem_ty), arr_ty],
        effects=(),  # out-of-bounds indicated via result; copyable so no borrowing
    )


def array_set(elem_ty: ht.Type, length: ht.TypeArg) -> OpWithEffects:
    """Returns an array `set` operation."""
    arr_ty = array_type(elem_ty, length)
    return _instantiate_array_op(
        "set",
        elem_ty,
        length,
        [arr_ty, ht.USize(), elem_ty],
        [ht.Either([elem_ty, arr_ty], [elem_ty, arr_ty])],
        effects=(),  # out-of-bounds indicated via result; copyable so no borrowing
    )


def array_pop(elem_ty: ht.Type, length: int, from_left: bool) -> OpWithEffects:
    """Returns an operation that pops an element from the left of an array."""
    assert length > 0
    length_arg = ht.BoundedNatArg(length)
    arr_ty = array_type(elem_ty, length_arg)
    popped_arr_ty = array_type(elem_ty, ht.BoundedNatArg(length - 1))
    op = "pop_left" if from_left else "pop_right"
    return _instantiate_array_op(
        op,
        elem_ty,
        length_arg,
        [arr_ty],
        [ht.Option(elem_ty, popped_arr_ty)],
        effects=(),
    )


def array_discard_empty(elem_ty: ht.Type) -> OpWithEffects:
    """Returns an operation that discards an array of length zero."""
    arr_ty = array_type(elem_ty, ht.BoundedNatArg(0))
    return pure(
        EXTENSION.get_op("discard_empty").instantiate(
            [ht.TypeTypeArg(elem_ty)], ht.FunctionType([arr_ty], [])
        )
    )


def array_scan(
    elem_ty: ht.Type,
    length: ht.TypeArg,
    new_elem_ty: ht.Type,
    accumulators: list[ht.Type],
) -> OpWithEffects:
    """Returns an operation that maps and folds a function across an array."""
    ty_args = [
        length,
        ht.TypeTypeArg(elem_ty),
        ht.TypeTypeArg(new_elem_ty),
        ht.ListArg([ht.TypeTypeArg(acc) for acc in accumulators]),
    ]
    ins = [
        array_type(elem_ty, length),
        ht.FunctionType([elem_ty, *accumulators], [new_elem_ty, *accumulators]),
        *accumulators,
    ]
    outs = [array_type(new_elem_ty, length), *accumulators]
    # This can panic if any element is borrowed; and we must allow for
    # effects of the called function, which we don't know (indirect call).
    return (
        EXTENSION.get_op("scan").instantiate(ty_args, ht.FunctionType(ins, outs)),
        [Effect.ANY],
    )


def array_map(
    elem_ty: ht.Type, length: ht.TypeArg, new_elem_ty: ht.Type
) -> OpWithEffects:
    """Returns an operation that maps a function across an array."""
    return array_scan(elem_ty, length, new_elem_ty, accumulators=[])


def array_repeat(
    elem_ty: ht.Type, length: ht.TypeArg, effects: Iterable[Effect]
) -> OpWithEffects:
    """Returns an array `repeat` operation for a function, of no arguments
    to one element, with the specified effects."""
    func_ty = ht.FunctionType([], [elem_ty])
    return _instantiate_array_op(
        "repeat",
        elem_ty,
        length,
        [func_ty],
        [array_type(elem_ty, length)],
        effects=list(effects),  # As the function, which will be invoked many times
    )


def array_to_std_array(elem_ty: ht.Type, length: ht.TypeArg) -> OpWithEffects:
    """Returns an array operation to convert a value of the `borrow_array` type
    used by Guppy into a standard `array`.
    """
    return _instantiate_array_op(
        "to_array",
        elem_ty,
        length,
        [array_type(elem_ty, length)],
        [standard_array_type(elem_ty, length)],
        effects=[Effect.PANIC],  # panics if any borrowed
    )


def std_array_to_array(elem_ty: ht.Type, length: ht.TypeArg) -> OpWithEffects:
    """Returns an array operation to convert the standard `array` type into the
    `borrow_array` type used by Guppy.
    """
    return _instantiate_array_op(
        "from_array",
        elem_ty,
        length,
        [standard_array_type(elem_ty, length)],
        [array_type(elem_ty, length)],
        effects=(),  # Cannot panic: a standard array always has every element
    )


def barray_borrow(elem_ty: ht.Type, length: ht.TypeArg) -> OpWithEffects:
    """Returns an array `borrow` operation."""
    arr_ty = array_type(elem_ty, length)
    return _instantiate_array_op(
        "borrow",
        elem_ty,
        length,
        [arr_ty, ht.USize()],
        [arr_ty, elem_ty],
        effects=[Effect.PANIC],
    )


def barray_return(
    elem_ty: ht.Type, length: ht.TypeArg, may_panic: bool = True
) -> OpWithEffects:
    """Returns an array `return` operation."""
    arr_ty = array_type(elem_ty, length)
    return _instantiate_array_op(
        "return",
        elem_ty,
        length,
        [arr_ty, ht.USize(), elem_ty],
        [arr_ty],
        effects=[Effect.PANIC] if may_panic else [],
    )


def barray_discard_all_borrowed(elem_ty: ht.Type, length: ht.TypeArg) -> OpWithEffects:
    """Returns an array `discard_all_borrowed` operation."""
    arr_ty = array_type(elem_ty, length)
    return _instantiate_array_op(
        "discard_all_borrowed",
        elem_ty,
        length,
        [arr_ty],
        [],
        # Panics unless all items are borrowed
        effects=[Effect.PANIC],
    )


def barray_new_all_borrowed(elem_ty: ht.Type, length: ht.TypeArg) -> OpWithEffects:
    """Returns an array `new_all_borrowed` operation."""
    arr_ty = array_type(elem_ty, length)
    return _instantiate_array_op(
        "new_all_borrowed", elem_ty, length, [], [arr_ty], effects=()
    )


def barray_is_borrowed(elem_ty: ht.Type, length: ht.TypeArg) -> OpWithEffects:
    """Returns an array `is_borrowed` operation."""
    arr_ty = array_type(elem_ty, length)
    return _instantiate_array_op(
        "is_borrowed",
        elem_ty,
        length,
        [arr_ty, ht.USize()],
        [arr_ty, ht.Bool],
        effects=[Effect.PANIC],  # panics if index out of bounds
    )


def array_clone(elem_ty: ht.Type, length: ht.TypeArg) -> OpWithEffects:
    """Returns an array `clone` operation for arrays none of whose elements are
    borrowed."""
    assert elem_ty.type_bound() == ht.TypeBound.Copyable
    arr_ty = array_type(elem_ty, length)
    return _instantiate_array_op(
        "clone", elem_ty, length, [arr_ty], [arr_ty, arr_ty], effects=[Effect.PANIC]
    )


def array_swap(elem_ty: ht.Type, length: ht.TypeArg) -> OpWithEffects:
    """Returns an array `swap` operation.

    Swaps two elements at given indices in-place.
    Returns Either(left=array, right=array) where left is success, right is error.
    """
    arr_ty = array_type(elem_ty, length)
    # Swap returns Either(left=[array], right=[array])
    return _instantiate_array_op(
        "swap",
        elem_ty,
        length,
        [arr_ty, ht.USize(), ht.USize()],
        [ht.Either([arr_ty], [arr_ty])],
        effects=(),
    )


# ------------------------------------------------------
# --------- Custom compilers for non-native ops --------
# ------------------------------------------------------


def unpack_array(
    builder: DFBuilder, array: Wire, ast_node: AstNode | None = None
) -> list[Wire]:
    """Unpacks a wire of type array into separate wires for each element."""
    array_ty = builder.get_wire_type(array)
    assert isinstance(array_ty, ht.ExtType)
    match array_ty.args:
        case [ht.BoundedNatArg(length), ht.TypeTypeArg(elem_ty)]:
            res = builder.add_op(array_unpack(elem_ty, length), array)
            return [res[i] for i in range(length)]
        case _:
            raise InternalGuppyError("Invalid array type args")


class ArrayCompiler(CustomCallCompiler):
    """Base class for custom array op compilers."""

    @property
    def elem_copyable(self) -> bool:
        """Whether the array element type is copyable at the Guppy level."""
        match self.type_args:
            case [TypeArg(ty=elem_ty), _]:
                return elem_ty.copyable
            case _:
                raise InternalGuppyError("Invalid array type args")

    @property
    def elem_droppable(self) -> bool:
        """Whether the array element type is droppable at the Guppy level."""
        match self.type_args:
            case [TypeArg(ty=elem_ty), _]:
                return elem_ty.droppable
            case _:
                raise InternalGuppyError("Invalid array type args")

    @property
    def elem_ty(self) -> ht.Type:
        """The element type for the array op that is being compiled."""
        match self.type_args:
            case [TypeArg(ty=elem_ty), _]:
                return elem_ty.to_hugr(self.ctx)
            case _:
                raise InternalGuppyError("Invalid array type args")

    @property
    def length(self) -> ht.TypeArg:
        """The length for the array op that is being compiled."""
        match self.type_args:
            case [_, ConstArg(const)]:  # Const includes both literals and variables
                return const.to_arg().to_hugr(self.ctx)
            case _:
                raise InternalGuppyError("Invalid array type args")

    def elem_to_row(self, elem: Wire) -> list[Wire]:
        """Helper function to unpack an element wire into a row"""
        from guppylang_internals.compiler.expr_compiler import unpack_wire

        [elem_ty_arg, _] = self.type_args
        assert isinstance(elem_ty_arg, TypeArg)
        return unpack_wire(elem, elem_ty_arg.ty, self.builder, self.ctx)


class NewArrayCompiler(ArrayCompiler):
    """Compiler for the `array.__new__` function."""

    def build_classical_array(self, elems: list[Wire]) -> Wire:
        """Lowers a call to `array.__new__` for classical arrays."""
        # See https://github.com/quantinuum/guppylang/issues/629
        return self.build_linear_array(elems)

    def build_linear_array(self, elems: list[Wire]) -> Wire:
        """Lowers a call to `array.__new__` for linear arrays."""
        return self.builder.add_op(array_new(self.elem_ty, len(elems)), *elems)

    def compile(self, args: list[Wire]) -> list[Wire]:
        if self.elem_copyable:
            return [self.build_classical_array(args)]
        else:
            return [self.build_linear_array(args)]


class ArrayGetitemCompiler(ArrayCompiler):
    """Compiler for the `array.__getitem__` function."""

    def _build_classical_getitem(self, array: Wire, idx: Wire) -> CallReturnWires:
        """Constructs `__getitem__` for classical arrays."""
        idx = self.builder.add_op(convert_itousize(), idx)

        opt_elem, arr = self.builder.add_op(
            array_get(self.elem_ty, self.length),
            array,
            idx,
        )
        elem = build_unwrap_right(self.builder, opt_elem, "Array index out of bounds")
        return CallReturnWires(
            regular_returns=self.elem_to_row(elem),
            inout_returns=[arr],
        )

    def _build_linear_getitem(self, array: Wire, idx: Wire) -> CallReturnWires:
        """Constructs `array.__getitem__` for linear arrays."""
        idx = self.builder.add_op(convert_itousize(), idx)
        arr, elem = self.builder.add_op(
            barray_borrow(self.elem_ty, self.length),
            array,
            idx,
        )
        return CallReturnWires(
            regular_returns=self.elem_to_row(elem),
            inout_returns=[arr],
        )

    def compile_with_inouts(self, args: list[Wire]) -> CallReturnWires:
        [array, idx] = args
        if self.elem_copyable:
            return self._build_classical_getitem(array, idx)
        else:
            return self._build_linear_getitem(array, idx)

    def compile(self, args: list[Wire]) -> list[Wire]:
        raise InternalGuppyError("Call compile_with_inouts instead")


class ArraySetitemCompiler(ArrayCompiler):
    """Compiler for the `array.__setitem__` function.

    Arguments:
        elem_first: If `True`, then compiler will assume that the element wire comes
            before the index wire. Defaults to `False`.
        overwrite: If `True`, assigning to a full slot of a droppable, non-copyable
            element drops the old element first. If `False`, the slot must be empty,
            as `put` requires. Defaults to `True`.
    """

    def __init__(self, elem_first: bool = False, overwrite: bool = True):
        self.elem_first = elem_first
        self.overwrite = overwrite

    def _build_classical_setitem(
        self, array: Wire, idx: Wire, elem: Wire
    ) -> CallReturnWires:
        """Constructs `__setitem__` for classical arrays."""
        idx = self.builder.add_op(convert_itousize(), idx)
        result = self.builder.add_op(
            array_set(self.elem_ty, self.length),
            array,
            idx,
            elem,
        )
        _, arr = build_unwrap_right(self.builder, result, "Array index out of bounds")

        return CallReturnWires(
            regular_returns=[],
            inout_returns=[arr],
        )

    def _build_linear_setitem(
        self, array: Wire, idx: Wire, elem: Wire
    ) -> CallReturnWires:
        """Constructs `array.__setitem__` for linear arrays."""
        idx = self.builder.add_op(convert_itousize(), idx)

        if self.overwrite and self.elem_droppable:
            # Plain assignment overwrites affine elements, but `barray_return`
            # only accepts an empty (borrowed) slot. Borrow and drop an old value
            # when the slot is still full; an existing hole is left unchanged.
            array, is_borrowed = self.builder.add_op(
                barray_is_borrowed(self.elem_ty, self.length), array, idx
            )
            conditional = self.builder.add_conditional(is_borrowed, array, idx)

            not_borrowed = conditional.add_case(0)
            old_array, old_idx = not_borrowed.inputs()
            old_array, _ = not_borrowed.add_op(
                barray_borrow(self.elem_ty, self.length), old_array, old_idx
            )
            not_borrowed.set_outputs(old_array, old_idx)

            borrowed = conditional.add_case(1)
            borrowed.set_outputs(*borrowed.inputs())
            array, idx = conditional.outputs()

        arr = self.builder.add_op(
            barray_return(self.elem_ty, self.length),
            array,
            idx,
            elem,
        )

        return CallReturnWires(
            regular_returns=[],
            inout_returns=[arr],
        )

    def compile_with_inouts(self, args: list[Wire]) -> CallReturnWires:
        [array, idx, elem] = args
        if self.elem_first:
            elem, idx = idx, elem
        if self.elem_copyable:
            return self._build_classical_setitem(array, idx, elem)
        else:
            return self._build_linear_setitem(array, idx, elem)

    def compile(self, args: list[Wire]) -> list[Wire]:
        raise InternalGuppyError("Call compile_with_inouts instead")


def check_empty_array_elem_ty(elem_ty: Type, node: AstNode | None) -> None:
    """Raises an error if `empty_array` is instantiated with a copyable element type.

    Only non-copyable element types are supported to preserve the assumption that
    copyable elements are always present.
    """
    if elem_ty.copyable:
        err = EmptyArrayCopyableError(node, elem_ty)
        err.add_sub_diagnostic(EmptyArrayCopyableError.Explanation(None))
        raise GuppyTypeError(err)


class EmptyArrayCompiler(ArrayCompiler):
    """Compiler for the `empty_array` function.

    The element type restriction is checked here rather than only in
    `EmptyArrayChecker`, because explicitly type-applied calls and generic
    instantiations bypass the custom checker.
    """

    def compile(self, args: list[Wire]) -> list[Wire]:
        [elem_ty_arg, _] = self.type_args
        assert isinstance(elem_ty_arg, TypeArg)
        check_empty_array_elem_ty(elem_ty_arg.ty, self.node)
        return [self.builder.add_op(barray_new_all_borrowed(self.elem_ty, self.length))]


class ArrayDiscardAllUsedCompiler(ArrayCompiler):
    """Compiler for the `_array_discard_all_used` method."""

    def compile(self, args: list[Wire]) -> list[Wire]:
        if not self.elem_copyable:
            [arr] = args
            self.builder.add_op(
                barray_discard_all_borrowed(self.elem_ty, self.length),
                arr,
            )
        return []


class ArrayIsBorrowedCompiler(ArrayCompiler):
    """Compiler for the `array.is_borrowed` method."""

    def compile_with_inouts(self, args: list[Wire]) -> CallReturnWires:
        [array, idx] = args
        idx = self.builder.add_op(convert_itousize(), idx)
        array, b = self.builder.add_op(
            barray_is_borrowed(self.elem_ty, self.length), array, idx
        )
        return CallReturnWires(regular_returns=[b], inout_returns=[array])

    def compile(self, args: list[Wire]) -> list[Wire]:
        raise InternalGuppyError("Call compile_with_inouts instead")


class ArraySwapCompiler(ArrayCompiler):
    """Compiler for `array_swap`."""

    def compile_with_inouts(self, args: list[Wire]) -> CallReturnWires:
        [array, idx1, idx2] = args

        idx1 = self.builder.add_op(convert_itousize(), idx1)
        idx2 = self.builder.add_op(convert_itousize(), idx2)

        # Swap returns Either(left=array, right=array)
        # Left (case 0) is failure, right (case 1) is success
        either_result = self.builder.add_op(
            array_swap(self.elem_ty, self.length),
            array,
            idx1,
            idx2,
        )

        # Unwrap the right variant (success case), panic on left (failure case)
        unwrap_node = build_unwrap_right(
            self.builder,
            either_result,
            "Array swap failed (indices out of bounds or already borrowed)",
        )
        [array] = list(unwrap_node)

        return CallReturnWires(
            regular_returns=[],
            inout_returns=[array],
        )

    def compile(self, args: list[Wire]) -> list[Wire]:
        raise InternalGuppyError("Call compile_with_inouts instead")
