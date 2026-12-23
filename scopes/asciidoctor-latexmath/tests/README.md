# Checking Latexmath

Use a clean standalone Linux clone with full history, no credentials and
only trusted synthetic documents. See [local setup](../../../README.md#local-checks)
and the [runner packages](../../../.github/workflows/ci.yml). Use the
locked Ruby 4 toolchain, native extension build tools, the .NET SDK and
NBGV, and real pdflatex, standalone, fonts, dvisvgm with PDF support and
mutool. The runtime bundle includes logger for Asciidoctor 2.0.26.
Runner preparation also checks Ubuntu's fd-find executable with
`fdfind --version`. The old host step created a shell-local `fd`
alias on some machines; the migrated suite and consumer do not invoke
that alias. No user-home symlink is required.
Do not change the shared Git configuration to accommodate
[NBGV and linked worktrees](https://github.com/hcoona/three/issues/2548).

From the repository root, check [all model cases](test_latexmath_models.py)
with the [locked TLC tools](../../../repo/verification/README.md):

```sh
mise exec -- uv run --locked pytest -q scopes/asciidoctor-latexmath/tests
```

For direct Ruby development use a fresh, disposable profile with private
HOME, TMPDIR, GEM_HOME and GEM_PATH outside the checkout. Set
`BUNDLE_FROZEN=1` and `BUNDLE_PATH__SYSTEM=true` for that private gem
home. From the root restore `mise exec -- dotnet tool restore`, then
from the gem directory run:

```sh
mise exec -- bundle install
mise exec -- bundle exec standardrb
mise exec -- bundle exec rspec
```

The default [spec helper](spec_helper.rb) uses a fake command runner.
Do not treat the performance smoke or those renderings as evidence
of real installed tool support. The [original-gem examples](integration/package_spec.rb)
share one sealed build through suite completion and normal Ruby exit,
without publishing. They isolate each working directory and run the
[installed consumer](fixtures/consumer.rb) in a separate Ruby process.
Also keep [compiler launch](integration/compiler_launch_spec.rb),
[timeout](integration/security_and_timeout_spec.rb) and checkout isolation
checks. Preserve failures, pending rows and errors outside examples.

The [full Ruby stage](../../../repo/docs/05-design/ruby.md) checks
style coverage, preselection, native attendance, checkout cleanliness
including ignored files, and binding. It is part of the full merge
job, not a standalone acceptance shortcut. See [the acceptance index](../docs/README.md#acceptance-index)
for the independent checks and manual review boundaries.
