"""Data types describing modifiers applied to function calls."""

from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING

from guppylang_internals.error import InternalGuppyError
from guppylang_internals.tys.const import Const, ConstValue
from guppylang_internals.tys.ty import (
    CALL_CONTROLLED_METHOD,
    CALL_CTRL_DAGGERED_METHOD,
    CALL_CTRL_POWER_DAGGERED_METHOD,
    CALL_CTRL_POWERED_METHOD,
    CALL_DAGGERED_METHOD,
    CALL_POWER_DAGGERED_METHOD,
    CALL_POWERED_METHOD,
)

if TYPE_CHECKING:
    from guppylang_internals.nodes import ModifiedBlock


class CustomModifierKind(Enum):
    """Kinds of custom implementations supported by ``@guppy.unitary``."""

    DAGGERED = CALL_DAGGERED_METHOD
    CONTROLLED = CALL_CONTROLLED_METHOD
    CTRL_DAGGERED = CALL_CTRL_DAGGERED_METHOD
    POWERED = CALL_POWERED_METHOD
    POWER_DAGGERED = CALL_POWER_DAGGERED_METHOD
    CTRL_POWERED = CALL_CTRL_POWERED_METHOD
    CTRL_POWER_DAGGERED = CALL_CTRL_POWER_DAGGERED_METHOD

    @property
    def takes_controls(self) -> bool:
        """Whether the implementation has a control-count parameter."""
        return self in {
            CustomModifierKind.CONTROLLED,
            CustomModifierKind.CTRL_DAGGERED,
            CustomModifierKind.CTRL_POWERED,
            CustomModifierKind.CTRL_POWER_DAGGERED,
        }

    @property
    def takes_power(self) -> bool:
        """Whether the implementation takes a final runtime exponent."""
        return self in {
            CustomModifierKind.POWERED,
            CustomModifierKind.POWER_DAGGERED,
            CustomModifierKind.CTRL_POWERED,
            CustomModifierKind.CTRL_POWER_DAGGERED,
        }

    def kind_without_power(self) -> "CustomModifierKind | None":
        """Return the corresponding kind without power."""
        match self:
            case CustomModifierKind.CTRL_POWERED:
                return CustomModifierKind.CONTROLLED
            case CustomModifierKind.CTRL_POWER_DAGGERED:
                return CustomModifierKind.CTRL_DAGGERED
            case CustomModifierKind.POWER_DAGGERED:
                return CustomModifierKind.DAGGERED
            case CustomModifierKind.POWERED:
                return None
            case _:
                raise InternalGuppyError(
                    f"Expected a powered modifier kind, got {self}"
                )


class PowerContext(Enum):
    """Power context for a call.

    NotInBlock: The call is not directly in a modifier block.
    NotPowered: The call is in a block but not powered.
    PoweredMultipleCalls: The call is in a powered block with multiple calls.
    PoweredSingleCall: The call is in a powered block with one call.
    """

    # Nicola: todo: fuse NotInBlock and NotPowered?
    NotInBlock = 0
    NotPowered = 1
    PoweredMultipleCalls = 2
    PoweredSingleCall = 3


@dataclass(frozen=True)
class ModifierContext:
    """Modifiers active at a call site; power exponents remain runtime values."""

    daggered: bool = False
    control_sizes: tuple[int | Const, ...] = ()
    power_ctx: PowerContext = PowerContext.NotInBlock

    def add_modifier(self, inner_block: "ModifiedBlock") -> "ModifierContext":
        """Return a new context with the block's modifiers applied."""
        control_sizes: list[int | Const] = []
        for control in inner_block.control:
            assert control.qubit_num is not None
            control_sizes.append(control.qubit_num)

        match self.power_ctx:
            case PowerContext.PoweredMultipleCalls:
                # Already powered multiple calls, we cannot become single call anymore.
                new_power_ctx = PowerContext.PoweredMultipleCalls
            case PowerContext.NotInBlock | PowerContext.NotPowered if (
                not inner_block.has_power()
            ):
                # Single-call status matters only in a powered context.
                new_power_ctx = PowerContext.NotPowered
            case _:
                # Power is inherited from the outer context or introduced by the inner
                # block. Check the inner block's call count.
                new_power_ctx = (
                    PowerContext.PoweredSingleCall
                    if inner_block.has_single_call
                    else PowerContext.PoweredMultipleCalls
                )

        return ModifierContext(
            daggered=self.daggered ^ inner_block.has_dagger(),
            control_sizes=self.control_sizes + tuple(control_sizes),
            power_ctx=new_power_ctx,
        )

    def propagate_modifiers(self, outer: "ModifierContext") -> "ModifierContext":
        """
        Apply the outer modifiers to inner context (self).

        Context composition is used to propagate modifiers through function calls.
        Power is supposed to be "consumed" by the block, thus is not propagated.
        """
        return ModifierContext(
            daggered=self.daggered ^ outer.daggered,
            control_sizes=self.control_sizes + outer.control_sizes,
            power_ctx=self.power_ctx,
        )

    def concrete_control_count(self) -> int:
        """Return the total number of controls in a concrete context."""
        total = 0
        for size in self.control_sizes:
            match size:
                case int() as value:
                    total += value
                case ConstValue(value=int() as value):
                    total += value
                case _:
                    raise ValueError("Control count is not concrete")
        return total

    def kind_required(self) -> CustomModifierKind | None:
        """Return the custom implementation kind required by this context."""

        # Return the custom implementation kind required by this context.
        if self.power_ctx is PowerContext.PoweredSingleCall:
            if self.daggered and self.control_sizes:
                return CustomModifierKind.CTRL_POWER_DAGGERED
            if self.daggered:
                return CustomModifierKind.POWER_DAGGERED
            if self.control_sizes:
                return CustomModifierKind.CTRL_POWERED
            return CustomModifierKind.POWERED
        if self.daggered and self.control_sizes:
            return CustomModifierKind.CTRL_DAGGERED
        if self.daggered:
            return CustomModifierKind.DAGGERED
        if self.control_sizes:
            return CustomModifierKind.CONTROLLED
        return None


NO_CALL_MODIFIERS = ModifierContext()
