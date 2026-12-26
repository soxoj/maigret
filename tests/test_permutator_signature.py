"""Permute.gather's default method must be a plain value, not an expression."""

import ast
import inspect
import textwrap

from maigret.permutator import Permute


def test_default_method_is_a_constant():
    """`"strict" or "all"` folds to "strict": the signature must say "strict"."""
    tree = ast.parse(textwrap.dedent(inspect.getsource(Permute.gather)))
    func = next(
        n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "gather"
    )
    params = func.args.args
    defaults = func.args.defaults
    method_default = defaults[
        [p.arg for p in params[-len(defaults):]].index("method")
    ]
    assert isinstance(method_default, ast.Constant)
    assert method_default.value == "strict"


def test_default_gather_matches_explicit_strict():
    p = Permute({"alice": "username", "bob": "username"})
    assert p.gather() == p.gather(method="strict")
