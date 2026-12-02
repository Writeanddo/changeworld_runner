#pragma once
#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "RenderCommandFence.h"
#include "RealmSave.h"
#include "RealmGame.generated.h"

class ARealmWalker;
class URealmEffects;
class URealmOverlay;
class USoundBase;
class UAudioComponent;
class ADirectionalLight;
class ASkyLight;
class AExponentialHeightFog;
enum class ERealmScreen : uint8 { Title, Playing, Pause, Settings, ConfirmNew, Ending };

UCLASS()
class REALMSHIFT_API ARealmGame : public AGameModeBase
{
    GENERATED_BODY()
public:
    ARealmGame();
    virtual void StartPlay() override;
    virtual void Tick(float Dt) override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    ARealmWalker* Walker() const;
    bool Has(FName Fact) const;
    bool Mark(FName Fact, bool Save=true);
    void ApplyWorld(ERealmSide Target,bool Restoring=false);
    void Register(ARealmBatch* Batch);
    void Register(ARealmNode* Node);
    void StartJourney(bool Resume);
    void OpenScreen(ERealmScreen Next);
    bool IsGameplayImeDetached(uint32& Layout) const;
    void Choose(int32 Index);
    void PauseKey();
    void Respawn();
    void Checkpoint(ARealmNode* Node);
    void NewChapter(int32 Index);
    void Save();
    bool Sound(FName Clip,const FVector* Location=nullptr,float Gain=1,float Pitch=1);
    void Say(FString Words,float Seconds=5);
    void Arrive(ARealmNode* Node);
    void EndJourney();
    void Saved(const FString& Slot,int32 User,bool Ok);
    void ReloadOptions();
    void StoreOptions();
    void Stream(int32 Index);
    FString ChapterName() const;
    FString Objective() const;
    FString Hint() const;
    TArray<FString> MenuChoices() const;
    FLinearColor Accent() const;
    double Now() const;
    bool InPlay() const {return Screen==ERealmScreen::Playing && !bWaiting;}
    ERealmScreen Screen=ERealmScreen::Title, SettingsReturn=ERealmScreen::Title;
    ERealmSide Active=ERealmSide::Iron;
    UPROPERTY() TObjectPtr<URealmSave> State;
    UPROPERTY() TObjectPtr<URealmEffects> FX;
    UPROPERTY() TObjectPtr<URealmOverlay> Overlay;
    UPROPERTY() TArray<TObjectPtr<ARealmBatch>> Batches;
    UPROPERTY() TArray<TObjectPtr<ARealmNode>> Nodes;
    TWeakObjectPtr<ARealmNode> BridgeLeadWall;
    UPROPERTY() TMap<FName,TObjectPtr<USoundBase>> Clips;
    UPROPERTY() TObjectPtr<UAudioComponent> Ambience[2];
    UPROPERTY() TObjectPtr<UAudioComponent> Rush;
    UPROPERTY() TObjectPtr<ADirectionalLight> Sun;
    UPROPERTY() TObjectPtr<ASkyLight> Sky;
    UPROPERTY() TObjectPtr<AExponentialHeightFog> Fog;
    bool bWaiting=false,bHasSave=false,bSaving=false,bDirty=false,bSaveFailed=false,bQuitAfterSave=false;
    bool bShakes=true,bSubtitles=true;
    float Sensitivity=1,Volume=.8f;
    int32 Quality=2;
    int32 EntryChapter=0;
    FName EntryPoint;
    FVector SafeLocation=FVector::ZeroVector;
    FRotator SafeView=FRotator::ZeroRotator;
    ERealmSide SafeSide=ERealmSide::Iron;
    bool bHasSafe=false;
    double CaptionUntil=0, EndingStart=0, SlowUntil=0, RetryFlash=0, NextBell=0;
    double LookoutUntil=0;
    FString Caption;
    int32 SaveSlot=-1, PendingSlot=-1;
    int64 LastSerial=0;
private:
    void BeginBridgeFramePacing();
    void EndBridgeFramePacing();
    double FramePaceUntil=-1;
    float PreviousFrameLimit=0;
    void SetGameplayIme(bool Playing);
    void* ImeWindow=nullptr;
    void* PreviousImeContext=nullptr;
    FRenderCommandFence EntryViewFence;
    bool bEntryViewSubmitted=false;
    void ReadSaves();
    void FinishEntry();
    void FlushForExit();
    void ApplyLight();
};
