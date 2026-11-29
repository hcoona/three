"""Render the shipping scalar PAL predicates as TLA+ relations."""

from __future__ import annotations

import ast
import re

# Both PAL logical integers and TLA+ integers are mathematical. PAL checks the
# operations in the C# body separately for the representable signed width.
_SYMBOLS = {
    ast.And: "/\\",
    ast.Or: "\\/",
    ast.Eq: "=",
    ast.NotEq: "#",
    ast.Lt: "<",
    ast.LtE: "<=",
    ast.Gt: ">",
    ast.GtE: ">=",
    ast.Add: "+",
    ast.Sub: "-",
}


def _expression(node: ast.expr, names: set[str]) -> str:
    if isinstance(node, ast.Name) and node.id in names:
        return "outcome" if node.id == "Result" else node.id
    if isinstance(node, ast.Constant) and type(node.value) is int:
        if node.value == 2**63 - 1:
            return "Int64Max"
        return str(node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(
        node.op, (ast.Not, ast.USub)
    ):
        op = "~" if isinstance(node.op, ast.Not) else "-"
        return f"({op}{_expression(node.operand, names)})"
    if isinstance(node, ast.BoolOp):
        values = [_expression(item, names) for item in node.values]
        return "(" + f" {_SYMBOLS[type(node.op)]} ".join(values) + ")"
    if isinstance(node, ast.Compare) and len(node.ops) == 1:
        op, left, right = node.ops[0], node.left, node.comparators[0]
    elif isinstance(node, ast.BinOp):
        op, left, right = node.op, node.left, node.right
    else:
        msg = f"Unsupported scalar contract expression {ast.dump(node)}"
        raise ValueError(msg)
    lhs, rhs = _expression(left, names), _expression(right, names)
    return f"({lhs} {_SYMBOLS[type(op)]} {rhs})"


def _predicate(predicate: str, names: set[str]) -> str:
    source = re.sub(r"(?<=\d)L\b", "", predicate)
    source = (
        re.sub(r"!(?!=)", " not ", source)
        .replace("&&", " and ")
        .replace("||", " or ")
    )
    return _expression(ast.parse(source.strip(), mode="eval").body, names)


def relations(source: str) -> tuple[str, set[str]]:
    """Read the parameters and PAL clauses of each method."""
    attribute = r'\[(Requires|Ensures)\(\s*"([^"]+)"\s*\)\]'
    methods = re.compile(
        r"((?:\s*\[(?:Requires|Ensures)\(\s*" + r'"[^"]+"' + r"\s*\)\]\s*)+)"
        r"public static (?:bool|long) (\w+)\(([^)]*)\)",
    )
    # TLAPS's SMT backend reads literals into an OCaml machine integer.
    # Both limbs fit even on a 32-bit host. The product is TLA+ arithmetic.
    high, low = divmod(2**63 - 1, 10**12)
    mid, low = divmod(low, 10**6)
    lines = [
        "--------------------- MODULE KernelContracts ---------------------",
        "EXTENDS Integers",
        f"Int64Max == (({high} * 1000000 + {mid}) * 1000000 + {low})",
        "",
    ]
    found = set()
    for attributes, method, parameters in methods.findall(source):
        names = []
        for param in parameters.split(","):
            kind, name = param.split()
            if kind not in {"bool", "long"}:
                msg = f"Unsupported contract argument {param}"
                raise ValueError(msg)
            names.append(name)
        clauses: dict[str, list[str]] = {"Requires": [], "Ensures": []}
        for clause, predicate in re.findall(attribute, attributes):
            clauses[clause].append(_predicate(predicate, {*names, "Result"}))
        if not clauses["Ensures"] or method in found:
            msg = f"Expected a unique verified contract for {method}"
            raise ValueError(msg)
        found.add(method)
        for label, arguments, conditions in (
            ("Pre", names, clauses["Requires"]),
            ("Post", [*names, "outcome"], clauses["Ensures"]),
        ):
            lines.append(f"{method}{label}({', '.join(arguments)}) ==")
            lines.extend("    /\\ " + item for item in conditions or ["TRUE"])
            lines.append("")
    if len(found) != len(
        re.findall(r"\bpublic static (?:bool|long)\b", source)
    ):
        msg = "Every scalar transition must have a parsed PAL contract."
        raise ValueError(msg)
    return "\n".join(
        [
            *lines,
            "===============================================================",
            "",
        ]
    ), found
