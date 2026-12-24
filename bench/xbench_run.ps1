# Like-for-like: the same 16 SPEED-Bench prompts through xbench.py against each engine's server.
$root = 'C:\llm\specdec\run3090'
$bench = 'C:\llm\specdec\bench\xbench.py'
$m = 'C:\llm\models\Qwen4-35B-A3B'

function Wait-Ready($url, $proc) {
    for ($i = 0; $i -lt 200; $i++) {
        Start-Sleep 3
        if ($proc.HasExited) { throw "server exited ($($proc.ExitCode))" }
        try { $h = Invoke-RestMethod "$url/health" -TimeoutSec 3; if ($h.status -eq 'ok' -or $h.loaded) { return } } catch {}
    }
    throw 'server not ready'
}

# 1. llama.cpp release + MTP (Q4 head, n=3: the best on code and writing together in the sweep)
$p = Start-Process C:\llm\llama.cpp\llama-server.exe -NoNewWindow -PassThru `
    -RedirectStandardOutput "$root\logs\x_llama.out" -RedirectStandardError "$root\logs\x_llama.err" -ArgumentList @(
    '-m', "`"$m\Qwen4-35B-A3B-Q4_K_M-00001-of-00003.gguf`"", '-md', "`"$m\mtp-Qwen4-35B-A3B-Q4_0.gguf`"",
    '--spec-type', 'draft-mtp', '--spec-draft-n-max', '3', '--spec-draft-p-min', '0',
    '-ngl', '99', '-fa', 'on', '-c', '16384', '--parallel', '1', '--jinja',
    '--threads', '1', '--threads-batch', '1', '--threads-draft', '1', '--threads-batch-draft', '1', '--threads-http', '1',
    '--host', '127.0.0.1', '--port', '9931', '--no-webui')
try { Wait-Ready 'http://127.0.0.1:9931' $p; python $bench --url http://127.0.0.1:9931 --name llama_release_mtp_q4_n3 --root $root }
finally { Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue }
Start-Sleep 30

# 2. Basalt-Ampere, default DFlash 2 drafter
$b = 'C:\llm\basalt\basalt-v0.10.0-ampere.2-windows-x64'
$before = @(Get-Process basalt, python -ErrorAction SilentlyContinue | ForEach-Object Id)
$p = Start-Process "$b\bin\basalt.exe" -WorkingDirectory $b -NoNewWindow -PassThru `
    -RedirectStandardOutput "$root\logs\x_basalt.out" -RedirectStandardError "$root\logs\x_basalt.err" -ArgumentList @(
    'serve', 'C:\llm\models\basalt\Qwen4-35B-A3B-NVFP4.basalt', '--kv', 'int8', '--ple-io', 'direct',
    '--max-context', '32768', '--port', '8080')
try {
    Wait-Ready 'http://127.0.0.1:8080' $p
    $model = (Invoke-RestMethod http://127.0.0.1:8080/v1/models).data[0].id
    python $bench --url http://127.0.0.1:8080 --model $model --name basalt_dflash2 --root $root
}
finally {
    # the server starts its own engine and Python processes: stop the ones that appeared after this start
    Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue
    Get-Process basalt, python -ErrorAction SilentlyContinue | Where-Object { $before -notcontains $_.Id -and $_.Id -ne $PID } |
        Where-Object { $_.Path -like "$b*" } | Stop-Process -Force
}
"XBENCH DONE"
