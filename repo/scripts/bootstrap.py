"""Start only this worktree's eng. No catalog, command or verdict logic."""

import errno
import hashlib
import json
import os
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from tempfile import TemporaryDirectory

PROJECT = Path("scopes/eng/src/eng.csproj")
LOCK = PROJECT.with_name("packages.lock.json")
ENG_ENTRY = Path("eng/app/eng.dll")
OPTIONS = (
    "-p:Configuration=Release",
    "-p:RestoreLockedMode=true",
    "-p:IncludeSourceRevisionInInformationalVersion=false",
    "-p:EnableSourceControlManagerQueries=false",
    "-p:MSBuildProvideImportedProjects=true",
)

# Reuse is an optimization for a reviewed build recipe, not permission to
# build. A different project, lock or custom import may read arbitrary files.
# See repo/docs/05-design/bootstrap.md before extending this profile.
RECIPE = {
    PROJECT: "8e5a7a81584f9c23ba7ab090e47addf8c84045b1f617eee152630b35b6443833",
    LOCK: "e6871a4d7d6c3815ea24b256af51e3b8d1f742fcb2dc4c2358c8775e024ee5f6",
}


# File-valued inputs and build hooks of the .NET 11 SDK recipe. A fixed
# environment value is not evidence about the files it names.
OVERRIDES = (
    "CompilerResponseFile,AdditionalLibPaths,CscEnvironment,CscToolPath,CscToolExe,"
    "AppConfig,AppConfigForCompiler,CodeAnalysisRuleSet,ResolvedCodeAnalysisRuleSet,"
    "AppHostSourcePath,ApplicationIcon,ApplicationManifest,Win32Resource,Win32Manifest,SourceLink,"
    "AssemblyOriginatorKeyFile,KeyOriginatorFile,KeyContainerName,"
    "NuGetLockFilePath,RestoreConfigFile,RestorePackagesPath,RestoreFallbackFolders,"
    "PreBuildEvent,PostBuildEvent"
).split(",")


# MSBuild imports process variables as properties. Pass an explicit set
# to evaluation AND construction. Never project the launched CLI's env.
HOST = """
    PATH PATHEXT SYSTEMROOT WINDIR COMSPEC SYSTEMDRIVE PROGRAMDATA
    PROGRAMFILES PROGRAMFILES(X86) PROGRAMW6432 PROCESSOR_ARCHITECTURE
    HOME USER USERPROFILE HOMEDRIVE HOMEPATH LOCALAPPDATA APPDATA
    TMPDIR TEMP TMP LANG LANGUAGE LC_ALL LC_CTYPE TZ
    LD_LIBRARY_PATH DYLD_LIBRARY_PATH XDG_CONFIG_HOME XDG_CACHE_HOME XDG_DATA_HOME
    HTTP_PROXY HTTPS_PROXY ALL_PROXY NO_PROXY SSL_CERT_DIR SSL_CERT_FILE
    DOTNET_ROOT DOTNET_ROOT_X64 DOTNET_ROOT_X86 DOTNET_ROOT_ARM64
    DOTNET_CLI_HOME DOTNET_NOLOGO DOTNET_CLI_TELEMETRY_OPTOUT DOTNET_PROCESSOR_COUNT
    DOTNET_SYSTEM_GLOBALIZATION_INVARIANT CI CONTINUOUSINTEGRATIONBUILD
""".split()
SETTINGS = """
    DefineConstants LangVersion Nullable CheckForOverflowUnderflow
    TreatWarningsAsErrors WarningsAsErrors WarningsNotAsErrors NoWarn
    RuntimeIdentifier RuntimeIdentifiers AppHostRuntimeIdentifier RuntimeIdentifierGraphPath
    UserRuntimeConfig
""".split()
BUILD_ENV = frozenset(name.upper() for name in (*HOST, *SETTINGS, *OVERRIDES))


