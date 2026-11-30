# Image Occlusion Editor native scenarios

On an interactive Windows x64 desktop with the repository's pinned .NET SDK,
Windows App SDK prerequisites, and WebView2 runtime installed, run from the
repository root in PowerShell:

```powershell
$project = "tests/public/app/ImageOcclusionEditor.NativeScenarios/ImageOcclusionEditor.NativeScenarios.csproj"
dotnet restore $project --locked-mode
dotnet run --project $project --no-restore -c Release
```

The executable returns a nonzero exit status on failure or timeout. It uses a
fresh temporary profile and fixtures. The controlled editor page is test-only;
no SVG-Edit distribution or actual user files are needed. The test checks the
real bridge and WebView2 resource handling, not the packaged application or
SVG-Edit integration.
