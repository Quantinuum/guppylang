import pytest

from tests.error.util import collect_error_test_cases, run_error_test

files = collect_error_test_cases("modifier_errors")

# Snapshot tests that require experimental features.
tests_that_require_experimental_features = [
    "custom_ctrl_power_daggered_missing_ctrl_daggered.py",
    "custom_ctrl_power_daggered_only_controlled.py",
    "custom_ctrl_power_daggered_only_daggerable.py",
    "custom_ctrl_powered_missing_controlled.py",
    "custom_power_daggered_missing_daggered.py",
    "dagger_loop3.py",
    "invalid_ctrl_power_daggered_signature.py",
    "invalid_ctrl_powered_signature.py",
    "invalid_power_daggered_signature.py",
    "invalid_powered_signature.py",
]
files_with_experimental_flag = [
    (file, any(case in file for case in tests_that_require_experimental_features))
    for file in files
]

@pytest.mark.parametrize("file,needs_experimental_features", files_with_experimental_flag)
def test_modifier_errors(file: str, needs_experimental_features: bool, capsys, snapshot):
    run_error_test(file, capsys, snapshot, needs_experimental_features)
