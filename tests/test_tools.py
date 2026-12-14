import pytest
from pydantic_ai import ModelRetry

from agent_starter.tools import calculate, get_current_time


@pytest.mark.parametrize(
    ("expression", "expected"),
    [("1 + 2", "3"), ("(17 * 23) / 4", "97.75"), ("2 ** 10", "1024"), ("-5 % 3", "1")],
)
def test_calculate(expression, expected):
    assert calculate(expression) == expected


@pytest.mark.parametrize(
    "expression",
    ["__import__('os').system('ls')", "1 / 0", "2 ** 100000", "abs(-1)", "nonsense +"],
)
def test_calculate_rejects_bad_input(expression):
    with pytest.raises(ModelRetry):
        calculate(expression)


def test_get_current_time():
    assert "UTC" in get_current_time("UTC")


def test_get_current_time_unknown_zone():
    with pytest.raises(ModelRetry):
        get_current_time("Mars/Olympus_Mons")
