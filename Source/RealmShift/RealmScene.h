#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "RealmScene.generated.h"

class ARealmGame;
class UNiagaraComponent;
class UMaterialInstanceDynamic;
class ARealmWalker;
class UInstancedStaticMeshComponent;
class UBoxComponent;
class USplineComponent;
class UStaticMeshComponent;
class USkeletalMesh;
class USkeletalMeshComponent;

UENUM(BlueprintType)
enum class ERealmSide : uint8 { Iron, Cloud, Shared };
UENUM(BlueprintType)
enum class ERealmKind : uint8
{
    Checkpoint, Awakening, Evidence, Anchor, Rail, Wind, Valve, TreeBridge,
    Jammer, Spider, Hound, Lizard, Lion, Thorns, Threshold, Echo, Rift, Finale, Guide, Beacon, ThermalWell, RunWall
};
enum class EStrike : uint8 { Idle, Windup, Strike, Recovery, Stunned };

inline bool InRealm(ERealmSide Owner, ERealmSide Active) { return Owner == ERealmSide::Shared || Owner == Active; }
inline ECollisionChannel ProbeFor(ERealmSide Side) { return Side == ERealmSide::Cloud ? ECC_GameTraceChannel4 : ECC_GameTraceChannel3; }
void ConfigureShell(UPrimitiveComponent* Shell, ERealmSide Side, bool Solid, bool VisibleRealm);

UCLASS(Blueprintable)
class REALMSHIFT_API ARealmBatch : public AActor
{
    GENERATED_BODY()
public:
    ARealmBatch();
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TObjectPtr<UInstancedStaticMeshComponent> Pieces;
    UPROPERTY(EditAnywhere, BlueprintReadWrite) ERealmSide Side = ERealmSide::Shared;
    UPROPERTY(EditAnywhere, BlueprintReadWrite) bool Solid = false;
    UPROPERTY(EditAnywhere, BlueprintReadWrite) FName AppearsAfter;
    UPROPERTY(EditAnywhere, BlueprintReadWrite) FName DisappearsAfter;
    bool ShellReady=false, ShellSolid=false;
    void Apply(ARealmGame* Game);
    virtual void BeginPlay() override;
};

UCLASS(Blueprintable)
class REALMSHIFT_API ARealmNode : public AActor
{
    GENERATED_BODY()
public:
    ARealmNode();
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TObjectPtr<UStaticMeshComponent> Body;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TObjectPtr<UStaticMeshComponent> Effect;
    UPROPERTY(EditAnywhere, Category="Threat") TObjectPtr<USkeletalMesh> DetailedThreat;
    UPROPERTY(Transient) TObjectPtr<USkeletalMeshComponent> ThreatRig;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TObjectPtr<UBoxComponent> Shell;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TObjectPtr<USplineComponent> Track;
    UPROPERTY(EditAnywhere, BlueprintReadWrite) ERealmSide Side = ERealmSide::Shared;
    UPROPERTY(EditAnywhere, BlueprintReadWrite) ERealmKind Kind = ERealmKind::Checkpoint;
    UPROPERTY(EditAnywhere, BlueprintReadWrite) FName Key;
    UPROPERTY(EditAnywhere, BlueprintReadWrite) FName Prerequisite;
    UPROPERTY(EditAnywhere, BlueprintReadWrite) FName GuideTarget;
    UPROPERTY(EditAnywhere, BlueprintReadWrite) int32 Chapter = 0;
    UPROPERTY(EditAnywhere, Category="Thermal well", meta=(ClampMin="0",ClampMax="2")) int32 WellOrder = 0;
    UPROPERTY(EditAnywhere, BlueprintReadWrite) FVector Extent = FVector(240,240,240);
    UPROPERTY(EditAnywhere, BlueprintReadWrite) FVector Destination = FVector::ZeroVector;
    UPROPERTY(EditAnywhere, BlueprintReadWrite) FString Label;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(MultiLine=true)) FString Inscription;
    UPROPERTY(EditAnywhere, BlueprintReadWrite) float Heading = 0;
    UPROPERTY(EditAnywhere, BlueprintReadWrite) bool RecoveryOnly = false;

    virtual void BeginPlay() override;
    virtual void Tick(float Dt) override;
    UFUNCTION(BlueprintImplementableEvent) void RealmVisibilityChanged(bool NowVisible);
    UFUNCTION(BlueprintImplementableEvent) void Countered();
    UFUNCTION(BlueprintCallable, Category="Realm|Audio") void EmitCue(FName Clip, float Gain=1.f);
    bool Contains(const FVector& WorldLocation, float Extra=0) const;
    bool Crosses(const FVector& From,const FVector& To) const;
    bool IsThreat() const;
    FBoxSphereBounds VisualBounds() const;
    bool CanStrike() const;
    bool IsHazardousAt(const FVector& Location) const;
    bool IsActive() const;
    void Apply(bool Restore=false);
    void ResetEncounter();
    bool Counter(ARealmWalker* Walker);
    bool IsSpring() const;
    void Use(ARealmWalker* Walker);
    void Advance(float RealDt, float LocalDt);
    float RailDistance(const FVector& Location) const;
    EStrike Attack = EStrike::Idle;
    float Clock = 0;
    int32 AttackIndex = 0;
    bool bEligible = false;
    bool bGrowing = false;
    bool bGrown = false;
    float TreeProgress = 0;
#if !UE_BUILD_SHIPPING
    double LocalElapsed=0, LastTickEnd=0;
#endif
    FVector Home, StrikeDir, BodyOffset, EffectOffset, BaseScale, EffectScale;
    UPROPERTY() TObjectPtr<UMaterialInterface> WarningGlow;
    UPROPERTY() TObjectPtr<UMaterialInterface> SpringGlow;
    UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> WellLight;
    FRotator BaseRotation;
    bool bVisibleRealm = false;
    ARealmGame* Game = nullptr;
    UPROPERTY() TObjectPtr<UNiagaraComponent> Flow;
    UPROPERTY() TObjectPtr<UNiagaraComponent> Leaves;
    UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> FlowInk;
    UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> FieldInk;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
private:
    UPROPERTY(Transient) TArray<TObjectPtr<UNiagaraComponent>> WallOutline;
    UPROPERTY(Transient) TArray<TObjectPtr<UMaterialInstanceDynamic>> WallInk;
    void ShowWallOutline(bool Show);
    void SetPhase(EStrike Next,float Seconds);
    void PoseThreat(float Charge,float Stun);
    void ThreatStep(float RealDt,float LocalDt,ARealmWalker* Walker);
};
