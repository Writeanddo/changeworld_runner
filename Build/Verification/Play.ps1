param([Parameter(Mandatory=$true)][string]$Route,[int]$Fps=60,[switch]$NoRender,[string]$CheckProfile='VerificationA',[switch]$Realtime)
$projectDir=Join-Path $env:TEMP 'RealmShiftProject581'
$routeFile=Join-Path $projectDir "Build\Verification\$Route.route"
$logDir=Join-Path $projectDir 'Saved\Playtest'
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$userDir=Join-Path $projectDir "Saved\Profiles\$CheckProfile"
$editor='D:\UnrealEngine\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe'
$options=@((Join-Path $projectDir 'RealmShift.uproject'),'/Game/Maps/City','-game','-windowed','-RenderOffscreen','-NoSplash','-Unattended','-NoLiveCoding','-NoSound','-NoVSync','-ddc=InstalledNoZenLocalFallback','-ResX=1280','-ResY=720','-ForceRes','-usefixedtimestep',"-fps=$Fps","-RealmCheck=$routeFile","-UserDir=$userDir","-abslog=$logDir\$Route-$Fps.log",'-NoScreenMessages')
if($NoRender){$options+='-nullrhi'}
if($Realtime){
    $options=@($options|Where-Object {$_ -notin '-usefixedtimestep','-ResX=1280','-ResY=720' -and $_ -notlike '-fps=*'})
    $options+='-ResX=1920','-ResY=1080','-ExecCmds=t.MaxFPS 0'
}
& $editor @options
exit $LASTEXITCODE
