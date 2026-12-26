using System.Text.Json;

namespace Eng;

internal sealed partial class Assessment
{
    private bool SameTool(JsonElement command) =>
        command.Field("tool").Text() == order.Tool && command.Field("assemblyHash").Text() == order.AssemblyHash;

    private bool Current(JsonElement command) =>
        command.Field("candidate").Text() == order.Request.Candidate
        && command.Field("attempt").Text() == order.Request.Attempt;

    private bool SamePayload(string label) =>
        inputs.Field("eng build").SameSet(inputs.Field(label));

    private void Adapters()
    {
        var payload = inputs.Field("eng build");
        if (!payload.NonemptyNames() || !payload.Names().Contains(order.AssemblyHash + "  eng.dll"))
        {
            Unknown("eng build");
        }
        foreach (var consumer in new[] { "trace", "plan", "repository", "models", "assessment" })
        {
            var label = "eng build " + consumer;
            if (!SamePayload(label))
            {
                Check("integrity").Gaps.Add(label);
            }
        }
        PythonBatches();
        TestTargets();
        MemberCommands();
        RubySuites();
        foreach (var extra in order.Deliveries.Keys.Except(plan.Processes))
        {
            Check("delivery").Gaps.Add(extra + " unexpected receipt");
        }
    }

    private static bool WorkerSchedule(JsonElement[] workers, bool shared)
    {
        var barrier = 0;
        foreach (var worker in workers)
        {
            if (worker.Field("startedMs").Number() is not int start || start < 0
                || worker.Field("endedMs").Number() is not int end || end < start)
            {
                return false;
            }
            if (PytestSlots.First.Contains(worker.Field("slot").Text()))
            {
                barrier = Math.Max(barrier, end);
            }
        }
        return !shared || workers.Where(w => PytestSlots.Second.Contains(w.Field("slot").Text()))
            .All(w => w.Field("startedMs").Number() >= barrier);
    }

    private void PythonBatches()
    {
        var batches = evidence.Field("pytestExecutions");
        var projects = expansion.Field("python").Keys().Select(p => p == "" ? "." : p).ToHashSet();
        foreach (var extra in batches.Keys().Except(projects))
        {
            Check("delivery").Gaps.Add("unexpected pytest execution " + extra);
        }
        foreach (var project in projects)
        {
            var shared = project == ".";
            var suffix = shared ? "" : " " + project;
            var name = "pytest execution" + suffix;
            var record = batches.Field(project);
            var request = record.Field("order");
            var runtime = request.Field("runtime");
            var slots = request.Field("assignments");
            var enrollment = runtime.Field("enrollmentHash");
            var workers = record.Field("workers").Items().ToArray();
            var closed = record.Field("closed");
            var failed = workers.Any(w => w.Field("failed").ValueKind == JsonValueKind.True);
            var batch = Check(name);
            if (!Current(request) || !SameTool(request) || !SamePayload("eng build " + name)
                || request.Field("checkout").Text() != order.Checkout || request.Field("project").Text() != project
                || !Guid.TryParseExact(request.Field("invocation").Text(), "N", out _)
                || !record.Field("workers").Sealed(order.Deliveries.GetValueOrDefault(name))
                || !WorkerSchedule(workers, shared)
                || (enrollment.ValueKind == JsonValueKind.Undefined
                    ? slots.Keys().Contains("companion")
                        || slots.Field("independent").Names().Any(n => !ModelEnrollment.Original(n))
                    : !shared || !enrollment.IsDigest())
                || runtime.Field("directory").Text() != (shared ? order.Checkout : Path.Join(order.Checkout, project))
                || !Path.IsPathFullyQualified(runtime.Field("executable").Text())
                || !Path.IsPathFullyQualified(runtime.Field("prefix").Text())
                || !Path.IsPathFullyQualified(runtime.Field("plugin").Text())
                || string.IsNullOrWhiteSpace(runtime.Field("pytest").Text())
                || runtime.Field("python").Text() is not { Length: > 0 } python
                || python != evidence.Field("tools").Field("pytest selection" + suffix).Text()
                || record.Field("admitted").ValueKind != JsonValueKind.True
                || record.Field("exit").Number() != (failed ? 1 : 0)
                || record.Field("exit").Number() != exits.Field(name).Number()
                || record.Field("status").Text() != (failed ? "failed" : "ok")
                || !closed.Keys().SetEquals(slots.Keys()) || slots.Keys().Count != workers.Length
                || !slots.Keys().SetEquals(workers.Select(w => w.Field("slot").Text()))
                || !PytestSlots.Valid(shared, slots.Keys()))
            {
                batch.Gaps.Add(name);
            }

            foreach (var worker in workers)
            {
                var slot = worker.Field("slot").Text();
                var process = shared ? slot : "python " + project;
                var session = worker.Field("session");
                var code = worker.Field("exit").Number();
                var ticket = request.Field("invocation").Text() + ":" + slot;
                if (code is not (0 or 1) || code != exits.Field(process).Number()
                    || worker.Field("ticket").Text() != ticket || session.Field("ticket").Text() != ticket
                    || worker.Field("drained").ValueKind != JsonValueKind.True
                    || worker.Field("gaps").ValueKind != JsonValueKind.Array || worker.Field("gaps").GetArrayLength() != 0
                    || worker.Field("failed").ValueKind is not (JsonValueKind.True or JsonValueKind.False)
                    || (code != 0 && worker.Field("failed").ValueKind != JsonValueKind.True)
                    || !SameFields(request, session, ["runtime"])
                    || session.Field("finish").Number() != code || session.Field("returned").Number() != code
                    || !slots.Field(slot).NonemptyNames() || !slots.Field(slot).SameSet(session.Field("cases"))
                    || (slot == "companion" && !ModelEnrollment.CompanionModules(order.Checkout,
                        slots.Field(slot).Names(), session.Field("modules").Names()))
                    || !worker.Field("phaseHash").IsDigest() || !worker.Field("configurationHash").IsDigest()
                    || worker.Field("phaseHash").Text() != session.Field("phaseHash").Text()
                    || worker.Field("phaseHash").Text() != closed.Field(slot).Field("phaseHash").Text()
                    || worker.Field("configurationHash").Text() != closed.Field(slot).Field("configurationHash").Text())
                {
                    batch.Gaps.Add(process + " session");
                }
            }

            // Even a wholly missing assignment owes a comparison. Neither
            // the surviving keys nor the replies define the logical suites.
            Dictionary<string, List<string>> phases = shared
                ? new() { ["repository"] = [], ["models"] = [] }
                : new() { ["python " + project] = [] };
            foreach (var (slot, nodes) in slots.Fields())
            {
                var suite = shared ? (PytestSlots.Peer(slot) ? "models" : slot) : "python " + project;
                if ((!shared && slot != "isolated") || !phases.TryGetValue(suite, out var expected))
                {
                    Unknown(suite + " selection");
                    continue;
                }
                foreach (var id in nodes.Names())
                {
                    expected.AddRange([id + " setup", id + " call", id + " teardown"]);
                }
            }
            foreach (var (suite, cases) in phases)
            {
                if (!selected.Field(suite).SameSet(cases))
                {
                    Unknown(suite + " selection");
                }
            }
        }
    }

