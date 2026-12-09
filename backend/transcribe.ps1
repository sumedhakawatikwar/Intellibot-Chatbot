param(
    [Parameter(Mandatory = $true)]
    [string]$WavPath
)

$ErrorActionPreference = "Stop"

Add-Type -AssemblyName System.Speech

$engine = New-Object System.Speech.Recognition.SpeechRecognitionEngine
$engine.LoadGrammar(
    (New-Object System.Speech.Recognition.DictationGrammar)
)
$engine.SetInputToWaveFile($WavPath)
$engine.InitialSilenceTimeout = [TimeSpan]::FromMilliseconds(250)
$engine.BabbleTimeout = [TimeSpan]::FromMilliseconds(400)
$engine.EndSilenceTimeout = [TimeSpan]::FromMilliseconds(500)

try {
    $result = $engine.Recognize()
    if ($null -ne $result -and $result.Text) {
        Write-Output $result.Text
    }
}
finally {
    $engine.Dispose()
}
