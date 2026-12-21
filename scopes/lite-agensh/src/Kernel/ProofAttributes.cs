using System.Diagnostics;

namespace PalLang;

// palcs supplies its own contract vocabulary when verifying Transitions.cs.
// Ordinary builds erase these declaration attributes.
[Conditional("PAL")]
[AttributeUsage(AttributeTargets.Method, AllowMultiple = true)]
internal sealed class RequiresAttribute(string predicate) : Attribute
{
    public string Predicate { get; } = predicate;
}

[Conditional("PAL")]
[AttributeUsage(AttributeTargets.Method, AllowMultiple = true)]
internal sealed class EnsuresAttribute(string predicate) : Attribute
{
    public string Predicate { get; } = predicate;
}
