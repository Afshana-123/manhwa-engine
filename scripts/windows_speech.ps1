param([Parameter(Mandatory=$true)][string]$InputJson)
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Speech
$request = [IO.File]::ReadAllText($InputJson) | ConvertFrom-Json
$synthesizer = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    $synthesizer.SelectVoice($request.voice)
    $synthesizer.Rate = [int]$request.rate
    $synthesizer.SetOutputToWaveFile($request.destination)
    $synthesizer.Speak($request.text)
} finally {
    $synthesizer.Dispose()
}
