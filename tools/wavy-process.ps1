# Shared by the Windows PowerShell 5.1 and PowerShell 7 acceptance scripts.
function Invoke-WavyProcess($run, $name, $exe, [string[]]$arguments) {
    $out = "$run\$name.log"
    $err = "$run\$name.stderr.log"
    Write-Output "$out`n$err"
    # Direct file redirection avoids PowerShell's native stderr error records.
    # All arguments here are switches, values or file paths (no trailing slash).
    $quoted = foreach ($arg in $arguments) {
        if ($arg.Contains('"') -or $arg.EndsWith('\')) { throw "Invalid argument $arg" }
        '"' + $arg + '"'
    }
    $process = Start-Process -FilePath $exe -ArgumentList $quoted -NoNewWindow -Wait -PassThru `
        -RedirectStandardOutput $out -RedirectStandardError $err
    if ($process.ExitCode -ne 0) {
        throw "$name exited with code $($process.ExitCode). See $out and $err"
    }
    if (!(Get-Item -LiteralPath $out).Length) { throw "Empty log $out" }
}
