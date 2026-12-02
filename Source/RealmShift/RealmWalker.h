#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "RealmScene.h"
#include "RealmWalker.generated.h"

class UCameraComponent;
class UAudioComponent;
class UNiagaraComponent;
class UPointLightComponent;
class USkeletalMeshComponent;
class UAnimSequence;
class UInputAction;
class UInputMappingContext;
struct FInputActionValue;
class ARealmGame;

enum class EFooting : uint8 { Ground, Air, Blocked, Jammed };
enum ERealmMovement : uint8 { Magnetic=1, Silk=2, Riding=3, Mantling=4, Sliding=5, WallRunning=6 };

struct FTraversalAction
{
    FName Name;
    FName Target;
    FVector Velocity=FVector::ZeroVector;
    FName Cue;
    FVector Location=FVector::ZeroVector;
    float PullClock=0;
    uint8 Movement=0;
};

UCLASS()
class REALMSHIFT_API URealmMovement : public UCharacterMovementComponent
{
    GENERATED_BODY()
public:
    virtual void PhysCustom(float Dt,int32 Iterations) override;
    virtual void PhysFalling(float Dt,int32 Iterations) override;
    virtual void CalcVelocity(float Dt,float Friction,bool Fluid,float Braking) override;
    virtual float GetGravityZ() const override;
    virtual FVector NewFallVelocity(const FVector& InitialVelocity,const FVector& Gravity,float Dt) const override;
    virtual float GetMaxSpeed() const override;
    virtual void SetPostLandedPhysics(const FHitResult& Hit) override;
    virtual void UpdateCharacterStateBeforeMovement(float Dt) override;
    virtual void HandleImpact(const FHitResult& Hit,float TimeSlice,const FVector& MoveDelta) override;
    static constexpr float HorizontalLimit=1380.f;
    void LimitHorizontal(float Limit);
    virtual void OnMovementUpdated(float Dt,const FVector& OldLocation,const FVector& OldVelocity) override;
    void StartCoast();
    void StartSlide();
    void EndSlide();
    void SlideJump();
    void SlideContact();
    bool CanStandFromSlide() const;
    bool TryWallRun();
    void WallKick();
    bool SlideHeld=false, SlideQueued=false, InSlide=false;
    FVector SlideDirection=FVector::ForwardVector;
    float SlideEntrySpeed=0;
    bool LowSlide=false, SlideTravelled=false;
    FVector WallNormal=FVector::ZeroVector;
    TWeakObjectPtr<ARealmNode> LastWall;
    double WallLockUntil=-1, WallCoyoteUntil=-1, SlideStart=-1;
    double NextSlideContact=0;
    TWeakObjectPtr<UAudioComponent> SkidVoice;
    static constexpr int32 ActionHistorySize=8;
    FTraversalAction ActionHistory[ActionHistorySize];
    int32 EventSerial=0;
    void RecordAction(FName Name,FName Cue=NAME_None);
    uint8 TraversalMode() const {return InSlide ? uint8(Sliding) : uint8(CustomMovementMode);}
    static constexpr float ShotTime=.036f;
    static constexpr float PullRamp=.048f;
    bool IsPulling() const {return MovementMode==MOVE_Custom && (CustomMovementMode==Magnetic || CustomMovementMode==Silk);}
    void Bite();
    void StopReel();
    void FinishPull();
    bool PullPathClear(ECollisionChannel Channel) const;
    TWeakObjectPtr<UAudioComponent> Reel;
    float PullPeak=0, ReelPitch=.96f;
    bool Latched=false;
    void StartPull(ARealmNode* Point,bool Cloud);
    FVector PullPoint(float Fraction) const;
    float PullArcLength(float From,float To) const;
    void Ride(ARealmNode* Rail,float Distance);
    void Release(bool Impulse=false);
    void AfterShift(bool Land,const FVector& SavedVelocity);
    bool Mantle();
    UPROPERTY() TObjectPtr<ARealmNode> Target;
    float Travel=0, Elapsed=0, Duration=0;
    FVector Origin,Goal,MantleExit;
    FVector WallTangent=FVector::ForwardVector;
    float WallSpeed=0, WallVerticalSpeed=0, WallEntryVertical=0, WallIdleTime=0;
    float PullSpeed=0, PullRange=0, HoverLeft=0;
    static constexpr int32 PullSegments=32;
    float PullDistances[PullSegments+1]{}, PullArc=0, PullEntry=0, PullBrakeTime=0;
    bool VariableJump=false, JumpCut=false, SlideLeap=false, ArrivedByHook=false;
    float TakeoffCarry=0;
    static constexpr float PulseLaunchZ=695.f;
    bool SeekApex=false;
    double CoastUntil=-1;
    bool RailSequence=false, RailMounting=false;
    TWeakObjectPtr<ARealmNode> LandingWind;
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
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual bool CheckStillInWorld() override;
    virtual void OutsideWorldBounds() override;
    virtual void FellOutOfWorld(const UDamageType& DamageType) override;
    bool SupportsStanding(const FVector& At,ERealmSide Side) const;
    ARealmGame* Game() const;
    URealmMovement* Move() const;
    void MoveAlong(const FInputActionValue& Value);
    void Strafe(const FInputActionValue& Value);
    void LookX(const FInputActionValue& Value);
    void LookY(const FInputActionValue& Value);
    void Leap();
    void ReleaseJump();
    void KickOff();
    void SlidePressed();
    void SlideReleased();
    double ShiftBufferedUntil=-1;
    float SlidePose=0, WallLean=0, SpeedEffect=0, PullFov=0;
    virtual void Landed(const FHitResult& Hit) override;
    virtual void OnWalkingOffLedge_Implementation(const FVector& Impact,const FVector& Normal,const FVector& PreviousLocation,float Dt) override;
    virtual void CalcCamera(float DeltaTime,FMinimalViewInfo& View) override;
    double EdgeUntil=-1,BufferedUntil=-1,JumpTime=-10,LandTime=-10;
    void Shift();
    void Pulse();
    void Hook();
    void ConsumeHook();
    double HookBufferedUntil=-1, BiteTime=-10;
    void Use();
    void PauseKey();
    void UpdateAim();
    void Inspect(const FVector& Point);
    void UpdateHand(float Dt);
    void UpdateStride(float Dt,const FVector& Displacement,const FVector& OldVelocity);
    void UpdateHandPose(float Dt);
    void WallContact();
    float LandingCompression() const;
    float LandingDepth=0, StrideDistance=0, BrakeLoad=0, WallContactSide=0;
    bool LeftFoot=false, Striding=false, JumpHeld=false;
    double WallContactTime=-10, HookTime=-10, PulseHitTime=-10;
    FVector HandOffset=FVector::ZeroVector, HandRate=FVector::ZeroVector;
    FVector HandAngles=FVector::ZeroVector, HandAngularRate=FVector::ZeroVector;
    void ShowHands(bool Visible);
    void Resonate();
    ARealmNode* NearestRoute() const;
    FVector InspectionPoint;
    double InspectUntil=0,LastLookInput=-10,GuideUntil=-1,GuideStarted=-10,LastBounce=-10;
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
    EFooting TestSide(ERealmSide TargetSide,FVector* WallCorrection=nullptr) const;
    FVector ShiftViewOffset=FVector::ZeroVector;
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
