"""Data types describing modifiers applied to function calls."""

from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING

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


class PowerContext(Enum):
    """Power context for a call.

    NotInBlock: The call is not directly in a modifier block.
    NotPowered: The call is in a block but not powered.
    PoweredMultipleCalls: The call is in a powered block with multiple calls.
    PoweredSingleCall: The call is in a powered block with one call.
    """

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

        # NICOLA: TODO: make this cases better
        match self.power_ctx:
            case PowerContext.NotInBlock | PowerContext.NotPowered:
                # The single call status matters only under powered context. Thus if the
                # context is not powered (or not a block), we just set the context based
                # on the inner block's power.
                if inner_block.has_power():
                    if inner_block.has_single_call:
                        new_power_ctx = PowerContext.PoweredSingleCall
                    else:
                        new_power_ctx = PowerContext.PoweredMultipleCalls
                else:
                    new_power_ctx = PowerContext.NotPowered
            case PowerContext.PoweredSingleCall:
                # If already powered single call, check inner block's call count
                match inner_block.has_single_call:
                    case True:
                        new_power_ctx = PowerContext.PoweredSingleCall
                    case False:
                        new_power_ctx = PowerContext.PoweredMultipleCalls
            case PowerContext.PoweredMultipleCalls:
                # Already powered multiple calls, we cannot became single calls anymore
                new_power_ctx = PowerContext.PoweredMultipleCalls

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