def build_environment(caller: dict[str, str]) -> dict[str, str]:
    # Some per-file overrides also change SDK target selection if set as
    # global properties. Do not attempt a different build with those paths.
    unsupported = {
        "projectdepsfilepath",
        "projectruntimeconfigfilepath",
        "projectruntimeconfigdevfilepath",
        "assemblyattributespath",
        "compilergeneratedfilesoutputpath",
        "assemblyinformationcacheoutputpath",
        "documentationfile",
        "errorlog",
        "pdbfile",
        "cleanfile",
        "_generateruntimeconfigurationpropertyinputscache",
    }
    for name, value in caller.items():
        if value and name.lower() in unsupported:
            raise ValueError(f"Unsupported eng output override: {name}")
    env = {
        name: value
        for name, value in caller.items()
        if name.upper() in BUILD_ENV
        or name.upper().startswith(("NUGET_", "NUGETPACKAGESOURCECREDENTIALS_"))
    }
    env["DOTNET_CLI_USE_MSBUILD_SERVER"] = "0"
    return env


def digest(path: Path) -> str:
    if not path.is_file():
        raise ValueError(f"Expected a regular file: {path}")
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def identity(data: object) -> str:
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def read_record(path: Path) -> dict:
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Expected a regular eng record: {path}")
    try:
        value = json.loads(path.read_bytes())
        if not isinstance(value, dict):
            raise ValueError("Expected an object.")
        return value
    except (ValueError, RecursionError) as error:
        raise ValueError(f"Invalid eng record: {path}") from error


def storage(work: Path) -> list[str]:
    """Own the SDK's restore, compiler and final output roots in both phases."""
    artifacts = work / "eng"
    base = artifacts / "obj/eng"
    obj = base / "release"
    # --artifacts-path supplies defaults only. Global properties take
    # precedence over the environment and ordinary Directory.Build files.
    return [
        "-p:UseArtifactsOutput=true",
        "-p:UseArtifactsIntermediateOutput=true",
        f"-p:BaseIntermediateOutputPath={base}/",
        f"-p:MSBuildProjectExtensionsPath={base}/",
        f"-p:RestoreOutputPath={base}/",
        f"-p:ProjectAssetsFile={base}/project.assets.json",
        f"-p:IntermediateOutputPath={obj}/",
        f"-p:TargetRefPath={obj}/ref/eng.dll",
        f"-p:GeneratedGlobalUsingsFile={obj}/eng.GlobalUsings.g.cs",
        f"-p:GeneratedAssemblyInfoFile={obj}/eng.AssemblyInfo.cs",
        f"-p:TargetFrameworkMonikerAssemblyAttributesPath={obj}/TargetFramework.cs",
        f"-p:GeneratedMSBuildEditorConfigFile={obj}/eng.GeneratedMSBuildEditorConfig.editorconfig",
        f"-p:ProjectAssetsCacheFile={obj}/eng.assets.cache",
        f"-p:ResolveAssemblyReferencesStateFile={obj}/eng.csproj.AssemblyReference.cache",
        f"-p:BaseOutputPath={artifacts}/bin/eng/",
        f"-p:OutDir={artifacts}/app/",
    ]


def build(
    root: Path,
    work: Path,
    env: dict[str, str],
    *,
    on_success: Callable[[int], None] | None = None,
) -> tuple[Path, list[str]]:
    """One locked direct build. Callers own the lifetime and handoff."""
    entry = work / ENG_ENTRY
    directory = entry.parent.parent
    directory.mkdir()
    process = subprocess.run(
        [
            "dotnet",
            "build",
            PROJECT,
            "--disable-build-servers",
            *OPTIONS,
            *storage(work),
            "--artifacts-path",
            directory,
            "--output",
            entry.parent,
            # A query without an explicit target can exit 0 without building.
            "-target:Build",
            "-getProperty:AppHostSourcePath",
            "-getItem:MSBuildImportedProject,ReferencePath,ReferenceCopyLocalPaths,Analyzer,EditorConfigFiles,Compile",
            f"-getResultOutputFile:{work / 'resolved.json'}",
        ],
        cwd=root,
        env=build_environment(env),
        stdout=sys.stderr,
        check=True,
    )
    # A failed process raises with its exit code. Preserve successful
    # completion too, even when the subsequent output checks fail.
    if on_success is not None:
        on_success(process.returncode)
    for filename in ("eng.dll", "eng.deps.json", "eng.runtimeconfig.json"):
        path = entry.with_name(filename)
        if not path.is_file() or path.is_symlink():
            raise FileNotFoundError(path)
    try:
        return entry, dependencies(root, work)
    except (KeyError, TypeError) as error:
        raise ValueError("Incomplete SDK build results.") from error


