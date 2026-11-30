$ErrorActionPreference='Stop'
$dir=Join-Path $PSScriptRoot '..\..\Saved\SourceArt'
New-Item -ItemType Directory -Force -Path $dir | Out-Null
$voice=New-Object -ComObject SAPI.SpVoice
$token=New-Object -ComObject SAPI.SpObjectToken
$token.SetId('HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Speech_OneCore\Voices\Tokens\MSTTS_V110_zhCN_KangkangM')
$voice.Voice=$token
$voice.Rate=-1
$stream=New-Object -ComObject SAPI.SpFileStream
$stream.Format.Type=22
$stream.Open((Join-Path $dir 'Recorded.wav'),3,$false)
$voice.AudioOutputStream=$stream
$null=$voice.Speak('别信封死令，老北桥底下没塌，那里的风还是热的，钟还在响。')
$stream.Close()
