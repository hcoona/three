# Repository tests

Run `mise exec -- uv run --locked pytest tests/` from the repository root.
Omit `tests/` to include the component suites listed in
[pyproject.toml](../pyproject.toml).

| What to check | Tests |
| --- | --- |
| Repository commands and CI reporting | [Hook commands](test_scripts.py) and [CI evidence](test_ci.py) |
| Original input protection | [Hook decisions](test_protect_inputs.py) and [APM installation](test_apm.py) |
| Project registration and test isolation | [Catalog schema](test_catalog.py) and [component layout](test_component_layout.py) |
| Finite models and expected counterexamples | [TLC runner](test_ownership.py) for both [repository](../verification/README.md) and [eng](../eng/verification/README.md) configurations |

Pytest loads [worktrees.py](worktrees.py) for isolated Git and APM fixtures
across suites. The [CI command](../scripts/ci.py) also loads
[ci_pytest.py](ci_pytest.py) to record test discovery and execution.