    private bool Completed(string name, JsonElement record, bool output)
    {
        var receipt = record.Field("receipt");
        var code = receipt.Field("nativeExit").Number();
        return record.Sealed(order.Deliveries.GetValueOrDefault(name))
            && record.Field("admitted").ValueKind == JsonValueKind.True
            && SameTool(record.Field("order")) && SamePayload("eng " + name)
            && code is >= 0 and < 128 && code == exits.Field(name).Number()
            && record.Field("exit").Number() == (code == 0 ? 0 : 1)
            && record.Field("exit").Number() == exits.Field("eng " + name).Number()
            && record.Field("status").Text() == (code == 0 ? "ok" : "failed")
            && receipt.Field("drained").ValueKind == JsonValueKind.True
            && (output ? receipt.Field("outputHash").IsDigest()
                : receipt.Field("outputHash").ValueKind == JsonValueKind.Undefined);
    }

    private static bool ProgramIdentity(JsonElement program) =>
        Path.IsPathFullyQualified(program.Field("path").Text()) && program.Field("digest").IsDigest()
        && !string.IsNullOrWhiteSpace(program.Field("version").Text());

    private static bool TargetCommands(JsonElement launch, JsonElement target, JsonElement receipt)
    {
        var host = launch.Field("host").Field("path").Text();
        var assembly = launch.Field("assembly").Text();
        var directory = launch.Field("directory").Text();
        var runner = launch.Field("runner").Text();
        var methods = target.Field("methods");
        return runner is "mtp" or "vstest"
            && Path.IsPathFullyQualified(assembly) && Path.IsPathFullyQualified(directory)
            && launch.Field("targetHash").IsDigest() && launch.Field("payloadHash").IsDigest()
            && launch.Field("listCommand").Items().Any()
            && target.Field("listing").Field("command").ValueKind == JsonValueKind.Array
            && JsonElement.DeepEquals(launch.Field("listCommand"), target.Field("listing").Field("command"))
            && (runner == "mtp"
                ? launch.Field("methodsCommand").SameSet(Array.Empty<string>())
                    && launch.Field("methodsHash").ValueKind == JsonValueKind.String
                    && launch.Field("methodsHash").Text() == "" && methods.ValueKind == JsonValueKind.Undefined
                : methods.Field("exit").Number() == 0 && launch.Field("methodsHash").IsDigest()
                    && methods.Field("hash").Text() == launch.Field("methodsHash").Text()
                    && launch.Field("methodsCommand").Items().Any() && methods.Field("command").Items().Any()
                    && JsonElement.DeepEquals(launch.Field("methodsCommand"), methods.Field("command")))
            && receipt.Field("command").Names().SequenceEqual(
                [host, .. DotnetExecution.Arguments(runner, assembly, directory)]);
    }

