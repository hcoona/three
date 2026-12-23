# Project inspection

[Child slots](layout.md) are not project folders. A registration cannot
claim a file in the owner's direct `scopes/` tree, even when ignored
by Git. A child project needs its own owner's registration.

The [commands](../02-architecture/ownership.md)
interpret a file the same way. They differ in which files they need to
inspect. This contract assumes one stable checkout.

Start with the [path observation](checkout-access.md#observations-at-a-path).
Keep absence, prohibited access and a failed read separate. Interpret
only complete file contents.

## Classification and identity

Apply the [declaration criteria](../03-requirements/first-version.md#project-declarations)
and [deployment evidence](../03-requirements/first-version.md#copies-and-fixtures)
independently of registration. Distinguish a project, configuration or
verified deployment, and unresolved evidence. Record explicit test
declarations separately. Do not execute project code or use a test
filename as evidence.

For each primary project, supply one of the following observations to
[ownership resolution](../../specs/CatalogInputs.tla). The catalog
determines which declarations need identity evidence.

| Primary project evidence | Effect on the set of Component ID claims |
| --- | --- |
| A confirmed project with a usable name | Apply the [ecosystem mapping](../../../../repo/docs/01-governance/component-classification.md#component-identity). Retain all competing claims for comparison. |
| Confirmed absence or a conclusive defect that rules out an ID, such as a missing required name | Keep the owner boundary unresolved. No ID is contributed. Other owners can still resolve. |
| An unreadable or unobserved declaration, or uncertainty that could hide a claim | The claim set is incomplete. Withhold positive ownership answers across the checkout. |

A file can declare a project without supplying a usable name. Conversely,
a complete parse can rule out the required name even if the role remains
uncertain. That uncertainty affects the file and verification, not the
identity of an unrelated owner. A conclusively malformed declaration
supplies no ID and still fails verification. If the format is unsupported
or evidence conflicts and a possible ID cannot be ruled out, record
uncertainty. Never borrow a name from the directory, an additional
project or a parent component.

A Python [build target](https://hatch.pypa.io/latest/config/build/#build-targets)
under `tool.hatch.build.targets` is independent project evidence even
with uv packaging disabled. Validate the project name before applying
the [shared environment exception](../03-requirements/first-version.md#shared-configuration).

For a private Node.js manifest limited to workspace settings, look for
nonempty member patterns in `workspaces` or `workspaces.packages`. If
absent, check `packages` in the adjacent [pnpm workspace file](https://pnpm.io/workspaces).
Inspect the declaration without expanding globs or loading the members.
Prettier and ESLint configuration alone add no entry point. A package
export or a direct Node.js launch in `start` or a `start:` variant takes
precedence. Recognize a local JS or TS path and simple literal arguments,
for example `node ./server.js --port 3000`. When using launch scripts as
evidence, require strings for every start variant, independent of key
order. If an opaque start command is the only evidence separating a
workspace from an application, report uncertainty. Never run it.
Require a [usable name](https://docs.npmjs.com/cli/v11/configuring-npm/package-json/#name)
for identity, preserving scopes and legacy case rather than imposing
new-package publishing policy.

For a consumer-only [APM manifest](https://microsoft.github.io/apm/reference/manifest-schema/),
check the structure used as evidence: dependency groups must be lists
under `dependencies` or `devDependencies`. Accept a nonempty string or
list of strings for `targets` or its legacy spelling `target`, not both.
Leave target availability and dependency resolution to APM.

For APM bundles, check the sibling `SKILL.md`, [skill collections](https://microsoft.github.io/apm/reference/package-types/)
and authored [primitives](https://microsoft.github.io/apm/producer/write-primitives/).
Check the package root for `*.agent.md`, `*.instructions.md` and `*.prompt.md`,
and both [hook directories](https://github.com/microsoft/apm/blob/v1.0.0/src/apm_cli/integration/hook_integrator.py)
for direct JSON files. Under `.apm/`, check direct prompts and descend
through `instructions/` and `agents/` only. Local compilation can use
nested instructions even when installation deploys no copy.
Apply APM's [agent declaration rules](https://github.com/microsoft/apm/blob/v1.0.0/src/apm_cli/install/primitive_classification.py)
to Markdown in the agent tree and root agent files. Empty directories,
regular files named like optional directories, document-only front matter
and verified deployments supply no bundle evidence. Check relevant copies
even when an authored primitive is already known. An unreadable directory
or disputed copy leaves the evidence unresolved regardless of file order.

## Ruby gems

[Loading a gemspec](https://github.com/ruby/rubygems/blob/v4.0.20/lib/rubygems/specification.rb)
evaluates Ruby code. Do not load it during discovery. Accept the following
bounded declaration, not a search for a name assignment in arbitrary Ruby:

```ruby
require_relative "build/package"

Gem::Specification.new("Clock-Tools", &Package.method(:configure))
```

Use a lowercase `.gemspec` suffix, double quotes, column-one statements
and the spelling shown. Either the local import or the configurator
argument can be absent. Use simple relative import segments (ASCII
letters, digits, underscore and hyphen), a single constant receiver and
a lowercase method identifier. Empty lines and column-one comments are
not statements. Require a literal constructor name using ASCII letters,
digits, periods, underscores or hyphens, with at least one letter and no
leading punctuation. Preserve case. No interpolation, extra statements
or implicit ID from the path. Outside the profile, report uncertainty
rather than executing code or clearing a possible competing claim.

The constructor supplies the declared ID. The [native run](ruby.md)
must confirm the final RubyGems name, including any effect of a loaded
configurator. This is not validation of arbitrary Ruby syntax, packaging
or loadability. Use fixtures with an inert suffix such as `.gemspec.in`.

## Registration and diagnostics

Match the registration by its exact file and typed owner. A component
and group can share a [name and relative Project Path](../06-acceptance/first-version.md#project-ownership).
An additional project can invalidate verification or its own direct
lookup without affecting the identity claims of unrelated components.

Report the path, the failing observation and any competing declaration
needed to explain the result. Identify a malformed supporting agent file
in `relatedPaths`. When the query resolves to a file, a failed inspection
does not erase independently known registration conflicts. Keep unresolved files distinct from
missing ones. An incomplete scan can still report defects at observed
paths. See [paired outcomes](../06-acceptance/first-version.md#local-answer-and-checkout-verdict)
and the [candidate evidence model](../../verification/README.md#candidate-evidence).
