Add-Type -AssemblyName System.Speech
$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
$synth.SetOutputToWaveFile("C:\Users\sumed\OneDrive\Documents\IntelliBot\_speech_test.wav")
$synth.Speak("who is the president")
$synth.Dispose()