    // The outer restore acquires its targets later. Only test builds
    // acquire discovery records; all other fields must still be present.
    private bool SameSetup(string name, JsonElement row, params string[] later) =>
        order.Setups.TryGetValue(name, out var fields) && fields != null
        && fields.Keys.ToHashSet().SetEquals(row.Keys().Except(later))
        && fields.All(p => row.Field(p.Key).Sealed(p.Value));

    private static bool Built(JsonElement step) => step.Field("exit").Number() == 0
        && step.Field("hash").IsDigest() && step.Field("command").Items().Any()
        && step.Field("command").Names().All(v => v.Length != 0);

    private void TestTargets()
    {
        var setups = evidence.Field("dotnetSetup");
        var executions = evidence.Field("dotnetExecutions");
        var required = new HashSet<string>();
        var expected = new HashSet<string>();
        var compiled = new HashSet<string>();
        if (!setups.Keys().SetEquals(expansion.Field("frameworks").Keys()))
        {
            Check("delivery").Gaps.Add(".NET setup");
        }
        foreach (var (project, frameworks) in expansion.Field("frameworks").Fields())
        {
            var setup = setups.Field(project);
            var targets = setup.Field("targets");
            expected.Add("native " + project);
            if (!SameSetup("native " + project, setup, "targets")
                || !Current(setup) || setup.Field("project").Text() != project
                || setup.Field("checkout").Text() != order.Checkout
                || !Guid.TryParseExact(setup.Field("invocation").Text(), "N", out _)
                || !setup.Field("projectHash").IsDigest() || !ProgramIdentity(setup.Field("host"))
                || setup.Field("host").Field("version").Text() != evidence.Field("tools").Field("dotnet --version").Text()
                || !Built(setup.Field("restore"))
                || !frameworks.SameSet(setup.Field("frameworks")) || !frameworks.SameSet(targets.Keys()))
            {
                Check("delivery").Gaps.Add("native " + project + " setup");
            }
            foreach (var framework in frameworks.Names())
            {
                var name = $"native {project} [{framework}]";
                var target = targets.Field(framework);
                var kind = expansion.Field("builds").Field(name).Text();
                expected.Add(name);
                compiled.UnionWith(target.Field("inputs").Names());
                if (!SameSetup(name, target, kind == "tests" ? ["listing", "methods"] : [])
                    || !target.Field("inputs").UniqueNames() || !Path.IsPathFullyQualified(target.Field("directory").Text())
                    || target.Field("kind").Text() != kind || target.Field("framework").Text() != framework
                    || !Built(target.Field("build")))
                {
                    Check("delivery").Gaps.Add(name + " build");
                }
                if (kind != "tests")
                {
                    continue;
                }
                required.Add(name);
                var record = executions.Field(name);
                var launch = record.Field("order");
                string[] projectFields = ["project", "projectHash", "host", "checkout", "invocation"];
                string[] targetFields = ["directory", "assembly", "targetHash", "payloadHash", "framework", "runner"];
                if (!Completed(name, record, true) || !Current(launch)
                    || !SameFields(launch, setup, projectFields) || !SameFields(launch, target, targetFields)
                    || launch.Field("restoreHash").Text() != setup.Field("restore").Field("hash").Text()
                    || launch.Field("buildHash").Text() != target.Field("build").Field("hash").Text()
                    || !launch.Field("listingHash").IsDigest() || target.Field("listing").Field("exit").Number() != 0
                    || launch.Field("listingHash").Text() != target.Field("listing").Field("hash").Text()
                    || !launch.Field("cases").SameSet(selected.Field(name))
                    || !target.Field("inputs").SameSet(inputs.Field(name))
                    || record.Field("receipt").Field("outputHash").Text() != record.Field("observedHash").Text()
                    || !TargetCommands(launch, target, record.Field("receipt")))
                {
                    Check("eng " + name).Gaps.Add("eng " + name);
                }
            }
        }
        foreach (var extra in order.Setups.Keys.Except(expected))
        {
            Check("delivery").Gaps.Add(extra + " unexpected .NET setup");
        }
        if (!inputs.Field("C# test input observed").SameSet(compiled))
        {
            Check("delivery").Gaps.Add("C# test input inventory");
        }
        foreach (var extra in executions.Keys().Except(required))
        {
            Check("delivery").Gaps.Add(extra + " unexpected .NET execution");
        }
    }

