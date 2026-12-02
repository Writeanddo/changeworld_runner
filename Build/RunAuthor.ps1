param([Parameter(Mandatory=$true)][string]$Script)
$projectDir=Join-Path $env:TEMP 'RealmShiftProject581'
$exe='D:\UnrealEngine\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe'
$scriptFile=Join-Path $projectDir "Build\Art\$Script"
& $exe (Join-Path $projectDir 'RealmShift.uproject') -run=pythonscript "-script=$scriptFile" -ddc=InstalledNoZenLocalFallback -nullrhi -unattended -nop4 -nosound -nosplash -stdout -FullStdOutLogOutput -NoLiveCoding
exit $LASTEXITCODE

