"""Exercise the required proof gate with a deliberately false identity."""

from z3 import BitVec, Solver

PROOF_CASES = ("word-identity",)


def run_proofs() -> list[tuple[str, str, str]]:
    """Ask for a counterexample to the declared identity."""
    word = BitVec("word", 32)
    solver = Solver()
    solver.add(word + 1 != word)
    return [("word-identity", "unsat", str(solver.check()))]
