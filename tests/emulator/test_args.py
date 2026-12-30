"""Unit tests for guppylang.emulator._args argument validation helpers."""

from __future__ import annotations

import numpy as np
import pytest
from guppylang.emulator._args import (
    EntrypointArgSpec,
    EntrypointArgValueError,
    validate_per_shot_args,
    validate_record,
)
from guppylang_internals.tys.builtin import (
    array_type,
    bool_type,
    int_type,
)
from guppylang_internals.tys.ty import NumericType

float_type = NumericType(NumericType.Kind.Float)


def _specs() -> tuple[EntrypointArgSpec, ...]:
    return (
        EntrypointArgSpec("theta", float_type),
        EntrypointArgSpec("k", int_type()),
        EntrypointArgSpec("flag", bool_type()),
    )


def test_validate_record_ok() -> None:
    validate_record(_specs(), {"theta": 1.5, "k": 3, "flag": True})
    # ints are accepted for floats
    validate_record(_specs(), {"theta": 2, "k": 3, "flag": False})


def test_validate_record_missing() -> None:
    with pytest.raises(EntrypointArgValueError, match=r"Missing.*`flag`"):
        validate_record(_specs(), {"theta": 1.5, "k": 3})


def test_validate_record_extra() -> None:
    with pytest.raises(EntrypointArgValueError, match=r"Unexpected.*`extra`"):
        validate_record(_specs(), {"theta": 1.5, "k": 3, "flag": True, "extra": 1})


def test_validate_record_wrong_type() -> None:
    with pytest.raises(EntrypointArgValueError, match=r"`k`.*expected an `int`"):
        validate_record(_specs(), {"theta": 1.5, "k": "x", "flag": True})


def test_validate_record_bool_not_int() -> None:
    with pytest.raises(EntrypointArgValueError, match="got a `bool`"):
        validate_record(_specs(), {"theta": 1.5, "k": True, "flag": True})


def test_validate_array_args() -> None:
    specs = (EntrypointArgSpec("xs", array_type(int_type(), 3)),)
    validate_record(specs, {"xs": [1, 2, 3]})

    with pytest.raises(EntrypointArgValueError, match="length 3, got 2"):
        validate_record(specs, {"xs": [1, 2]})

    with pytest.raises(EntrypointArgValueError, match="length 3, got 0"):
        validate_record(specs, {"xs": []})

    with pytest.raises(EntrypointArgValueError, match="array element"):
        validate_record(specs, {"xs": [1, "x", 3]})


def test_validate_per_shot_args_ok() -> None:
    validate_per_shot_args(
        _specs(),
        [
            {"theta": 1.0, "k": 1, "flag": True},
            {"theta": 2.0, "k": 2, "flag": False},
        ],
    )


def test_validate_per_shot_args_empty() -> None:
    with pytest.raises(EntrypointArgValueError, match="at least one"):
        validate_per_shot_args(_specs(), [])


def test_validate_per_shot_args_reports_shot() -> None:
    with pytest.raises(EntrypointArgValueError, match="for shot 1"):
        validate_per_shot_args(
            _specs(),
            [
                {"theta": 1.0, "k": 1, "flag": True},
                {"theta": 2.0, "k": 2},
            ],
        )


def test_validate_numpy_args() -> None:
    validate_record(
        _specs(),
        {"theta": np.float64(1.5), "k": np.int64(3), "flag": np.bool_(True)},
    )
    with pytest.raises(EntrypointArgValueError, match="got a `bool`"):
        validate_record(
            _specs(),
            {"theta": 1.5, "k": np.bool_(True), "flag": True},
        )

    int_specs = (EntrypointArgSpec("xs", array_type(int_type(), 3)),)
    float_specs = (EntrypointArgSpec("xs", array_type(float_type, 3)),)
    bool_specs = (EntrypointArgSpec("xs", array_type(bool_type(), 3)),)

    validate_record(int_specs, {"xs": np.array([1, 2, 3])})
    validate_record(float_specs, {"xs": np.array([1.5, 2.5, 3.5])})
    validate_record(
        float_specs, {"xs": [np.float64(1.5), np.float64(2.5), np.float64(3.5)]}
    )
    validate_record(bool_specs, {"xs": np.array([True, False, True])})

    with pytest.raises(EntrypointArgValueError, match="1-D array"):
        validate_record(int_specs, {"xs": np.array([[1, 2, 3]])})

    with pytest.raises(EntrypointArgValueError, match="1-D array"):
        validate_record(int_specs, {"xs": np.array(1)})

    with pytest.raises(EntrypointArgValueError, match="length 3, got 2"):
        validate_record(int_specs, {"xs": np.array([1, 2])})

    with pytest.raises(EntrypointArgValueError, match="expected an `int`"):
        validate_record(int_specs, {"xs": np.array([1.0, 2.0, 3.0])})

    with pytest.raises(EntrypointArgValueError, match="got a `bool`"):
        validate_record(int_specs, {"xs": np.array([True, False, True])})

    for dtype in ("datetime64[ns]", "timedelta64[ns]"):
        with pytest.raises(EntrypointArgValueError, match=dtype.split("[")[0]):
            validate_record(int_specs, {"xs": np.array([1, 2, 3], dtype=dtype)})

    with pytest.raises(
        EntrypointArgValueError, match=r"expected an `int`, got `timedelta64`"
    ):
        validate_record(
            _specs(),
            {"theta": 1.5, "k": np.timedelta64(3, "ns"), "flag": True},
        )
