#include "RealmGame.h"
#include "RealmEffects.h"
#if PLATFORM_WINDOWS
#include "Engine/GameViewportClient.h"
#include "Framework/Application/SlateApplication.h"
#include "GenericPlatform/ITextInputMethodSystem.h"
#include "Widgets/SWindow.h"
#include "Windows/WindowsHWrapper.h"
#include "Windows/AllowWindowsPlatformTypes.h"
#include <imm.h>
#include "Windows/HideWindowsPlatformTypes.h"
#endif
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
#include "PipelineStateCache.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundAttenuation.h"

namespace
{
constexpr float BridgeTransitionFPS=90.f;
const TCHAR* Maps[]={TEXT("NorthBridge"),TEXT("OldStreet"),TEXT("Waterworks"),TEXT("Belltower")};
const TCHAR* Entries[]={TEXT("StreetCorner"),TEXT("StreetMouth"),TEXT("CanalMouth"),TEXT("TowerFoot")};
int BridgeTier(FName Pad)
{
    if(Pad=="IntakePost" || Pad=="Lookout")return 4;
    if(Pad=="BellLanding")return 3;
    if(Pad=="RootFar")return 2;
    if(Pad=="BridgeHead")return 1;
    return 0;
}
void RestoreBridgeAbilities(ARealmGame& Game,int Tier)
{
    if(Tier>0)Game.Mark("Awake",false);
    if(Tier>=1)Game.Mark("SlideWall",false);
    if(Tier>=2)Game.Mark("Grapple",false);
    if(Tier>=3)Game.Mark("PulseReady",false);
}
FString SlotName(int N){return FString::Printf(TEXT("RealmShift_Journey_%d"),N);}
const TCHAR* Voice=TEXT("别信封死令，老北桥底下没塌，那里的风还是热的，钟还在响。");
void SetBridgeNightExposure(ARealmWalker& Walker)
{
    // The gate canopy and the open span have different practical lighting.
    const float OpenSpan = FMath::SmoothStep(650.f, 2200.f, static_cast<float>(Walker.GetActorLocation().X));
    auto& Settings = Walker.Camera->PostProcessSettings;
    Settings.AutoExposureBias = FMath::Lerp(1.02f, 1.76f, OpenSpan);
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
    for (FString Name : {TEXT("Voice"),TEXT("Tail"),TEXT("Bell"),TEXT("Shift"),TEXT("Denied"),TEXT("Metal"),TEXT("Hook"),TEXT("Silk"),TEXT("Pulse"),TEXT("Wave"),TEXT("Vent"),TEXT("Grow"),TEXT("Strike"),TEXT("Hurt"),TEXT("Page"),TEXT("Air"),TEXT("Spider"),TEXT("Hound"),TEXT("Lizard"),TEXT("Lion"),TEXT("IronRain"),TEXT("CloudAir"),TEXT("Slipstream"),TEXT("SkidMetal"),TEXT("SkidStone"),TEXT("ReelIron"),TEXT("ReelSilk"),
        TEXT("StepIron1"),TEXT("StepIron2"),TEXT("StepStone1"),TEXT("StepStone2"),TEXT("StepWood1"),TEXT("StepWood2"),
        TEXT("LandIron"),TEXT("LandStone"),TEXT("WallSlap"),TEXT("VaultHand"),TEXT("JumpKick")})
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
    Rush=NewObject<UAudioComponent>(this);
    Rush->bAutoActivate=false;Rush->RegisterComponent();
    Rush->SetSound(Clips.FindRef("Slipstream"));Rush->SetVolumeMultiplier(.0001f);Rush->Play();
    GetWorld()->SpawnActor<ARealmWeather>();
    Stream(0);ApplyLight(); OpenScreen(ERealmScreen::Title);
}
void ARealmGame::EndPlay(const EEndPlayReason::Type Reason)
{
    EndBridgeFramePacing();SetGameplayIme(false);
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
    if(N->Key=="WestInduction")BridgeLeadWall=N;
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
    if(Resume)
    {
        const int Tier=State->Chapter>=1 ? 4 : BridgeTier(State->Checkpoint);
        // Earlier bridge saves granted the hook at the wall. The last safe pad owns progression.
        if(State->Chapter==0 && Tier<2)State->Facts.Remove(FName("Grapple"));
        RestoreBridgeAbilities(*this,Tier);
        if(State->Chapter>=1) Mark("ReachedOldStreet",false);
    }
    EntryChapter=State->Chapter;EntryPoint=State->Checkpoint; EndingStart=0;SlowUntil=0;Caption.Empty();
    bWaiting=true;bHasSafe=false;bEntryViewSubmitted=false;OpenScreen(ERealmScreen::Playing);
    if (auto* W=Walker()) W->Move()->DisableMovement();
    Stream(EntryChapter);ApplyWorld(State->Side,true);
    for(ARealmNode* N:Nodes) if(IsValid(N)) {if(!Resume && N->Kind==ERealmKind::TreeBridge){N->bGrown=false;N->bGrowing=false;N->TreeProgress=0;N->Apply(true);} N->ResetEncounter();}
}
void ARealmGame::FinishEntry()
{
    auto* W=Walker();if (!W) return;
    if(bHasSafe)
    {
        // The previous game tick placed the camera at the actual checkpoint.
        if(!bEntryViewSubmitted)
        {
            EntryViewFence.BeginFence(FRenderCommandFence::ESyncDepth::Swapchain);
            bEntryViewSubmitted=true;
            return;
        }
        if(!EntryViewFence.IsFenceComplete() || PipelineStateCache::NumActivePrecacheRequests()>0)return;
        BeginBridgeFramePacing();
        W->Move()->SetMovementMode(MOVE_Falling);
        bWaiting=false;
        return;
    }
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
        const FName Replacement=Old=="Lookout"?FName("IntakePost"):Old.StartsWith("RoofMarket")?FName("RoofLanding"):Old.StartsWith("PumpGallery")?FName("PumpClipLanding"):
            Old.StartsWith("IntakeYard")?FName("JammerLanding"):Old.StartsWith("CoolingCourt")?FName("RailExit"):Entry->Key;
        for(ARealmNode* N:Nodes)if(IsValid(N) && N->Kind==ERealmKind::Checkpoint && N->Key==Replacement){Entry=N;break;}
        State->Checkpoint=EntryPoint=Entry->Key;Save();
    }
    if (!Entry) return;
    ApplyWorld(State->Side,true);
    SafeLocation=Entry->GetActorLocation()+Entry->Destination;SafeView=FRotator(0,Entry->Heading,0);SafeSide=Active;bHasSafe=true;
    W->ResetAt(SafeLocation,SafeView);
    W->Move()->DisableMovement();
    if (EntryPoint=="StreetCorner" && !Has("Awake"))
    {
        const FVector Behind=SafeLocation+FVector(1050,80,50);
        Sound("Voice",&Behind);Say(Voice,7.3f);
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
    Mark(Visited,false);
    if(State->Chapter==0)
    {
        const int Tier=BridgeTier(N->Key);
        if(Tier<BridgeTier(State->Checkpoint))return;
        RestoreBridgeAbilities(*this,Tier);
        if(Tier==1)Say(TEXT("按 C 钻闸，松开方向键可刹停。沿左墙跑向金色轮廓时按 Shift。"),4);
        if(Tier==2)Say(TEXT("瞄准吊臂按右键，护手会送你落在台心。"),4);
        if(Tier==3)Say(TEXT("左键击破封路的电网。腾空时命中可借力跃升。"),4);
        if(Tier>0)Sound("Bell",&N->Home,.45f);
    }
    State->Checkpoint=N->Key; State->Side=Active;Save();
}
void ARealmGame::NewChapter(int32 Index)
{
    if (Index<=State->Chapter || Index>3) return;
    if (auto* L=UGameplayStatics::GetStreamingLevel(this,FName(Maps[Index])); !L || !L->IsLevelVisible()) return;
    State->Chapter=Index; State->Checkpoint=Entries[Index];State->Side=Active;Stream(Index);
    RestoreBridgeAbilities(*this,4);
    if(Index==1){Mark("ReachedOldStreet",false);Say(TEXT("越过屋顶，去找谷边的泄压总阀。"),4);}
    else if(Index==2) Say(TEXT("水道一直通到钟楼山门。"),4);
    else Say(TEXT("管道里的尾音来自钟座上方。"),5);
    Save();
}
void ARealmGame::Arrive(ARealmNode* N)
{
    if (N->Kind==ERealmKind::Awakening && Mark("Awake",false))
    {Save();Sound("Bell",&N->Home,.65);if(CaptionUntil<Now())Say(TEXT("护手里映着一座石桥。墙后，望楼还在原来的位置。"),5);}
    if(N->Kind==ERealmKind::Checkpoint && (Walker()->Move()->IsMovingOnGround() || N->Key=="BridgeHead"))Checkpoint(N);
    if (N->Kind==ERealmKind::Threshold && (N->Key!="IntoOldStreet" || Walker()->Move()->IsMovingOnGround())) NewChapter(N->Chapter);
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
    if(InPlay() && Target!=Active)BeginBridgeFramePacing();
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
    auto* W=Walker();if (!W || bWaiting || EndingStart>0) return;
    UE_LOG(LogTemp,Display,TEXT("RealmJourney retry from %s to %s realm %d"),*W->GetActorLocation().ToString(),*SafeLocation.ToString(),int(SafeSide));
    SlowUntil=0; RetryFlash=Now()+.22; W->Move()->Release();
    for(ARealmNode* N:Nodes) if(IsValid(N)) {N->ResetEncounter();N->CustomTimeDilation=1.f;}
    if (bHasSafe)
    {
        ApplyWorld(SafeSide,true);
        for(float Lift : {0.f,2.f,6.f})
        {
            const FVector Candidate=SafeLocation+FVector::UpVector*Lift;
            if(!W->SupportsStanding(Candidate,Active))continue;
            W->ResetAt(Candidate,SafeView);W->Move()->RecordAction("SafeRespawn");Sound("Air");return;
        }
    }
    EntryChapter=State->Chapter;EntryPoint=State->Checkpoint;
    bHasSafe=false;bEntryViewSubmitted=false;bWaiting=true;
    W->Move()->DisableMovement();
    FinishEntry();
    if(bHasSafe)W->Move()->RecordAction("CheckpointRespawn");
}
void ARealmGame::Say(FString Words,float Seconds){Caption=MoveTemp(Words);CaptionUntil=Now()+Seconds;}
bool ARealmGame::Sound(FName Clip,const FVector* Loc,float Gain,float Pitch)
{
    USoundBase* S=Clips.FindRef(Clip);if(!S) return false;
    if (Loc)
    {
        auto* A=UGameplayStatics::SpawnSoundAtLocation(this,S,*Loc,FRotator::ZeroRotator,Volume*Gain,Pitch);
        if(A){A->bAllowSpatialization=true;A->bOverrideAttenuation=true;A->AttenuationOverrides.bAttenuate=true;A->AttenuationOverrides.bSpatialize=true;
            A->AttenuationOverrides.AttenuationShapeExtents=FVector(580);A->AttenuationOverrides.FalloffDistance=4100;A->AdjustAttenuation(A->AttenuationOverrides);}
    }
    else UGameplayStatics::PlaySound2D(this,S,Volume*Gain,Pitch);
    return true;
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
    if(FramePaceUntil>=0 && FPlatformTime::Seconds()>=FramePaceUntil)EndBridgeFramePacing();
    if (!Overlay && UGameplayStatics::GetPlayerController(this,0)) OpenScreen(Screen);
    if (bWaiting) FinishEntry();
#if PLATFORM_WINDOWS
    if(InPlay() && !ImeWindow)SetGameplayIme(true);
#endif
    TickJourneyCheck(*this);
    if(Rush) Rush->SetVolumeMultiplier(InPlay() && Walker() ? Volume*.88f*Walker()->SpeedEffect : 0.f);
    if (!InPlay()) return;
    if (State && State->Chapter==0 && Active==ERealmSide::Iron)
    {
        if (auto* W=Walker()) SetBridgeNightExposure(*W);
    }
    if (EndingStart>0 && Now()-EndingStart>8) {Mark("Ending");OpenScreen(ERealmScreen::Ending);}
    else if (Active==ERealmSide::Cloud && Now()>NextBell && Walker())
    {NextBell=Now()+26;FVector Source=Walker()->GetActorLocation()+FVector(1500,400,600);Sound("Bell",&Source,.28);}
}
void ARealmGame::BeginBridgeFramePacing()
{
    if(!GEngine || !State || State->Chapter!=0 || GetWorld()->WorldType!=EWorldType::Game)return;
    if(FramePaceUntil<0)
    {
        PreviousFrameLimit=GEngine->GetMaxFPS();
        if(PreviousFrameLimit>0 && PreviousFrameLimit<=BridgeTransitionFPS)return;
        GEngine->SetMaxFPS(BridgeTransitionFPS);
    }
    // Leave presentation headroom while the newly visible city rebuilds its render data.
    FramePaceUntil=FPlatformTime::Seconds()+.28;
}
void ARealmGame::EndBridgeFramePacing()
{
    if(FramePaceUntil<0)return;
    if(GEngine && GEngine->GetMaxFPS()==BridgeTransitionFPS)GEngine->SetMaxFPS(PreviousFrameLimit);
    FramePaceUntil=-1;
}
void ARealmGame::SetGameplayIme(bool Playing)
{
#if PLATFORM_WINDOWS
    if(!Playing)
    {
        const HWND Window=static_cast<HWND>(ImeWindow);
        if(Window && ::IsWindow(Window))::ImmAssociateContext(Window,static_cast<HIMC>(PreviousImeContext));
        ImeWindow=PreviousImeContext=nullptr;
        return;
    }
    if(!GEngine || !GEngine->GameViewport || !FSlateApplication::IsInitialized())return;
    const auto Window=GEngine->GameViewport->GetWindow();
    const auto Native=Window ? Window->GetNativeWindow() : nullptr;
    const HWND Hwnd=Native ? static_cast<HWND>(Native->GetOSWindowHandle()) : nullptr;
    if(!Hwnd || Hwnd==ImeWindow)return;
    SetGameplayIme(false);
    // Moving focus off an editable widget deactivates its registered Slate text context.
    auto& Slate=FSlateApplication::Get();
    const HIMC Previous=::ImmGetContext(Hwnd);
    if(Previous)::ImmReleaseContext(Hwnd,Previous);
    Slate.SetAllUserFocusToGameViewport();
    if(auto* Text=Slate.GetTextInputMethodSystem())Text->ApplyDefaults(Native.ToSharedRef());
    ::ImmAssociateContext(Hwnd,nullptr);
    ImeWindow=Hwnd;PreviousImeContext=Previous;
#endif
}
bool ARealmGame::IsGameplayImeDetached(uint32& Layout) const
{
#if PLATFORM_WINDOWS
    const HWND Window=static_cast<HWND>(ImeWindow);
    if(!Window || !::IsWindow(Window))return false;
    Layout=static_cast<uint32>(reinterpret_cast<UPTRINT>(::GetKeyboardLayout(::GetWindowThreadProcessId(Window,nullptr))));
    const HIMC Associated=::ImmGetContext(Window);
    if(Associated)::ImmReleaseContext(Window,Associated);
    return !Associated;
#else
    return false;
#endif
}
void ARealmGame::OpenScreen(ERealmScreen Next)
{
    if(Next!=ERealmScreen::Playing)EndBridgeFramePacing();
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
    if(Playing){FInputModeGameOnly Input;PC->SetInputMode(Input);SetGameplayIme(true);}
    else {SetGameplayIme(false);FInputModeUIOnly Input;Input.SetWidgetToFocus(Overlay->TakeWidget());Input.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);PC->SetInputMode(Input);Overlay->SetKeyboardFocus();}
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
        if(!Has("SlideWall"))return TEXT("越过枫根，接上断口后的青石桥");
        if(!Has("Grapple"))return TEXT("钻过半降闸，沿左墙换界登台");
        if(!Has("PulseReady"))return TEXT("借吊臂和风灯横渡断拱");
        if(!Has("At_IntakePost"))return TEXT("突破焊卫与岩蜥，把手伸向取热井");
        return TEXT("循检修磁轨到望楼，穿过旧街山门");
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
    if (Has("Awake") && !Has("Shifted"))return TEXT("Shift    与石桥共鸣");
    if (State->Chapter==0 && Has("Shifted"))
    {
        const double X=W->GetActorLocation().X;
        if(W->Move()->InSlide) return TEXT("Space    滑铲弹跳");
        if(W->Move()->CustomMovementMode==WallRunning && W->Move()->Target && W->Move()->Target->Key=="WestInduction")
            return TEXT("Shift    接上前方木壁");
        if(!Has("SlideWall") && Active==ERealmSide::Cloud && X>1720 && X<2050)return TEXT("Shift    绕过古枫根");
        if(!Has("SlideWall") && Active==ERealmSide::Iron && X>2300)return TEXT("Shift    接上青石桥");
        if(Has("SlideWall") && X>3120 && X<3840 && Active==ERealmSide::Iron) return TEXT("C / Ctrl    滑过半降闸");
        if(W->Move()->CustomMovementMode==WallRunning) return TEXT("Space    蹬离墙面");
        if(Has("SlideWall") && X>3150 && X<3700 && Active==ERealmSide::Cloud) return TEXT("Shift    寻找检修引桥");
        if(X>7580 && X<8350 && Active==ERealmSide::Iron)return TEXT("Shift    寻找悬钟风灯");
        if(X>14200 && X<14980 && W->Move()->IsMovingOnGround())return TEXT("C / Ctrl    滑过牌坊");
    }
    if (W->NearCounter && Has("PulseReady") && !Has("PulseLearned")) return W->Move()->IsFalling() ? TEXT("鼠标左键    借力跃升") : TEXT("鼠标左键    击破封锁");
    if (W->AimHook && Has("Grapple") && !Has(Active==ERealmSide::Iron ? "MagneticUsed" : "SilkUsed")) return W->AimHook->Kind==ERealmKind::Rail ? TEXT("鼠标右键    挂入磁轨") : TEXT("鼠标右键    抓住锚点");
    if (!Has("Awake"))return TEXT("WASD    移动");
    if(W->Move()->CustomMovementMode==Riding) return TEXT("Shift    在断轨前借风");
    return {};
}
