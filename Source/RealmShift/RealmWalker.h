#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "RealmScene.h"
#include "RealmWalker.generated.h"

class UCameraComponent;
class UNiagaraComponent;
class UPointLightComponent;
class USkeletalMeshComponent;
class UAnimSequence;
class UInputAction;
class UInputMappingContext;
struct FInputActionValue;
class ARealmGame;

enum class EFooting : uint8 { Ground, Air, Blocked, Jammed };
enum ERealmMovement : uint8 { Magnetic=1, Silk=2, Riding=3, Mantling=4 };

UCLASS()
class REALMSHIFT_API URealmMovement : public UCharacterMovementComponent
{
    GENERATED_BODY()
public:
    virtual void PhysCustom(float Dt,int32 Iterations) override;
    virtual void PhysFalling(float Dt,int32 Iterations) override;
    virtual void CalcVelocity(float Dt,float Friction,bool Fluid,float Braking) override;
    virtual float GetGravityZ() const override;
    virtual float GetMaxSpeed() const override;
    void StartCoast();
    void StartPull(ARealmNode* Point,bool Cloud);
    void Ride(ARealmNode* Rail,float Distance);
    void Release(bool Impulse=false);
    void AfterShift(bool Land,const FVector& SavedVelocity);
    bool Mantle();
    UPROPERTY() TObjectPtr<ARealmNode> Target;
    float Travel=0, Elapsed=0, Duration=0;
    FVector Origin,Goal,MantleExit;
    float PullSpeed=0, PullRange=0, HoverLeft=0;
    bool SeekApex=false;
    double CoastUntil=-1;
    bool RailSequence=false;
};

UCLASS(Blueprintable)
class REALMSHIFT_API ARealmWalker : public ACharacter
{
    GENERATED_BODY()
public:
    ARealmWalker(const FObjectInitializer& Init);
    virtual void SetupPlayerInputComponent(UInputComponent* Input) override;
    virtual void PawnClientRestart() override;
    virtual void BeginPlay() override;
    virtual void Tick(float Dt) override;
    ARealmGame* Game() const;
    URealmMovement* Move() const;
    void MoveAlong(const FInputActionValue& Value);
    void Strafe(const FInputActionValue& Value);
    void LookX(const FInputActionValue& Value);
    void LookY(const FInputActionValue& Value);
    void Leap();
    void KickOff();
    virtual void Landed(const FHitResult& Hit) override;
    virtual void OnWalkingOffLedge_Implementation(const FVector& Impact,const FVector& Normal,const FVector& PreviousLocation,float Dt) override;
    virtual void CalcCamera(float DeltaTime,FMinimalViewInfo& View) override;
    double EdgeUntil=-1,BufferedUntil=-1,JumpTime=-10,LandTime=-10;
    void Shift();
    void Pulse();
    void Hook();
    void Use();
    void PauseKey();
    void UpdateAim();
    void Inspect(const FVector& Point);
    void UpdateHand(float Dt);
    void ShowHands(bool Visible);
    void Resonate();
    ARealmNode* NearestRoute() const;
    FVector InspectionPoint;
    double InspectUntil=0,GuideUntil=-1,GuideStarted=-10,LastBounce=-10;
    FVector GuideGoal=FVector::ZeroVector,ImpulseVelocity=FVector::ZeroVector;
    FName ImpulseSource;
    TWeakObjectPtr<ARealmNode> LaunchSupport;
    FVector TravelHeading=FVector::ZeroVector;
    double TravelTime=-1;
    UPROPERTY() TObjectPtr<UNiagaraComponent> Cord;
    UPROPERTY() TObjectPtr<UNiagaraComponent> Guide;
    UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> CordInk;
    UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> GuideInk;
    UPROPERTY() TObjectPtr<UPointLightComponent> Flash;
    EFooting TestSide(ERealmSide TargetSide) const;
    bool HasSight(const FVector& Point,ERealmSide Realm,AActor* Ignore=nullptr) const;
    void Hurt(ARealmNode* Source,int32 Serial);
    void ResetAt(const FVector& Where,const FRotator& Facing);
    UPROPERTY(VisibleAnywhere,BlueprintReadOnly) TObjectPtr<UCameraComponent> Camera;
    UPROPERTY(VisibleAnywhere,BlueprintReadOnly) TObjectPtr<UStaticMeshComponent> Gauntlet;
    UPROPERTY(VisibleAnywhere,BlueprintReadOnly) TObjectPtr<USkeletalMeshComponent> Cuff;
    UPROPERTY(VisibleAnywhere,BlueprintReadOnly) TObjectPtr<USkeletalMeshComponent> BareHand;
    UPROPERTY(VisibleAnywhere,BlueprintReadOnly) TObjectPtr<USceneComponent> Gem;
    UPROPERTY() TObjectPtr<UAnimSequence> RevealClip;
    UPROPERTY() TObjectPtr<UInputMappingContext> Controls;
    UPROPERTY() TArray<TObjectPtr<UInputAction>> Actions;
    UPROPERTY() TObjectPtr<ARealmNode> AimHook;
    UPROPERTY() TObjectPtr<ARealmNode> AimUse;
    UPROPERTY() TObjectPtr<ARealmNode> NearCounter;
    UPROPERTY() TObjectPtr<ARealmNode> Wind;
    UPROPERTY() TObjectPtr<ARealmNode> Jam;
    UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> GemMaterial;
    EFooting Forecast=EFooting::Ground;
    double LastShift=-10,LastPulse=-10,LastHit=-10,LastDanger=-10,LastSignal=-10,LastReject=-10;
    bool Wounded=false, WarnStrike=false;
    FVector Previous;
    float Stable=0;
    float ReachAmount=0;
    TWeakObjectPtr<ARealmNode> HitSource;
    int32 HitSerial=-1;
};
