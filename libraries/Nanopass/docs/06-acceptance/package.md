# Hcoona.Nanopass acceptance

## NANO-001

Refines [NANO-001](../03-requirements/package.md#nano-001) via [NanopassGenerator](../../generators/NanopassGenerator.cs): a package reference activates the analyzer; the consumer compiles against the generated language descriptor.

Predicate: Compare a fixed grammar declaration with the generated type and name. The compiler and relational checks observe the mapping directly.

Compile a consumer grammar with only the package reference. The generated descriptor must carry the declared language name; omitting the analyzer must fail the build.

[The package check](../../tests/test_contract.py) builds
`lib/net11.0/Hcoona.Nanopass.dll` together with
`analyzers/dotnet/cs/Hcoona.Nanopass.Generators.dll`. It compares the
packaged generator with the current build, including when the SDK uses
a separate artifacts directory. See [#2540](https://github.com/hcoona/three/issues/2540)
for the previous path assumption. This worktree does not publish packages.

- [Architecture and design invariants](../../docs/02-architecture/overview.md)
- [Validation and testing strategy](../../docs/06-acceptance/validation.md)
- [Release notes](../../CHANGELOG.md)
- [Third-party notices (MIT attribution)](../../THIRD-PARTY-NOTICES.txt)