def nuget_configs(root: Path, env: dict[str, str]) -> list[Path]:
    """Use NuGet's own precedence, including the user and machine profiles."""
    # An absolute starting directory matters: a relative one can create a
    # new default nuget.config in the checkout on the selected SDK.
    output = subprocess.check_output(
        [
            "dotnet",
            "nuget",
            "config",
            "paths",
            "--working-directory",
            (root / PROJECT).parent.absolute(),
        ],
        cwd=root,
        env=env,
    )
    paths = [Path(os.fsdecode(row)) for row in output.splitlines()]
    if not paths or any(not path.is_absolute() or not path.is_file() for path in paths):
        raise ValueError("Unable to identify the effective NuGet configuration.")
    return paths


def nuget_store(root: Path, env: dict[str, str]) -> Path:
    """Resolve relative globalPackagesFolder settings from the actual project."""
    output = subprocess.check_output(
        [
            "dotnet",
            "nuget",
            "locals",
            "global-packages",
            "--list",
            "--force-english-output",
        ],
        cwd=(root / PROJECT).parent,
        env=env,
    )
    match output.splitlines():
        case [line] if line.startswith(b"global-packages: "):
            store = Path(os.fsdecode(line.removeprefix(b"global-packages: ")))
            if store.is_absolute():
                return store
    raise ValueError("Unable to identify the effective NuGet store.")


