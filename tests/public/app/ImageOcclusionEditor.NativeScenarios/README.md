# Image Occlusion Editor native scenarios

On an interactive Windows x64 desktop with the repository's pinned .NET SDK,
Windows App SDK prerequisites, and WebView2 runtime installed, run from the
repository root in PowerShell:

```powershell
dotnet restore tests/public/app/ImageOcclusionEditor.NativeScenarios/ImageOcclusionEditor.NativeScenarios.csproj -p:Platform=x64
dotnet build tests/public/app/ImageOcclusionEditor.NativeScenarios/ImageOcclusionEditor.NativeScenarios.csproj --no-restore -p:Platform=x64
winapp run tests/public/app/ImageOcclusionEditor.NativeScenarios/bin/x64/Debug/net10.0-windows10.0.22000.0/win-x64/ImageOcclusionEditor.NativeScenarios.exe
```

The executable returns a nonzero exit status on failure or timeout. It uses a
fresh temporary profile and fixtures. The controlled editor page is test-only;
no SVG-Edit distribution or actual user files are needed. The test checks the
real bridge and WebView2 resource handling, not the packaged application or
SVG-Edit integration.
