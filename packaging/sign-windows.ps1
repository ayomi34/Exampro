param(
    [Parameter(Mandatory = $true)]
    [string]$Path
)

$ErrorActionPreference = "Stop"

$certificateBase64 = $env:WINDOWS_CERTIFICATE_BASE64
$certificatePassword = $env:WINDOWS_CERTIFICATE_PASSWORD

if ([string]::IsNullOrWhiteSpace($certificateBase64) -or
    [string]::IsNullOrWhiteSpace($certificatePassword)) {
    # Signing is best-effort until the certificates are configured: a build
    # (including a tagged release) must still produce the executable instead
    # of failing outright.  As soon as both secrets are present, the same
    # build signs automatically.
    $message = "Code-signing secrets are not configured; leaving $Path unsigned. " +
        "Add WINDOWS_CERTIFICATE_BASE64 and WINDOWS_CERTIFICATE_PASSWORD to enable signing."
    Write-Host "::warning::$message"
    Write-Warning $message
    exit 0
}

if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) {
    throw "Cannot sign missing file: $Path"
}

$signtool = Get-ChildItem `
    -Path "${env:ProgramFiles(x86)}\Windows Kits\10\bin" `
    -Filter "signtool.exe" `
    -Recurse `
    -ErrorAction SilentlyContinue |
    Sort-Object FullName -Descending |
    Select-Object -First 1 -ExpandProperty FullName

if (-not $signtool) {
    throw "Windows SDK signtool.exe was not found on the runner."
}

$certificatePath = Join-Path $env:RUNNER_TEMP "exampro-code-signing.pfx"
try {
    [IO.File]::WriteAllBytes(
        $certificatePath,
        [Convert]::FromBase64String($certificateBase64)
    )

    & $signtool sign `
        /fd SHA256 `
        /f $certificatePath `
        /p $certificatePassword `
        /tr "http://timestamp.digicert.com" `
        /td SHA256 `
        /d "ExamPro" `
        $Path
    if ($LASTEXITCODE -ne 0) {
        throw "signtool failed to sign $Path."
    }

    & $signtool verify /pa /all $Path
    if ($LASTEXITCODE -ne 0) {
        throw "signtool could not verify the signature on $Path."
    }

    Write-Host "Signed and verified $Path"
}
finally {
    if (Test-Path -LiteralPath $certificatePath) {
        Remove-Item -LiteralPath $certificatePath -Force
    }
}