def input_key(root: Path, work: Path, env: dict[str, str]) -> str | None:
    """Evaluation only. Use native item inclusion, not Git or source globs."""
    for file, expected in RECIPE.items():
        if not (root / file).is_file():
            raise FileNotFoundError(root / file)
        data = (root / file).read_bytes().replace(b"\r\n", b"\n")
        if hashlib.sha256(data).hexdigest() != expected:
            return None

    project = root / PROJECT
    runtime = project.with_name("runtimeconfig.template.json")
    if project.with_name("packages.eng.lock.json").exists():
        return None
    for folder in project.parents:
        if any(
            (folder / name).exists() for name in ("MSBuild.rsp", "Directory.Build.rsp")
        ):
            return None

    env = build_environment(env)
    result = work / "evaluation.json"
    subprocess.run(
        [
            "dotnet",
            "msbuild",
            PROJECT,
            "-nologo",
            *OPTIONS,
            *storage(work),
            f"-p:ArtifactsPath={work / 'eng'}",
            "-getProperty:MSBuildVersion,MSBuildBinPath,NETCoreSdkVersion,TargetFramework,"
            "DefineConstants,UserRuntimeConfig,ProjectAssetsFile,RuntimeIdentifierGraphPath,"
            + ",".join(OVERRIDES),
            "-getItem:MSBuildImportedProject,Compile,EditorConfigFiles,GlobalAnalyzerConfigFiles,EmbeddedResource,None",
            f"-getResultOutputFile:{result}",
        ],
        cwd=root,
        env=env,
        stdout=sys.stderr,
        check=True,
    )
    result_data = read_record(result)
    try:
        props, items = result_data["Properties"], result_data["Items"]
        if any(props.pop(name) for name in OVERRIDES):
            return None
        if Path(props.pop("UserRuntimeConfig")) != runtime:
            return None
        assets = work / "eng/obj/eng/project.assets.json"
        if Path(props.pop("ProjectAssetsFile")) != assets:
            return None
        if any(
            Path(row["FullPath"]) not in {root / LOCK, runtime} for row in items["None"]
        ):
            return None

        sdk = Path(props["MSBuildBinPath"])
        graph = Path(props.pop("RuntimeIdentifierGraphPath"))
        if graph != sdk / "PortableRuntimeIdentifierGraph.json":
            return None
        imports = [Path(row["FullPath"]) for row in items["MSBuildImportedProject"]]
        if not imports or not items["Compile"] or items["EmbeddedResource"]:
            return None
        manifests = sdk.parents[1] / "sdk-manifests"
        if any(
            not (p.is_relative_to(sdk) or p.is_relative_to(manifests)) for p in imports
        ):
            return None

        files = [root / "global.json", graph, *nuget_configs(root, env), *imports]
        for kind in ("Compile", "EditorConfigFiles", "GlobalAnalyzerConfigFiles"):
            for row in items[kind]:
                path = Path(row["FullPath"])
                if kind != "GlobalAnalyzerConfigFiles" or path.exists():
                    files.append(path)
    except (KeyError, TypeError, IndexError) as error:
        raise ValueError("Incomplete SDK evaluation results.") from error
    if runtime.exists():
        files.append(runtime)
    paths = [
        (str(p.relative_to(root) if p.is_relative_to(root) else p), digest(p))
        for p in files
    ]
    # The host path may include a worktree-specific virtual environment.
    # SDK location and version come from the actual evaluation above.
    environment = {k: v for k, v in env.items() if k.upper() != "PATH"}
    store = nuget_store(root, env)
    return identity(
        [
            digest(Path(__file__)),
            digest(Path(__file__).with_name("__main__.py")),
            digest(Path(__file__).with_name("__init__.py")),
            OPTIONS,
            props,
            paths,
            environment,
            str(store),
        ]
    )


def dependencies(root: Path, work: Path) -> list[str]:
    """Check runtime copies and retain the files the SDK actually resolved."""
    resolved = read_record(work / "resolved.json")
    items = resolved["Items"]
    external = set()
    if host := resolved["Properties"]["AppHostSourcePath"]:
        external.add(host)
    for kind in (
        "MSBuildImportedProject",
        "ReferencePath",
        "ReferenceCopyLocalPaths",
        "Analyzer",
        "EditorConfigFiles",
        "Compile",
    ):
        for item in items[kind]:
            source = Path(item["FullPath"])
            local = source.is_relative_to(root) and kind in {
                "Compile",
                "EditorConfigFiles",
            }
            if not local and not source.is_relative_to(work):
                external.add(str(source))
            if kind == "ReferenceCopyLocalPaths":
                destination = Path(item["DestinationSubPath"])
                if destination.anchor or ".." in destination.parts:
                    raise ValueError(
                        f"Unexpected dependency destination: {destination}"
                    )
                target = (work / ENG_ENTRY).parent / destination
                if digest(target) != digest(source):
                    raise ValueError(f"Dependency mismatch: {target}")
    return sorted(external)


def payload(directory: Path) -> dict[str, str]:
    files = {}
    for child in directory.iterdir():
        if child.is_symlink() or not (child.is_dir() or child.is_file()):
            raise ValueError(f"Invalid eng payload file: {child}")
        if child.is_dir():
            for name, value in payload(child).items():
                files[f"{child.name}/{name}"] = value
        else:
            files[child.name] = digest(child)
    return files


def seal(key: str, external: list[str], app: Path) -> str:
    if not external or app.is_symlink():
        raise ValueError(f"Incomplete eng receipt: {app}")
    inputs = {}
    for name in external:
        if (
            not isinstance(name, str)
            or not Path(name).is_absolute()
            or not Path(name).is_file()
        ):
            raise ValueError(f"Unavailable eng dependency: {name}")
        inputs[name] = digest(Path(name))
    return identity([key, inputs, payload(app)])


