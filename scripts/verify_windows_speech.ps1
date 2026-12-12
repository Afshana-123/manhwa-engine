param([Parameter(Mandatory=$true)][string]$Wave, [Parameter(Mandatory=$true)][string]$OutputJson)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$recognizer = New-Object System.Speech.Recognition.SpeechRecognitionEngine
try {
    $recognizer.LoadGrammar((New-Object System.Speech.Recognition.DictationGrammar))
    $recognizer.SetInputToWaveFile((Resolve-Path -LiteralPath $Wave).Path)
    $results = @()
    while ($true) {
        try { $result = $recognizer.Recognize() }
        catch {
            # SAPI detaches a completed file input on some Windows builds.
            if ($results.Count -gt 0 -and $_.Exception.InnerException -is [System.InvalidOperationException] -and $_.Exception.InnerException.Message.StartsWith('No audio input')) { break }
            throw
        }
        if ($null -eq $result) { break }
        $results += [pscustomobject]@{text=$result.Text; confidence=$result.Confidence}
    }
    if ($results.Count -eq 0) { throw 'No speech recognized' }
    ConvertTo-Json -InputObject $results | Set-Content -LiteralPath $OutputJson -Encoding UTF8
    $results
} finally { $recognizer.Dispose() }
