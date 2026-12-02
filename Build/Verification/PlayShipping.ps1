param(
    [Parameter(Mandatory=$true)][string]$PackageDir,
    [Parameter(Mandatory=$true)][string]$ProfileDir,
    [string[]]$Routes=@('FoundryStreet','FoundryClimb','FoundryCall'),
    [switch]$Realtime,
    [switch]$Captures
)
$ErrorActionPreference='Stop'
$packageRoot=(Resolve-Path -LiteralPath $PackageDir).Path
$bootstrap=Join-Path $packageRoot 'RealmShift.exe'
$binary=Join-Path $packageRoot 'RealmShift\Binaries\Win64\RealmShift-Win64-Shipping.exe'
if(!(Test-Path -LiteralPath $binary -PathType Leaf)){throw "Shipping executable missing at $binary"}
New-Item -ItemType Directory -Path $ProfileDir -Force|Out-Null
$profileRoot=(Resolve-Path -LiteralPath $ProfileDir).Path
$routeRoot=(Resolve-Path -LiteralPath $PSScriptRoot).Path
$priorSearchPath=$env:Path
try {
    $env:Path="$env:SystemRoot\System32;$env:SystemRoot"
    foreach($route in $Routes){
        $routeFile=(Resolve-Path -LiteralPath (Join-Path $routeRoot "$route.route")).Path
        $result=Join-Path $profileRoot "Saved\Playtest\$route-result.txt"
        $arguments=@('-windowed','-RenderOffscreen','-AudioMixerRenderToNull','-NoSplash','-unattended','-NoVSync','-ResX=1920','-ResY=1080','-ForceRes','-usefixedtimestep','-fps=60',("-UserDir=`"$profileRoot`""),("-RealmAcceptance=`"$routeFile`""))
        if($Captures){$arguments+='-RealmFlowCaptures'}
        if($Realtime){
            $arguments=@($arguments | Where-Object {$_ -notin '-usefixedtimestep','-fps=60'})
            $arguments+='-ExecCmds="t.MaxFPS 0"'
        }
        $started=Get-Date
        $process=Start-Process -FilePath $bootstrap -WorkingDirectory $packageRoot -ArgumentList $arguments -WindowStyle Hidden -PassThru
        $modulesChecked=$false
        $child=$null
        while(((Get-Date)-$started).TotalSeconds -lt 240){
            $child=Get-Process -Name 'RealmShift-Win64-Shipping' -ErrorAction SilentlyContinue | Where-Object {$_.Path -eq $binary -and $_.StartTime -ge $started.AddSeconds(-1)}|Select-Object -First 1
            if($child -and !$modulesChecked){
                $modules=@($child.Modules|ForEach-Object FileName)
                if($modules -match 'UnrealEditor|\\UnrealEngine\\UE_'){throw "Installed Unreal module found in the test process"}
                if($modules.Count -gt 25){$modulesChecked=$true}
            }
            if($process.HasExited -and !$child){break}
            Start-Sleep -Milliseconds 350
            $process.Refresh()
        }
        if(!$process.HasExited -or $child){
            if($child -and $child.Path -eq $binary){$child.Kill()}
            if(!$process.HasExited){$process.Kill()}
            throw "Timed out waiting for $route"
        }
        if(!(Test-Path -LiteralPath $result) -or (Get-Item -LiteralPath $result).LastWriteTime -lt $started -or (Get-Content -LiteralPath $result -Tail 1) -ne 'PASS'){
            if(Test-Path -LiteralPath $result){Get-Content -LiteralPath $result -Tail 7}
            throw "$route did not produce a passing result in the isolated profile. Exit code $($process.ExitCode)"
        }
        if(!$modulesChecked){throw "Could not inspect the extracted game's modules during $route"}
        "$route PASS, $([math]::Round(((Get-Date)-$started).TotalSeconds,1)) wall seconds, extracted Shipping executable"
    }
} finally {
    $env:Path=$priorSearchPath
}
