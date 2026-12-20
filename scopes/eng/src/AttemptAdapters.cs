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
            var slots = request.Field("assignments");
            var workers = record.Field("workers").Items().ToArray();
            var closed = record.Field("closed");
            var failed = workers.Any(w => w.Field("failed").ValueKind == JsonValueKind.True);
            var batch = Check(name);
            if (!Current(request) || !SameTool(request) || !SamePayload("eng build " + name)
                || request.Field("checkout").Text() != order.Checkout || request.Field("project").Text() != project
                || !Guid.TryParseExact(request.Field("invocation").Text(), "N", out _)
                || request.Field("runtime").Field("python").Text() is not { Length: > 0 } python
                || python != evidence.Field("tools").Field("pytest selection" + suffix).Text()
                || record.Field("admitted").ValueKind != JsonValueKind.True
                || record.Field("exit").Number() != (failed ? 1 : 0)
                || record.Field("exit").Number() != exits.Field(name).Number()
                || record.Field("status").Text() != (failed ? "failed" : "ok")
                || !closed.Keys().SetEquals(slots.Keys()) || slots.Keys().Count != workers.Length
                || !slots.Keys().SetEquals(workers.Select(w => w.Field("slot").Text()))
                || !(shared ? slots.Keys().SetEquals(["repository", "models"])
                    || slots.Keys().SetEquals(["repository", "models", "independent"])
                    : slots.Keys().SetEquals(["isolated"])))
            {
                batch.Gaps.Add(name);
            }

            var phases = new Dictionary<string, List<string>>();
            foreach (var worker in workers)
            {
                var slot = worker.Field("slot").Text();
                var process = shared ? slot : "python " + project;
                var suite = slot == "independent" ? "models" : process;
                var session = worker.Field("session");
                var code = worker.Field("exit").Number();
                var ticket = request.Field("invocation").Text() + ":" + slot;
                if (code is not (0 or 1) || code != exits.Field(process).Number()
                    || worker.Field("ticket").Text() != ticket || session.Field("ticket").Text() != ticket
                    || worker.Field("drained").ValueKind != JsonValueKind.True
                    || worker.Field("gaps").ValueKind != JsonValueKind.Array || worker.Field("gaps").GetArrayLength() != 0
                    || !JsonElement.DeepEquals(request.Field("runtime"), session.Field("runtime"))
                    || session.Field("finish").Number() != code || session.Field("returned").Number() != code
                    || !slots.Field(slot).NonemptyNames() || !slots.Field(slot).SameSet(session.Field("cases"))
                    || !worker.Field("phaseHash").IsDigest() || !worker.Field("configurationHash").IsDigest()
                    || worker.Field("phaseHash").Text() != session.Field("phaseHash").Text()
                    || worker.Field("phaseHash").Text() != closed.Field(slot).Field("phaseHash").Text()
                    || worker.Field("configurationHash").Text() != closed.Field(slot).Field("configurationHash").Text())
                {
                    batch.Gaps.Add(process + " session");
                }
                if (!phases.ContainsKey(suite))
                {
                    phases.Add(suite, []);
                }
                foreach (var id in slots.Field(slot).Names())
                {
                    phases[suite].AddRange([id + " setup", id + " call", id + " teardown"]);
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
        return record.Field("admitted").ValueKind == JsonValueKind.True
            && SameTool(record.Field("order")) && SamePayload("eng " + name)
            && code is >= 0 and < 128 && code == exits.Field(name).Number()
            && record.Field("exit").Number() == (code == 0 ? 0 : 1)
            && record.Field("exit").Number() == exits.Field("eng " + name).Number()
            && record.Field("status").Text() == (code == 0 ? "ok" : "failed")
            && receipt.Field("drained").ValueKind == JsonValueKind.True
            && (!output || receipt.Field("outputHash").IsDigest());
    }

    private void TestTargets()
    {
        var setups = evidence.Field("dotnetSetup");
        var executions = evidence.Field("dotnetExecutions");
        var required = new HashSet<string>();
        if (!setups.Keys().SetEquals(expansion.Field("frameworks").Keys()))
        {
            Check("delivery").Gaps.Add(".NET setup");
        }
        foreach (var (project, frameworks) in expansion.Field("frameworks").Fields())
        {
            var setup = setups.Field(project);
            var targets = setup.Field("targets");
            if (!Current(setup) || setup.Field("project").Text() != project
                || setup.Field("checkout").Text() != order.Checkout
                || setup.Field("host").Field("version").Text() != evidence.Field("tools").Field("dotnet --version").Text()
                || !setup.Field("restore").Field("hash").IsDigest() || setup.Field("restore").Field("exit").Number() != 0
                || !frameworks.SameSet(setup.Field("frameworks")) || !frameworks.SameSet(targets.Keys()))
            {
                Check("delivery").Gaps.Add("native " + project + " setup");
            }
            foreach (var framework in frameworks.Names())
            {
                var name = $"native {project} [{framework}]";
                var target = targets.Field(framework);
                var kind = expansion.Field("builds").Field(name).Text();
                if (target.Field("kind").Text() != kind || target.Field("framework").Text() != framework
                    || target.Field("build").Field("exit").Number() != 0 || !target.Field("build").Field("hash").IsDigest())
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
                    || !record.Field("receipt").Field("command").Items().Any())
                {
                    Check("eng " + name).Gaps.Add("eng " + name);
                }
            }
        }
        foreach (var extra in executions.Keys().Except(required))
        {
            Check("delivery").Gaps.Add(extra + " unexpected .NET execution");
        }
    }

    private static bool SameFields(JsonElement left, JsonElement right, string[] names) =>
        names.All(n => left.Field(n).ValueKind != JsonValueKind.Undefined
            && right.Field(n).ValueKind != JsonValueKind.Undefined && JsonElement.DeepEquals(left.Field(n), right.Field(n)));

    private void MemberCommands()
    {
        var versions = expansion.Field("nodeVersions");
        var setups = evidence.Field("nodeSetup");
        var executions = evidence.Field("nodeExecutions");
        var required = new HashSet<string>();
        if (!versions.SameSet(setups.Keys()))
        {
            Check("delivery").Gaps.Add("node setup");
        }
        foreach (var version in versions.Names())
        {
            var setup = setups.Field(version);
            var runtime = setup.Field("runtime");
            var members = setup.Field("members").Items().ToArray();
            if (!Current(runtime) || runtime.Field("node").Field("version").Text() != version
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
                if (!steps.UniqueNames() || !JsonElement.DeepEquals(steps, member.Field("steps")))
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
                    if (!Completed(name, record, step == "test" || listing)
                        || !SameFields(launch, setup, ["runtime"]) || !SameFields(launch, member, ["manifestHash"])
                        || launch.Field("step").Text() != step || launch.Field("member").Text() != path
                        || (listing && !launch.Field("files").SameSet(inputs.Field(name)))
                        || (step == "test" && (!launch.Field("cases").SameSet(selected.Field(name))
                            || setup.Field("discovery").Field(path).Number() != 0)))
                    {
                        Check("eng " + name).Gaps.Add("eng " + name);
                    }
                }
            }
        }
        foreach (var extra in executions.Keys().Except(required))
        {
            Check("delivery").Gaps.Add(extra + " unexpected Node command");
        }
    }
}