def acquire(
    root: Path, work: Path, cache: Path, key: str | None, env: dict[str, str]
) -> Path:
    """Bootstrap.Acquire: only complete selections survive this invocation."""
    if key is None:
        return build(root, work, env)[0]

    slot = cache / key
    if not slot.is_symlink() and not slot.exists():
        entry, external = build(root, work, env)
        # Additional fallback stores or a different restore resolution
        # fall outside the single-store reuse profile.
        assets = read_record(work / "eng/obj/eng/project.assets.json")
        folders = assets.get("packageFolders")
        if not isinstance(folders, dict) or len(folders) != 1:
            return entry
        if Path(next(iter(folders))) != nuget_store(root, build_environment(env)):
            return entry
        if any(Path(p).is_relative_to(root) for p in external):
            return entry
        bundle = work / "publish"
        bundle.mkdir()
        entry.parent.rename(bundle / "app")
        receipt = {
            "dependencies": external,
            "digest": seal(key, external, bundle / "app"),
        }
        (bundle / "receipt.json").write_text(json.dumps(receipt), encoding="utf-8")
        try:
            bundle.rename(slot)
        except OSError as error:
            # Concurrent publishers race only on a rename to a nonempty directory.
            if error.errno not in (errno.EEXIST, errno.ENOTEMPTY):
                raise

    app = slot / "app"
    receipt_path = slot / "receipt.json"
    if slot.is_symlink():
        raise ValueError(f"Linked eng record: {slot}")
    match read_record(receipt_path):
        case {"dependencies": list(paths), "digest": str(expected)} if (
            seal(key, paths, app) == expected
        ):
            return app / "eng.dll"
        case _:
            raise ValueError(
                f"Changed eng inputs or payload. Inspect and remove {slot}"
            )


def launch(root: Path, args: list[str]) -> int:
    if not sys.dont_write_bytecode or sys.pycache_prefix != str(
        Path(__file__).with_name("__init__.py")
    ):
        raise ValueError("Expected isolated launcher imports. Use the mise eng task.")
    caller = Path(os.environ.get("MISE_ORIGINAL_CWD", os.getcwd()))

    def git_path(option: str) -> Path:
        data = subprocess.check_output(
            ["git", "rev-parse", "--path-format=absolute", option], cwd=caller
        )
        return Path(os.fsdecode(data.removesuffix(b"\n"))).resolve(strict=True)

    if git_path("--show-toplevel") != root:
        raise ValueError(f"Caller does not select {root}: {caller}")
    common = git_path("--git-common-dir")
    base = Path(
        os.getenv("XDG_CACHE_HOME")
        or os.getenv("LOCALAPPDATA")
        or Path.home() / ".cache"
    )
    cache = base / "eng" / identity(str(common))
    if not base.is_absolute() or any(
        cache.resolve().is_relative_to(p) for p in (root, common)
    ):
        raise ValueError("eng needs an absolute cache location outside the checkout.")
    cache.mkdir(parents=True, exist_ok=True, mode=0o700)
    if cache.is_symlink() or (os.name != "nt" and cache.stat().st_mode & 0o077):
        raise ValueError(f"Expected private eng cache: {cache}")
    host = shutil.which("dotnet")
    if not host:
        raise FileNotFoundError("dotnet not found")
    env = os.environ.copy()
    trace = env.pop("ENG_BOOTSTRAP_TRACE", None)
    with TemporaryDirectory(dir=cache) as tmp:
        work = Path(tmp)
        key = input_key(root, work, env)
        entry = acquire(root, work, cache, key, env)
        if trace == "1":
            print(f"Running dotnet {entry}", file=sys.stderr)
            for name, value in sorted(payload(entry.parent).items()):
                print(f"{value}  {name}", file=sys.stderr)
        return subprocess.run(
            [Path(host).absolute(), entry, *args], cwd=caller
        ).returncode
