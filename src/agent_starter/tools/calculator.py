import ast
import math
import operator

from pydantic_ai import ModelRetry

# Only these operations are allowed. Never use eval() on model output.
_BINARY_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARY_OPS = {ast.UAdd: operator.pos, ast.USub: operator.neg}

# Limits, so the model can't make the agent hang on a huge calculation,
# e.g. ((10**1000)**1000)**1000.
_MAX_EXPRESSION_LENGTH = 500
_MAX_BITS = 4096  # integers up to about 1,200 digits
_MAX_EXPONENT = 1000


def _check_size(value):
    if isinstance(value, int) and value.bit_length() > _MAX_BITS:
        raise ValueError("number too large")
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("result is too large")
    return value


def _check_before(op: ast.operator, left, right) -> None:
    """Refuse operations whose result would be too big, before computing them."""
    if not (isinstance(left, int) and isinstance(right, int)):
        return
    if isinstance(op, ast.Pow):
        if abs(right) > _MAX_EXPONENT or left.bit_length() * max(right, 0) > _MAX_BITS:
            raise ValueError("result would be too large")
    elif isinstance(op, ast.Mult) and left.bit_length() + right.bit_length() > _MAX_BITS:
        raise ValueError("result would be too large")


def _evaluate(node: ast.AST):
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return _check_size(node.value)
    if isinstance(node, ast.BinOp) and type(node.op) in _BINARY_OPS:
        left, right = _evaluate(node.left), _evaluate(node.right)
        _check_before(node.op, left, right)
        return _check_size(_BINARY_OPS[type(node.op)](left, right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
        return _UNARY_OPS[type(node.op)](_evaluate(node.operand))
    raise ValueError("only numbers, parentheses and + - * / // % ** are allowed")


def calculate(expression: str) -> str:
    """Evaluate an arithmetic expression exactly, e.g. "(17 * 23) / 4".

    Args:
        expression: Numbers, parentheses and the operators + - * / // % **.
    """
    if len(expression) > _MAX_EXPRESSION_LENGTH:
        raise ModelRetry(f"Expression too long (max {_MAX_EXPRESSION_LENGTH} characters).")
    try:
        result = _evaluate(ast.parse(expression, mode="eval").body)
    except (
        SyntaxError,
        ValueError,
        TypeError,
        ZeroDivisionError,
        OverflowError,
        RecursionError,
    ) as exc:
        raise ModelRetry(f"Could not evaluate {expression!r}: {exc}") from exc
    return str(result)
