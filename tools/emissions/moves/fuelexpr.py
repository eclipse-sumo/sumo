# Eclipse SUMO, Simulation of Urban MObility; see https://eclipse.dev/sumo
# Copyright (C) 2026-2026 German Aerospace Center (DLR) and others.
# This program and the accompanying materials are made available under the
# terms of the Eclipse Public License 2.0 which is available at
# https://www.eclipse.org/legal/epl-2.0/
# This Source Code may also be made available under the following Secondary
# Licenses when the conditions for such availability set forth in the Eclipse
# Public License 2.0 are satisfied: GNU General Public License, version 2
# or later which is available at
# https://www.gnu.org/licenses/old-licenses/gpl-2.0-standalone.html
# SPDX-License-Identifier: EPL-2.0 OR GPL-2.0-or-later

# @file    fuelexpr.py
# @author  Justin Stewart
# @date    2026-11-20

"""
Safe evaluator for the fuel-effect expressions stored as text in the MOVES
default database (generalfuelratioexpression). The text is parsed to a syntax
tree and only arithmetic, comparisons, and/or, the functions exp, ln, least,
greatest and if are interpreted; nothing from the database is ever executed.

    evaluate("1+0.01*least(10,ETOHVolume)", {"ETOHVolume": 10.0})
"""
import ast
import math
import re

_BINARY = {
    ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b,
    ast.Mult: lambda a, b: a * b, ast.Div: lambda a, b: a / b,
}
_COMPARE = {
    ast.Lt: lambda a, b: a < b, ast.LtE: lambda a, b: a <= b,
    ast.Gt: lambda a, b: a > b, ast.GtE: lambda a, b: a >= b,
    ast.Eq: lambda a, b: a == b, ast.NotEq: lambda a, b: a != b,
}
_FUNCTIONS = {"exp": math.exp, "ln": math.log, "least": min, "greatest": max}
_MAX_DEPTH = 200


def _normalize(expr):
    # MOVES spells the conditional both if(...) and IF(...) and the logic
    # operators in either case; Python's parser needs one spelling.
    expr = re.sub(r"\b[iI][fF]\s*\(", "IF(", expr)
    return re.sub(r"\b(AND|OR)\b", lambda m: m.group(1).lower(), expr)


def _eval(node, props, depth):
    if depth > _MAX_DEPTH:
        raise ValueError("expression nested too deeply")
    depth += 1
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return node.value
    if isinstance(node, ast.Name):
        if node.id not in props:
            raise ValueError("unknown fuel property %r" % node.id)
        return props[node.id]
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        v = _eval(node.operand, props, depth)
        return -v if isinstance(node.op, ast.USub) else v
    if isinstance(node, ast.BinOp) and type(node.op) in _BINARY:
        return _BINARY[type(node.op)](_eval(node.left, props, depth), _eval(node.right, props, depth))
    if isinstance(node, ast.Compare):
        left = _eval(node.left, props, depth)
        for op, comparator in zip(node.ops, node.comparators):
            if type(op) not in _COMPARE:
                raise ValueError("unsupported comparison")
            right = _eval(comparator, props, depth)
            if not _COMPARE[type(op)](left, right):
                return False
            left = right
        return True
    if isinstance(node, ast.BoolOp):
        results = (_eval(v, props, depth) for v in node.values)
        return all(results) if isinstance(node.op, ast.And) else any(results)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.keywords:
        name = node.func.id
        if name == "IF":
            if len(node.args) != 3:
                raise ValueError("if() takes three arguments")
            branch = node.args[1] if _eval(node.args[0], props, depth) else node.args[2]
            return _eval(branch, props, depth)
        if name in _FUNCTIONS and node.args:
            return _FUNCTIONS[name](*[_eval(a, props, depth) for a in node.args])
    raise ValueError("unsupported construct in fuel expression")


def evaluate(expr, props):
    """Evaluate a fuel-effect expression; props maps property name -> float."""
    try:
        tree = ast.parse(_normalize(expr).strip(), mode="eval")
        return float(_eval(tree.body, props, 0))
    except (SyntaxError, RecursionError, MemoryError) as e:
        raise ValueError("cannot parse fuel expression: %s" % e) from None
    except (ArithmeticError, TypeError) as e:
        raise ValueError("cannot evaluate fuel expression %r: %s" % (expr, e)) from None
