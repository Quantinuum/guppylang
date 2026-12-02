"""End-to-end emulator tests for entrypoint runtime arguments."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np
import pytest

from guppylang import guppy
from guppylang.emulator import EmulatorResult
from guppylang.std.builtins import array, output

if TYPE_CHECKING:
    from collections.abc import Callable

    from guppylang.defs import GuppyFunctionDefinition
    from guppylang.emulator._args import ArgValue


def _bool_echo() -> GuppyFunctionDefinition[..., None]:
    @guppy
    def main(x: bool) -> None:
        output("x", x)

    return main


def _int_echo() -> GuppyFunctionDefinition[..., None]:
    @guppy
    def main(x: int) -> None:
        output("x", x)

    return main


def _float_echo() -> GuppyFunctionDefinition[..., None]:
    @guppy
    def main(x: float) -> None:
        output("x", x)

    return main


def _bool_array_echo() -> GuppyFunctionDefinition[..., None]:
    @guppy
    def main(xs: array[bool, 3]) -> None:
        output("e0", xs[0])
        output("e1", xs[1])
        output("e2", xs[2])

    return main


def _int_array_echo() -> GuppyFunctionDefinition[..., None]:
    @guppy
    def main(xs: array[int, 3]) -> None:
        output("e0", xs[0])
        output("e1", xs[1])
        output("e2", xs[2])

    return main


def _float_array_echo() -> GuppyFunctionDefinition[..., None]:
    @guppy
    def main(xs: array[float, 3]) -> None:
        output("e0", xs[0])
        output("e1", xs[1])
        output("e2", xs[2])

    return main


@pytest.mark.parametrize(
    ("make_main", "value", "expected"),
    [
        pytest.param(_bool_echo, True, True, id="bool"),
        pytest.param(_bool_echo, np.bool_(True), True, id="numpy_bool"),
        pytest.param(_int_echo, 7, 7, id="int"),
        pytest.param(_int_echo, np.int64(7), 7, id="numpy_int"),
        pytest.param(_float_echo, 1.5, 1.5, id="float"),
        pytest.param(_float_echo, np.float64(1.5), 1.5, id="numpy_float"),
    ],
)
def test_scalar_arg_roundtrip(
    make_main: Callable[[], GuppyFunctionDefinition[..., None]],
    value: ArgValue,
    expected: bool | float,
) -> None:
    main = make_main()
    res = main.emulator(n_qubits=1).run(x=value)
    assert res == EmulatorResult([[("x", expected)]])


@pytest.mark.parametrize(
    ("make_main", "value", "expected"),
    [
        pytest.param(
            _bool_array_echo, [True, False, True], [True, False, True], id="array_bool"
        ),
        pytest.param(_int_array_echo, [1, 2, 3], [1, 2, 3], id="array_int"),
        pytest.param(
            _float_array_echo, [1.0, 2.0, 3.0], [1.0, 2.0, 3.0], id="array_float"
        ),
        pytest.param(
            _bool_array_echo,
            np.array([True, False, True]),
            [True, False, True],
            id="numpy_bool_array",
        ),
        pytest.param(
            _int_array_echo, np.array([1, 2, 3]), [1, 2, 3], id="numpy_int_array"
        ),
        pytest.param(
            _float_array_echo,
            np.array([1.5, 2.0, 3.0]),
            [1.5, 2.0, 3.0],
            id="numpy_float_array",
        ),
        pytest.param(
            _float_array_echo,
            [np.float64(1.5), np.int64(2), np.float64(3.0)],
            [1.5, 2.0, 3.0],
            id="numpy_scalar_sequence",
        ),
    ],
)
def test_array_arg_roundtrip(
    make_main: Callable[[], GuppyFunctionDefinition[..., None]],
    value: ArgValue,
    expected: list[int] | list[float] | list[bool],
) -> None:
    main = make_main()
    res = main.emulator(n_qubits=1).run(xs=value)
    assert res == EmulatorResult([[(f"e{i}", v) for i, v in enumerate(expected)]])


def test_constant_args() -> None:
    @guppy
    def main(theta: float, k: int) -> None:
        output("doubled", theta * 2.0)
        output("k1", k + 1)

    py_theta, py_k = 1.5, 3
    res = main.emulator(n_qubits=1).run(theta=py_theta, k=py_k)
    assert res == EmulatorResult([[("doubled", py_theta * 2.0), ("k1", py_k + 1)]])


def test_constant_args_broadcast_over_shots() -> None:
    @guppy
    def main(theta: float) -> None:
        output("theta", theta)

    py_theta, n_shots = 2.0, 3
    res = main.emulator(n_qubits=1).with_shots(n_shots).run(theta=py_theta)
    assert res == EmulatorResult([[("theta", py_theta)]] * n_shots)


def test_per_shot_args() -> None:
    @guppy
    def main(theta: float, k: int) -> None:
        output("doubled", theta * 2.0)
        output("k1", k + 1)

    shot_inputs = [
        {"theta": 1.0, "k": 10},
        {"theta": 2.5, "k": 20},
        {"theta": 4.0, "k": 30},
    ]
    res = main.emulator(n_qubits=1).run_per_shot(shot_inputs)
    assert res == EmulatorResult(
        [[("doubled", s["theta"] * 2.0), ("k1", s["k"] + 1)] for s in shot_inputs]
    )


def test_empty_array_arg() -> None:
    @guppy
    def main(xs: array[int, 0]) -> None:
        output("done", 1)

    res = main.emulator(n_qubits=1).run(xs=[])
    assert res == EmulatorResult([[("done", 1)]])


def test_per_shot_numpy_arrays() -> None:
    main = _float_array_echo()
    res = main.emulator(n_qubits=1).run_per_shot(
        [{"xs": np.array([1.5, 2.0, 3.0])}, {"xs": np.array([4.0, 5.5, 6.0])}]
    )
    assert res == EmulatorResult(
        [
            [("e0", 1.5), ("e1", 2.0), ("e2", 3.0)],
            [("e0", 4.0), ("e1", 5.5), ("e2", 6.0)],
        ]
    )