    private static bool SameFields(JsonElement left, JsonElement right, string[] names) =>
        names.All(n => left.Field(n).ValueKind != JsonValueKind.Undefined
            && right.Field(n).ValueKind != JsonValueKind.Undefined && JsonElement.DeepEquals(left.Field(n), right.Field(n)));

    private bool DeliveryInput(JsonElement launch, string step, string name, string member)
    {
        var file = launch.Field("deliveryFile");
        if (file.ValueKind == JsonValueKind.Undefined)
        {
            return step != "test:delivery" || inputs.Field(name).SameSet(Array.Empty<string>());
        }
        return step == "test:delivery" && NodeExecution.DeliveryPath(file.Text())
            && inputs.Field(name).SameSet(new[] { member + "/" + file.Text() });
    }

    private void MemberCommands()
    {
        var versions = expansion.Field("nodeVersions");
        var setups = evidence.Field("nodeSetup");
        var executions = evidence.Field("nodeExecutions");
        var required = new HashSet<string>();
        if (!versions.SameSet(setups.Keys()) || !versions.SameSet(order.NodeRuntimes.Keys))
        {
            Check("delivery").Gaps.Add("node setup");
        }
        var listings = new HashSet<string>();
        foreach (var version in versions.Names())
        {
            var setup = setups.Field(version);
            var runtime = setup.Field("runtime");
            var members = setup.Field("members").Items().ToArray();
            var clone = runtime.Field("checkout").Text();
            var invocation = runtime.Field("invocation").Text();
            if (!Current(runtime) || !runtime.Sealed(order.NodeRuntimes.GetValueOrDefault(version))
                || !Guid.TryParseExact(invocation, "N", out _) || !Path.IsPathFullyQualified(clone)
                || Path.GetFileName(clone) != "checkout-" + invocation
                || !ProgramIdentity(runtime.Field("node")) || !ProgramIdentity(runtime.Field("pnpm"))
                || runtime.Field("node").Field("version").Text() != version
                || runtime.Field("pnpm").Field("version").Text() != evidence.Field("tools").Field("pnpm").Text()
                || setup.Field("installExit").Number() != 0 || setup.Field("membersExit").Number() != 0
                || !expansion.Field("members").Field(version).SameSet(members.Select(m => m.Field("path").Text())))
            {
                Check("delivery").Gaps.Add("node " + version + " setup");
            }
            foreach (var member in members)
            {
                var path = member.Field("path").Text();
                var prefix = $"node {version} {path}";
                var steps = expansion.Field("commands").Field(prefix);
                if (!steps.UniqueNames() || !member.Field("steps").UniqueNames()
                    || !member.Field("tests").UniqueNames() || !member.Field("manifestHash").IsDigest()
                    || !JsonElement.DeepEquals(steps, member.Field("steps")))
                {
                    Check("delivery").Gaps.Add(prefix + " commands");
                }
                foreach (var step in steps.Names())
                {
                    var name = prefix + " " + step;
                    required.Add(name);
                    var record = executions.Field(name);
                    var launch = record.Field("order");
                    var listing = step == "typecheck" && member.Field("tests").Names().Length > 0;
                    if (step == "test")
                    {
                        listings.Add(name);
                    }
                    if (!Completed(name, record, step == "test" || listing)
                        || !SameFields(launch, setup, ["runtime"]) || !SameFields(launch, member, ["manifestHash"])
                        || launch.Field("step").Text() != step || launch.Field("member").Text() != path
                        || !DeliveryInput(launch, step, name, path)
                        || (listing ? !launch.Field("files").SameSet(member.Field("tests"))
                            || !launch.Field("files").SameSet(inputs.Field(name))
                            : !launch.Field("files").SameSet(Array.Empty<string>()))
                        || launch.Field("listingHash").ValueKind != JsonValueKind.String
                        || (step == "test"
                            ? !launch.Field("cases").SameSet(selected.Field(name))
                                || !launch.Field("listingHash").IsDigest()
                                || launch.Field("listingHash").Text() != order.NodeListings.GetValueOrDefault(name)
                                || setup.Field("discovery").Field(path).Number() != 0
                            : launch.Field("listingHash").Text() != "" || !launch.Field("cases").SameSet(Array.Empty<string>())))
                    {
                        Check("eng " + name).Gaps.Add("eng " + name);
                    }
                }
            }
        }
        foreach (var extra in order.NodeListings.Keys.Except(listings))
        {
            Check("delivery").Gaps.Add(extra + " unexpected Node list");
        }
        foreach (var extra in executions.Keys().Except(required))
        {
            Check("delivery").Gaps.Add(extra + " unexpected Node command");
        }
    }
}
