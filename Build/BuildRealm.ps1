param([ValidateSet('Editor','Development','Shipping','Package')][string]$Target='Editor')
$ErrorActionPreference='Stop'
$rootDir=(Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$aliasDir=Join-Path $env:TEMP 'RealmShiftProject581'
if(!(Test-Path -LiteralPath $aliasDir)){New-Item -ItemType Junction -Path $aliasDir -Target $rootDir | Out-Null}
if((Get-Item -LiteralPath $aliasDir).Target -ne $rootDir){throw "Build alias belongs to a different project: $aliasDir"}
$engineDir=if($env:REALMSHIFT_UE){$env:REALMSHIFT_UE}else{'D:\UnrealEngine\UE_5.8'}
$projectFile=Join-Path $aliasDir 'RealmShift.uproject'
if($Target -eq 'Package'){
    & (Join-Path $engineDir 'Engine\Build\BatchFiles\RunUAT.bat') BuildCookRun "-project=$projectFile" -platform=Win64 -clientconfig=Shipping -build -cook -stage -pak -iostore -package -prereqs -nodebuginfo -archive "-archivedirectory=$aliasDir\Saved\Packages" -unattended -utf8output -nop4
}else{
    $targetName=if($Target -eq 'Editor'){'RealmShiftEditor'}else{'RealmShift'}
    $config=if($Target -eq 'Editor'){'Development'}else{$Target}
    & (Join-Path $engineDir 'Engine\Build\BatchFiles\Build.bat') $targetName Win64 $config "-Project=$projectFile" -WaitMutex -NoHotReloadFromIDE -MaxParallelActions=5
}
exit $LASTEXITCODE
