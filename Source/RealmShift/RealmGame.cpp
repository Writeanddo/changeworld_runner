#include "RealmGame.h"
#include "RealmEffects.h"
#include "RealmJourneyCheck.h"
#include "RealmWeather.h"
#include "RealmOverlay.h"
#include "RealmWalker.h"
#include "Camera/CameraComponent.h"
#include "Components/AudioComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/LocalFogVolumeComponent.h"
#include "Engine/LocalFogVolume.h"
#include "Components/CapsuleComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/SkyLight.h"
#include "Engine/PointLight.h"
#include "Components/SkyLightComponent.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/LevelStreaming.h"
#include "EngineUtils.h"
#include "GameFramework/GameUserSettings.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundAttenuation.h"

namespace
{
const TCHAR* Maps[]={TEXT("NorthBridge"),TEXT("OldStreet"),TEXT("Waterworks"),TEXT("Belltower")};
const TCHAR* Entries[]={TEXT("StreetCorner"),TEXT("StreetMouth"),TEXT("CanalMouth"),TEXT("TowerFoot")};
FString SlotName(int N){return FString::Printf(TEXT("RealmShift_Journey_%d"),N);}
const TCHAR* Voice=TEXT("别信封死令，老北桥底下没塌，那里的风还是热的，钟还在响。");
void SetBridgeNightExposure(ARealmWalker& Walker)
{
    // The gate canopy and the open span have different practical lighting.
    const float OpenSpan = FMath::SmoothStep(650.f, 2200.f, static_cast<float>(Walker.GetActorLocation().X));
    auto& Settings = Walker.Camera->PostProcessSettings;
    Settings.AutoExposureBias = FMath::Lerp(1.02f, 1.24f, OpenSpan);
    const float HighlightGain = FMath::Lerp(.38f, .40f, OpenSpan);
    Settings.ColorGainHighlights = FVector4(HighlightGain, HighlightGain, HighlightGain, 1);
}
void ApplyRenderQuality(UGameUserSettings& Settings, int32 Quality)
{
    Settings.SetOverallScalabilityLevel(Quality - 1);
    const int32 LumenTier = Quality == 3 ? 3 : 2;
    Settings.SetGlobalIlluminationQuality(LumenTier);
    Settings.SetReflectionQuality(LumenTier);
    Settings.SetShadowQuality(FMath::Max(2, Quality - 1));
    Settings.SetAntiAliasingQuality(FMath::Max(2, Quality - 1));
    Settings.SetResolutionScaleValueEx(100);
    Settings.ApplyNonResolutionSettings();
}
}
ARealmGame::ARealmGame()
{
    PrimaryActorTick.bCanEverTick=true;PrimaryActorTick.bTickEvenWhenPaused=true;
    DefaultPawnClass=ARealmWalker::StaticClass(); HUDClass=nullptr;
}
ARealmWalker* ARealmGame::Walker() const {return Cast<ARealmWalker>(UGameplayStatics::GetPlayerPawn(this,0));}
double ARealmGame::Now() const {return GetWorld()->GetTimeSeconds();}
bool ARealmGame::Has(FName Flag) const {return State && State->Facts.Contains(Flag);}
bool ARealmGame::Mark(FName Flag,bool Write)
{
    if (!State || Flag.IsNone() || Has(Flag)) return false;
    State->Facts.Add(Flag);
    UE_LOG(LogTemp,Display,TEXT("RealmJourney fact %s"),*Flag.ToString());
    for(ARealmBatch* B:Batches) if(IsValid(B) && (B->AppearsAfter==Flag || B->DisappearsAfter==Flag)) B->Apply(this);
    for(ARealmNode* N:Nodes) if(IsValid(N) && (N->Prerequisite==Flag || N->Kind==ERealmKind::Rift || N->Kind==ERealmKind::Valve || N->Kind==ERealmKind::TreeBridge)) N->Apply();
    const TPair<FName,FName> Twins[]={{"BridgeIron","BridgeCloud"},{"CivicIron","CivicCloud"},{"CanalIron","CanalCloud"},{"CoreIron","CoreCloud"}};
    const FName Pairs[]={"BridgeBoth","CivicBoth","CanalBoth","CoreBoth"};
    for(int I=0;I<4;++I) if((Flag==Twins[I].Key || Flag==Twins[I].Value) && Has(Twins[I].Key) && Has(Twins[I].Value)) Mark(Pairs[I],false);
    if (Write) Save();
    return true;
}
void ARealmGame::ReadSaves()
{
    State=nullptr;
    for (int I=0;I<2;++I)
    {
        const auto Name=SlotName(I);
        if (!UGameplayStatics::DoesSaveGameExist(Name,0)) continue;
        auto* S=Cast<URealmSave>(UGameplayStatics::LoadGameFromSlot(Name,0));
        if (S && S->Version==1 && S->Chapter>=0 && S->Chapter<4 && !S->Checkpoint.IsNone() && (!State || S->Serial>LastSerial))
        {State=S;SaveSlot=I;LastSerial=S->Serial;}
    }
    bHasSave=State!=nullptr;
    if (!State) State=NewObject<URealmSave>(this);
}
void ARealmGame::Save()
{
    bDirty=true;
    if (bSaving || !State) return;
    bDirty=false;bSaving=true;State->Serial=++LastSerial;
    PendingSlot=SaveSlot==0 ? 1 : 0;
    auto* Snapshot=DuplicateObject<URealmSave>(State,this);
    FAsyncSaveGameToSlotDelegate Callback;Callback.BindUObject(this,&ARealmGame::Saved);
    UGameplayStatics::AsyncSaveGameToSlot(Snapshot,SlotName(PendingSlot),0,Callback);
}
void ARealmGame::Saved(const FString&,int32,bool Ok)
{
    bSaving=false;bSaveFailed=!Ok;
    if (Ok) {bHasSave=true;SaveSlot=PendingSlot;}
    if (bDirty) {Save();return;}
    if (bQuitAfterSave) {bQuitAfterSave=false;if(Ok) FPlatformMisc::RequestExit(false);else OpenScreen(ERealmScreen::Pause);}
}
void ARealmGame::FlushForExit()
{
    if (bSaving || bDirty) {bQuitAfterSave=true;if(!bSaving) Save();}
    else if (bSaveFailed) {bQuitAfterSave=true;Save();}
    else FPlatformMisc::RequestExit(false);
}
void ARealmGame::StartPlay()
{
    ReadSaves(); ReloadOptions();
    FX=NewObject<URealmEffects>(this);FX->Load();
    Super::StartPlay();
    for(TActorIterator<ADirectionalLight> It(GetWorld());It;++It) {Sun=*It;break;}
    for(TActorIterator<ASkyLight> It(GetWorld());It;++It) {Sky=*It;break;}
    for(TActorIterator<AExponentialHeightFog> It(GetWorld());It;++It) {Fog=*It;break;}
    for (FString Name : {TEXT("Voice"),TEXT("Tail"),TEXT("Bell"),TEXT("Shift"),TEXT("Denied"),TEXT("Metal"),TEXT("Hook"),TEXT("Silk"),TEXT("Pulse"),TEXT("Wave"),TEXT("Vent"),TEXT("Grow"),TEXT("Strike"),TEXT("Hurt"),TEXT("Page"),TEXT("Air"),TEXT("Spider"),TEXT("Hound"),TEXT("Lizard"),TEXT("Lion"),TEXT("IronRain"),TEXT("CloudAir")})
    {
        FString Path=FString::Printf(TEXT("/Game/City/Audio/%s.%s"),*Name,*Name);
        if (auto* S=LoadObject<USoundBase>(nullptr,*Path)) Clips.Add(FName(Name),S);
    }
    for(int I=0;I<2;++I)
    {
        auto* Component=NewObject<UAudioComponent>(this);
        Component->bAutoActivate=false;Component->RegisterComponent();Component->SetUISound(false);
        Component->SetSound(Clips.FindRef(I==0 ? "IronRain" : "CloudAir"));Component->SetVolumeMultiplier(I==0 ? Volume*.52f : 0.f);
        Component->Play();Ambience[I]=Component;
    }
    GetWorld()->SpawnActor<ARealmWeather>();
    Stream(0);ApplyLight(); OpenScreen(ERealmScreen::Title);
}
void ARealmGame::EndPlay(const EEndPlayReason::Type Reason)
{
    if ((bDirty || bSaving || bSaveFailed) && State)
    {
        State->Serial=++LastSerial;
        const int LastSlot=PendingSlot==0 ? 1 : 0;
        UGameplayStatics::SaveGameToSlot(State,SlotName(LastSlot),0);
    }
    Super::EndPlay(Reason);
}
void ARealmGame::Register(ARealmBatch* B){Batches.AddUnique(B);B->Apply(this);}
void ARealmGame::Register(ARealmNode* N)
{
    Nodes.AddUnique(N);N->Apply(bWaiting || Screen==ERealmScreen::Title || (N->Kind==ERealmKind::TreeBridge && Has("ValveOpen")));
    if (N->IsThreat()) N->ResetEncounter();
}
void ARealmGame::Stream(int32 Index)
{
    Batches.RemoveAll([](const auto& B){return !IsValid(B);});
    Nodes.RemoveAll([](const auto& N){return !IsValid(N);});
    for(int I=0;I<4;++I)
    {
        auto* L=UGameplayStatics::GetStreamingLevel(this,FName(Maps[I])); if (!L) continue;
        const bool Load=I==Index || I==Index+1 || I==Index-1;
        L->SetShouldBeLoaded(Load); L->SetShouldBeVisible(Load);
    }
}
void ARealmGame::StartJourney(bool Resume)
{
    if (Resume && (!bHasSave || Has("Ending"))) return;
    if (!Resume) {State=NewObject<URealmSave>(this);Save();}
    EntryChapter=State->Chapter;EntryPoint=State->Checkpoint; EndingStart=0;SlowUntil=0;Caption.Empty();
    bWaiting=true;bHasSafe=false;OpenScreen(ERealmScreen::Playing);
    if (auto* W=Walker()) W->Move()->DisableMovement();
    Stream(EntryChapter);ApplyWorld(State->Side,true);
    for(ARealmNode* N:Nodes) if(IsValid(N)) {if(!Resume && N->Kind==ERealmKind::TreeBridge){N->bGrown=false;N->bGrowing=false;N->TreeProgress=0;N->Apply(true);} N->ResetEncounter();}
}
void ARealmGame::FinishEntry()
{
    auto* W=Walker();if (!W) return;
    auto* L=UGameplayStatics::GetStreamingLevel(this,FName(Maps[EntryChapter]));
    if (!L || !L->IsLevelVisible()) return;
    ARealmNode* Entry=nullptr;
    for(ARealmNode* N:Nodes) if(IsValid(N) && N->Kind==ERealmKind::Checkpoint && N->Chapter==EntryChapter)
    {
        if (N->Key==EntryPoint){Entry=N;break;}
        if (N->Key==FName(Entries[EntryChapter])) Entry=N;
    }
    if(Entry && Entry->Key!=EntryPoint)
    {
        const FString Old=EntryPoint.ToString();
        const FName Replacement=Old.StartsWith("RoofMarket")?FName("RoofLanding"):Old.StartsWith("PumpGallery")?FName("PumpClipLanding"):
            Old.StartsWith("IntakeYard")?FName("JammerLanding"):Old.StartsWith("CoolingCourt")?FName("RailExit"):Entry->Key;
        for(ARealmNode* N:Nodes)if(IsValid(N) && N->Kind==ERealmKind::Checkpoint && N->Key==Replacement){Entry=N;break;}
        State->Checkpoint=EntryPoint=Entry->Key;Save();
    }
    if (!Entry) return;
    bWaiting=false; ApplyWorld(State->Side,true);
    SafeLocation=Entry->GetActorLocation()+Entry->Destination;SafeView=FRotator(0,Entry->Heading,0);SafeSide=Active;bHasSafe=true;
    W->ResetAt(SafeLocation,SafeView);
    if (EntryPoint=="StreetCorner" && !Has("Awake"))
    {
        const FVector Behind=SafeLocation+FVector(1050,80,50);
        Sound("Voice",&Behind);Say(Voice,9);
    }
    NextBell=Now()+14;
    UE_LOG(LogTemp,Display,TEXT("RealmJourney resumed %s chapter %d"),*Entry->Key.ToString(),EntryChapter+1);
}
void ARealmGame::Checkpoint(ARealmNode* N)
{
    if (State->Checkpoint==N->Key || N->Chapter!=State->Chapter) return;
    // A previously visited landing never overwrites forward campaign progress.
    const FName Visited(*FString::Printf(TEXT("At_%s"),*N->Key.ToString()));
    if (Has(Visited)) return;
    Mark(Visited,false); State->Checkpoint=N->Key; State->Side=Active;Save();
}
void ARealmGame::NewChapter(int32 Index)
{
    if (Index<=State->Chapter || Index>3) return;
    if (auto* L=UGameplayStatics::GetStreamingLevel(this,FName(Maps[Index])); !L || !L->IsLevelVisible()) return;
    State->Chapter=Index; State->Checkpoint=Entries[Index];State->Side=Active;Stream(Index);
    if(Index==1){Mark("Grapple",false);Say(TEXT("吊臂上还有检修锚点。把准星对准发亮的扣环，按右键。"),6);}
    else if(Index==2) Say(TEXT("水道一直通到钟楼山门。"),4);
    else Say(TEXT("管道里的尾音来自钟座上方。"),5);
    Save();
}
void ARealmGame::Arrive(ARealmNode* N)
{
    if (N->Kind==ERealmKind::Awakening && Mark("Awake"))
    {Sound("Bell",&N->Home,.65);if(CaptionUntil<Now())Say(TEXT("护手里映着一座石桥。墙后，望楼还在原来的位置。"),5);}
    if (N->Kind==ERealmKind::Checkpoint && Walker()->Move()->IsMovingOnGround()) Checkpoint(N);
    if (N->Kind==ERealmKind::Threshold) NewChapter(N->Chapter);
    if (N->Kind==ERealmKind::Echo && Mark(N->Key))
    {Say(N->Inscription,7);if(N->Key=="PipeEcho") Sound("Tail",&N->Home);else Sound("Bell",&N->Home,.55);}
}
void ARealmGame::ApplyLight()
{
    const bool Cloud=Active==ERealmSide::Cloud;
    const bool OnBridge=!State || State->Chapter==0;
    if(Sun)
    {
        Sun->SetActorRotation(Cloud ? FRotator(-39,42,0) : FRotator(-32,143,0));
        auto* Light=Cast<UDirectionalLightComponent>(Sun->GetLightComponent());
        Light->SetLightColor(Cloud ? FLinearColor(1,.80,.62) : FLinearColor(.70,.82,1));
        Light->SetIntensity(Cloud ? (OnBridge ? 3.12f : 3.1f) : 2.35f);
    }
    for (TActorIterator<APointLight> It(GetWorld()); It; ++It)
    {
        if (It->ActorHasTag(TEXT("IronPractical"))) It->GetLightComponent()->SetVisibility(!Cloud);
        if (It->ActorHasTag(TEXT("CloudPractical"))) It->GetLightComponent()->SetVisibility(Cloud);
    }
    for(TActorIterator<ALocalFogVolume> It(GetWorld());It;++It)
        if(It->ActorHasTag(TEXT("SpringMist")))It->GetComponent()->SetVisibility(Cloud);
    if (Sky)
    {
        auto* Fill = Sky->GetLightComponent();
        Fill->SetLightColor(Cloud ? FLinearColor(.86f,.87f,1.f) : FLinearColor(.63f,.78f,1.f));
        Fill->SetIntensity(Cloud ? (OnBridge ? 1.03f : 1.10f) : 1.75f);
    }
    if(Fog)
    {
        auto* H=Fog->GetComponent();
        H->SetFogDensity(Cloud ? (OnBridge ? .027f : .015f) : .019f);
        H->SetFogInscatteringColor(Cloud ? (OnBridge ? FLinearColor(.56,.58,.63) : FLinearColor(.50,.40,.34)) : FLinearColor(.13,.165,.21));
        H->SetStartDistance(650);H->SetFogMaxOpacity(.84);
    }
    if(auto* W=Walker())
    {
        auto& PP=W->Camera->PostProcessSettings; PP.bOverride_AutoExposureMethod=true;PP.AutoExposureMethod=AEM_Manual;
        PP.bOverride_AutoExposureApplyPhysicalCameraExposure=true;PP.AutoExposureApplyPhysicalCameraExposure=false;
        const bool NightBridge=!Cloud && OnBridge;
        PP.bOverride_AutoExposureBias=true;PP.AutoExposureBias=Cloud ? 0.f : .65f;
        PP.bOverride_ColorGammaShadows=NightBridge;
        PP.ColorGammaShadows=FVector4(1.32,1.32,1.32,1);
        PP.bOverride_ColorGainHighlights=NightBridge;
        if (NightBridge) SetBridgeNightExposure(*W);
        PP.bOverride_ColorCorrectionHighlightsMin=NightBridge;
        PP.ColorCorrectionHighlightsMin=.10f;
        PP.bOverride_LumenSceneLightingUpdateSpeed=true;
        PP.LumenSceneLightingUpdateSpeed=2.f;
        PP.bOverride_LumenFinalGatherLightingUpdateSpeed=true;
        PP.LumenFinalGatherLightingUpdateSpeed=2.f;
    }
}
void ARealmGame::ApplyWorld(ERealmSide Target,bool Restoring)
{
    Active=Target;
    for(ARealmBatch* B:Batches) if(IsValid(B)) B->Apply(this);
    for(ARealmNode* N:Nodes) if(IsValid(N)) N->Apply(Restoring);
    if(auto* W=Walker())
    {
        auto* C=W->GetCapsuleComponent();
        C->SetCollisionResponseToChannel(ECC_GameTraceChannel1,Target==ERealmSide::Iron ? ECR_Block : ECR_Ignore);
        C->SetCollisionResponseToChannel(ECC_GameTraceChannel2,Target==ERealmSide::Cloud ? ECR_Block : ECR_Ignore);
        if (auto* PC=Cast<APlayerController>(W->GetController());PC && PC->PlayerCameraManager) PC->PlayerCameraManager->SetGameCameraCutThisFrame();
    }
    for(int I=0;I<2;++I) if(Ambience[I]) Ambience[I]->AdjustVolume(.22f,(I==int(Target) ? .52f*Volume : 0.f));
    ApplyLight();
}
void ARealmGame::Respawn()
{
    auto* W=Walker();if (!W || EndingStart>0) return;
    UE_LOG(LogTemp,Display,TEXT("RealmJourney retry from %s to %s realm %d"),*W->GetActorLocation().ToString(),*SafeLocation.ToString(),int(SafeSide));
    SlowUntil=0; RetryFlash=Now()+.22; W->Move()->Release();
    for(ARealmNode* N:Nodes) if(IsValid(N)) {N->ResetEncounter();N->CustomTimeDilation=1.f;}
    ApplyWorld(SafeSide,true);
    if (bHasSafe)
    {
        FCollisionQueryParams Q(SCENE_QUERY_STAT(Retry),false,W);
        FHitResult Floor;
        if (!GetWorld()->OverlapBlockingTestByChannel(SafeLocation,FQuat::Identity,ProbeFor(Active),FCollisionShape::MakeCapsule(33,86),Q)
            && GetWorld()->LineTraceSingleByChannel(Floor,SafeLocation,SafeLocation-FVector(0,0,145),ProbeFor(Active),Q))
        {W->ResetAt(SafeLocation,SafeView);Sound("Air");return;}
    }
    EntryChapter=State->Chapter;EntryPoint=State->Checkpoint;bWaiting=true;FinishEntry();
}
void ARealmGame::Say(FString Words,float Seconds){Caption=MoveTemp(Words);CaptionUntil=Now()+Seconds;}
void ARealmGame::Sound(FName Clip,const FVector* Loc,float Gain)
{
    USoundBase* S=Clips.FindRef(Clip);if(!S) return;
    if (Loc)
    {
        auto* A=UGameplayStatics::SpawnSoundAtLocation(this,S,*Loc,FRotator::ZeroRotator,Volume*Gain);
        if(A){A->bAllowSpatialization=true;A->bOverrideAttenuation=true;A->AttenuationOverrides.bAttenuate=true;A->AttenuationOverrides.bSpatialize=true;
            A->AttenuationOverrides.AttenuationShapeExtents=FVector(580);A->AttenuationOverrides.FalloffDistance=4100;A->AdjustAttenuation(A->AttenuationOverrides);}
    }
    else UGameplayStatics::PlaySound2D(this,S,Volume*Gain);
}
void ARealmGame::EndJourney()
{
    if (EndingStart>0 || !State || State->Chapter!=3) return;
    EndingStart=Now(); Walker()->Move()->StopMovementImmediately();
    for(ARealmNode* N:Nodes)
        if(IsValid(N) && N->Kind==ERealmKind::Rift){Walker()->Inspect(N->Body->GetComponentLocation()+FVector(0,0,125));break;}
    Sound("Voice");Say(FString(TEXT("我朝街口喊道\n"))+Voice,8);
    UE_LOG(LogTemp,Display,TEXT("RealmJourney called into the opening"));
}
void ARealmGame::Tick(float Dt)
{
    Super::Tick(Dt);
    if (!Overlay && UGameplayStatics::GetPlayerController(this,0)) OpenScreen(Screen);
    if (bWaiting) FinishEntry();
    TickJourneyCheck(*this);
    if (!InPlay()) return;
    if (State && State->Chapter==0 && Active==ERealmSide::Iron)
    {
        if (auto* W=Walker()) SetBridgeNightExposure(*W);
    }
    if (EndingStart>0 && Now()-EndingStart>8) {Mark("Ending");OpenScreen(ERealmScreen::Ending);}
    else if (Active==ERealmSide::Cloud && Now()>NextBell && Walker())
    {NextBell=Now()+26;FVector Source=Walker()->GetActorLocation()+FVector(1500,400,600);Sound("Bell",&Source,.28);}
}
void ARealmGame::OpenScreen(ERealmScreen Next)
{
    auto* PC=UGameplayStatics::GetPlayerController(this,0); Screen=Next;
    if(auto* W=Walker())W->ShowHands(Next==ERealmScreen::Playing);
    if (!PC) return;
    if(!Overlay){Overlay=CreateWidget<URealmOverlay>(PC,URealmOverlay::StaticClass());Overlay->Host=this;Overlay->AddToViewport(20);}
    if (Next==ERealmScreen::Title && !bWaiting) {Stream(0);ApplyWorld(ERealmSide::Iron);if(auto* W=Walker()){W->ResetAt(FVector(-250,-122,180),FRotator(3,4,0));W->Move()->DisableMovement();}}
    Overlay->Refresh();
    const bool Playing=Screen==ERealmScreen::Playing;
    Overlay->SetVisibility(Playing ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Visible);
    const bool Paused=Screen==ERealmScreen::Pause || (Screen==ERealmScreen::Settings && SettingsReturn==ERealmScreen::Pause);
    UGameplayStatics::SetGamePaused(this,Paused);
    PC->bShowMouseCursor=!Playing;PC->FlushPressedKeys();
    if(Playing){FInputModeGameOnly Input;PC->SetInputMode(Input);}
    else {FInputModeUIOnly Input;Input.SetWidgetToFocus(Overlay->TakeWidget());Input.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);PC->SetInputMode(Input);Overlay->SetKeyboardFocus();}
}
void ARealmGame::PauseKey()
{
    if(Screen==ERealmScreen::Playing && !bWaiting && EndingStart<=0) OpenScreen(ERealmScreen::Pause);
    else if(Screen==ERealmScreen::Pause) OpenScreen(ERealmScreen::Playing);
    else if(Screen==ERealmScreen::Settings) OpenScreen(SettingsReturn);
    else if(Screen==ERealmScreen::ConfirmNew) OpenScreen(ERealmScreen::Title);
}
TArray<FString> ARealmGame::MenuChoices() const
{
    switch(Screen)
    {
    case ERealmScreen::Title: return {TEXT("开始新游戏"),TEXT("继续巡检"),TEXT("设置"),TEXT("退出游戏")};
    case ERealmScreen::ConfirmNew: return {TEXT("重新开始"),TEXT("保留进度并返回")};
    case ERealmScreen::Pause: {TArray<FString> R={TEXT("返回游戏"),TEXT("从安全落脚点重试"),TEXT("设置"),TEXT("回到标题")};if(bSaveFailed) R.Add(TEXT("重新保存进度"));return R;}
    case ERealmScreen::Settings: return {TEXT("鼠标灵敏度"),TEXT("总音量"),TEXT("对白字幕"),TEXT("画面质量"),TEXT("镜头动效"),TEXT("返回")};
    case ERealmScreen::Ending:return {TEXT("回到标题")};
    default:return {};
    }
}
void ARealmGame::Choose(int I)
{
    if(Screen==ERealmScreen::Title)
    {
        if(I==0){if(bHasSave && !Has("Ending")) OpenScreen(ERealmScreen::ConfirmNew);else StartJourney(false);}
        else if(I==1) StartJourney(true);else if(I==2){SettingsReturn=Screen;OpenScreen(ERealmScreen::Settings);}else if(I==3) FlushForExit();return;
    }
    if(Screen==ERealmScreen::ConfirmNew){if(I==0)StartJourney(false);else OpenScreen(ERealmScreen::Title);return;}
    if(Screen==ERealmScreen::Pause)
    {
        if(I==0) OpenScreen(ERealmScreen::Playing);
        if(I==1){OpenScreen(ERealmScreen::Playing);Respawn();}
        if(I==2){SettingsReturn=Screen;OpenScreen(ERealmScreen::Settings);}
        if(I==3){Save();OpenScreen(ERealmScreen::Title);}
        if(I==4){Save();Overlay->Refresh();}return;
    }
    if(Screen==ERealmScreen::Ending){OpenScreen(ERealmScreen::Title);return;}
    if(Screen!=ERealmScreen::Settings) return;
    if(I==5){OpenScreen(SettingsReturn);return;}
    if(I==0){Sensitivity+=.25;if(Sensitivity>2) Sensitivity=.5;}
    if(I==1){Volume=FMath::RoundToFloat(Volume*5+1)/5;if(Volume>1) Volume=0;}
    if(I==2) bSubtitles=!bSubtitles;
    if(I==3) Quality=Quality%3+1;
    if(I==4) bShakes=!bShakes;
    StoreOptions();ApplyWorld(Active);Overlay->Refresh();
}
void ARealmGame::ReloadOptions()
{
    GConfig->GetFloat(TEXT("RealmShift"),TEXT("Sensitivity"),Sensitivity,GGameUserSettingsIni);
    GConfig->GetFloat(TEXT("RealmShift"),TEXT("Volume"),Volume,GGameUserSettingsIni);
    GConfig->GetBool(TEXT("RealmShift"),TEXT("Subtitles"),bSubtitles,GGameUserSettingsIni);
    GConfig->GetBool(TEXT("RealmShift"),TEXT("Motion"),bShakes,GGameUserSettingsIni);
    GConfig->GetInt(TEXT("RealmShift"),TEXT("Quality"),Quality,GGameUserSettingsIni);
    Quality=FMath::Clamp(Quality,1,3);Sensitivity=FMath::Clamp(Sensitivity,.5f,2.f);Volume=FMath::Clamp(Volume,0.f,1.f);
    if(auto* S=GEngine->GetGameUserSettings()){ApplyRenderQuality(*S, Quality);}
}
void ARealmGame::StoreOptions()
{
    GConfig->SetFloat(TEXT("RealmShift"),TEXT("Sensitivity"),Sensitivity,GGameUserSettingsIni);
    GConfig->SetFloat(TEXT("RealmShift"),TEXT("Volume"),Volume,GGameUserSettingsIni);
    GConfig->SetBool(TEXT("RealmShift"),TEXT("Subtitles"),bSubtitles,GGameUserSettingsIni);
    GConfig->SetBool(TEXT("RealmShift"),TEXT("Motion"),bShakes,GGameUserSettingsIni);
    GConfig->SetInt(TEXT("RealmShift"),TEXT("Quality"),Quality,GGameUserSettingsIni);GConfig->Flush(false,GGameUserSettingsIni);
    if(auto* S=GEngine->GetGameUserSettings()){ApplyRenderQuality(*S, Quality);S->SaveSettings();}
}
FString ARealmGame::ChapterName() const
{
    const TCHAR* Names[]={TEXT("老北桥"),TEXT("沉陷旧街"),TEXT("抽水铁渠"),TEXT("镇脉钟楼")};return Names[State ? State->Chapter : 0];
}
FLinearColor ARealmGame::Accent() const {return Active==ERealmSide::Iron ? FLinearColor(.33,.9,.93) : FLinearColor(.53,.93,.76);}
FString ARealmGame::Objective() const
{
    if (!State || !Has("Awake")) return TEXT("去封锁墙前，听清墙后的声音");
    if(!Has("Shifted")) return TEXT("从墙前找出通往望楼的路");
    if(State->Chapter==0)
    {
        if(Now()<LookoutUntil) return Active==ERealmSide::Iron ? TEXT("观察桥下仍在运转的取热井") : TEXT("观察同一座桥下的热渠");
        return TEXT("越过老北桥，沿灯轨或风带进入沉陷旧街");
    }
    if(State->Chapter==1)
    {
        if(!Has("ValveLock")) return TEXT("穿过旧街，找到谷边的泄压总阀");
        if(!Has("ValveOpen")) return TEXT("拉下总阀的泄压手柄");
        if(!Has("At_BranchLanding")) return TEXT("切入栖云城，踏上新生的巨枝桥");
        return TEXT("循引水渠向上，前往钟楼山门");
    }
    if(State->Chapter==2)
    {
        if(!Has("CanalJammer") && !Has("SpringJammer") && !Has("At_ChainLanding")) return TEXT("接近干扰桩，恢复护手共鸣");
        if(!Has("At_RailExit")) return TEXT("穿越断轨，到山门广场查找钟声源头");
        return TEXT("从山门登上镇脉钟楼");
    }
    if(!Has("At_Terrace"))return TEXT("循钟声盘旋上行，抵达钟楼露台");
    return TEXT("到露台，叫住雨夜街口的自己");
}
FString ARealmGame::Hint() const
{
    auto* W=Walker();if(!W || !InPlay() || EndingStart>0) return {};
    if (W->Jam) return TEXT("左键    冲击干扰源");
    if (W->AimUse)
    {
        ARealmNode* N=W->AimUse;
        if(N->Kind==ERealmKind::Evidence && Has(N->Key))return {};
        if(N->Kind==ERealmKind::Valve && !Has("ValveLock"))return TEXT("左键    震开带电锁芯");
        if(N->Kind==ERealmKind::Finale)return TEXT("E    向街口的自己呼喊");
        return FString(TEXT("E    "))+N->Label;
    }
    if (W->NearCounter && !Has("PulseLearned")) return TEXT("鼠标左键    冲击");
    if (W->AimHook && Has("Grapple") && !Has(Active==ERealmSide::Iron ? "MagneticUsed" : "SilkUsed")) return W->AimHook->Kind==ERealmKind::Rail ? TEXT("鼠标右键    挂入磁轨") : TEXT("鼠标右键    抓住锚点");
    if (Has("Awake") && !Has("Shifted"))return TEXT("Shift    与石桥共鸣");
    if (!Has("Awake"))return TEXT("WASD    移动");
    if(W->Move()->CustomMovementMode==Riding) return TEXT("Shift    在断轨前借风");
    return {};
}
