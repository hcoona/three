// SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

using Microsoft.Extensions.Options;

namespace OptionsSubscriber;

internal static class Program
{
    private const string Secondary = "Secondary";
    private static readonly string[] Names = [Options.DefaultName, Secondary];
    private static readonly (string Endpoint, int Timeout) A = ("A", 30);
    private static readonly (string Endpoint, int Timeout)[] Changes = [("B", 30), ("A", 60)];
    private static readonly Send[] Samples = (from name in Names
                                              from value in "AB"
                                              from id in new[] { 1, 2 }
                                              select new Send(name, value, id)).ToArray();

    private static int Main(string[] args)
    {
        var rows = args is [var file] && File.Exists(file) ? File.ReadAllLines(file) : [];
        Array.Sort(rows, StringComparer.Ordinal);
        var inputs = (from sends in Histories(3)
                      from target in Names
                      select (Key: Key(target, sends), Target: target, Sends: sends))
            .OrderBy(input => input.Key, StringComparer.Ordinal).ToArray();
        var comparisons = inputs.Zip(rows).OrderBy(pair => pair.First.Sends.Length).ToArray();

        // Each full input prefix is unique. A missing history is not a history with no calls.
        if (rows.Length != inputs.Length || comparisons.Any(pair =>
            !pair.Second.StartsWith(pair.First.Key, StringComparison.Ordinal)))
        {
            Console.Error.WriteLine(
                $"Incomplete: expected one SerialOracle row per input ({inputs.Length}).");
            return 1;
        }

        var setups = from b in Changes
                     from other in new[] { A, b }
                     select (b, other);
        foreach (var paired in new[] { false, true })
        {
            foreach (var (b, other) in setups)
            {
                var setup = $"B = {b}, other name initially {other}, " +
                    (paired ? "two subscribers" : "one subscriber");
                foreach (var (input, expected) in comparisons)
                {
                    var actual = Observe(input, b, other, paired);
                    var mismatch = actual.FirstOrDefault(row => row != expected);
                    if (mismatch == null)
                        continue;

                    if (mismatch.StartsWith(expected, StringComparison.Ordinal))
                        Console.Error.WriteLine($"Incomplete: truncated model row {expected}");
                    else
                    {
                        Console.Error.WriteLine($"{setup}\nModel: {expected}");
                        for (var i = 0; i < actual.Length; i++)
                            Console.Error.WriteLine($"Subscriber {i + 1}: {actual[i]}");
                    }
                    return 1;
                }

                Console.WriteLine($"Matched {inputs.Length} serial histories: {setup}.");
            }
        }
        return 0;
    }

    private static IEnumerable<Send[]> Histories(int remaining)
    {
        yield return [];
        if (remaining == 0)
            yield break;

        foreach (var prefix in Histories(remaining - 1))
        {
            foreach (var sample in Samples)
                yield return [.. prefix, sample];
        }
    }

    private static string Key(string target, Send[] sends)
    {
        static string Label(string name) => name == Options.DefaultName ? "default" : name;
        var labels = sends.Select(s =>
            $"\"{(s.Name == target ? "" : Label(s.Name) + ":")}{s.Value}{s.Id}\"");
        return $"<<\"{Label(target)}\", {Sequence(labels)}, ";
    }

    // Match the locked TLC's rendering of SerialOracle's finite functions, including the empty one.
    private static string Sequence(IEnumerable<string> items)
    {
        var body = string.Join(", ", items);
        return body.Length == 0 ? "<< >>" : $"<<{body}>>";
    }

    private static string[] Observe((string Key, string Target, Send[] Sends) input,
        (string Endpoint, int Timeout) b, (string Endpoint, int Timeout) other, bool paired)
    {
        var (key, target, sends) = input;
        var first = new MyOptions(A);
        var second = new MyOptions(other);
        var monitor = new SerialMonitor();
        monitor.Set(target, first);
        monitor.Set(target == Secondary ? Options.DefaultName : Secondary, second);
        List<string>[] entries = paired ? [[], []] : [[]];
        var step = 0;
        using var subscription = Subscribe(entries[0]);
        using var peer = paired ? Subscribe(entries[1]) : null;
        foreach (var send in sends)
        {
            step++;
            var options = send.Id == 1 ? first : second;
            (options.Endpoint, options.TimeoutSeconds) = send.Value == 'A' ? A : b;
            monitor.Set(send.Name, options);
        }
        return entries.Select(calls => key + Sequence(calls) + ">>").ToArray();

        IDisposable? Subscribe(List<string> calls)
        {
            return target == Secondary
                ? monitor.OnChangeDedup(name: Secondary, listener: Record)
                : monitor.OnChangeDedup(options => Record(options, null));

            void Record(MyOptions options, string? name)
            {
                var fields = (options.Endpoint, options.TimeoutSeconds);
                var value = fields == A ? "A" : fields == b ? "B" : $"unmapped {fields}";
                calls.Add(target == Secondary
                    ? $"<<{step}, \"{name}\", \"{value}\">>"
                    : $"<<{step}, \"{value}\">>");
            }
        }
    }

    private readonly record struct Send(string Name, char Value, int Id);

    [Serializable]
    private sealed class MyOptions((string Endpoint, int Timeout) initial)
    {
        public string Endpoint { get; set; } = initial.Endpoint;
        public int TimeoutSeconds { get; set; } = initial.Timeout;
    }

    private sealed class SerialMonitor : IOptionsMonitor<MyOptions>
    {
        private readonly Dictionary<string, MyOptions> values = new(StringComparer.Ordinal);
        private event Action<MyOptions, string?>? Changed;

        public MyOptions CurrentValue => Get(Options.DefaultName);
        public MyOptions Get(string? name) => values[name ?? Options.DefaultName];

        public IDisposable? OnChange(Action<MyOptions, string?> listener)
        {
            Changed += listener;
            return null;
        }

        internal void Set(string name, MyOptions value)
        {
            values[name] = value;
            Changed?.Invoke(value, name);
        }
    }
}
