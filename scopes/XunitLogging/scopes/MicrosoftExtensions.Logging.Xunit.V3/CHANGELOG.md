# Changelog

## [1.0.0]

### Added

- Added native xUnit v3 logging through `Xunit.ITestOutputHelper`, with a logger provider and `AddXunit` registration for `Microsoft.Extensions.Logging`.
- Added log level and category filtering, optional scopes, and the same message and exception formatting as the xUnit v2 integration.
