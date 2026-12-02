#include "RealmWalker.h"
#include "Algo/BinarySearch.h"
#include "RealmGame.h"
#include "Camera/CameraComponent.h"
#include "Camera/CameraTypes.h"
#include "RealmEffects.h"
#include "NiagaraComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/BoxComponent.h"
#include "Components/SplineComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Animation/AnimSequence.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "Engine/LocalPlayer.h"
#include "GameFramework/PlayerController.h"
#include "InputAction.h"
#include "InputMappingContext.h"
#include "InputCoreTypes.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Engine/OverlapResult.h"
#include "Components/AudioComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundBase.h"

ARealmWalker::ARealmWalker(const FObjectInitializer& Init)
    : Super(Init.SetDefaultSubobjectClass<URealmMovement>(ACharacter::CharacterMovementComponentName))
{
    PrimaryActorTick.bCanEverTick=true;
    GetCapsuleComponent()->InitCapsuleSize(34,88);
    Camera=CreateDefaultSubobject<UCameraComponent>(TEXT("First Person Camera"));
    Camera->SetupAttachment(GetCapsuleComponent());
    Camera->SetRelativeLocation(FVector(0,0,66));
    Camera->bUsePawnControlRotation=true;
    Camera->FieldOfView=86;
    Gauntlet=CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Survey gauntlet"));
    Gauntlet->SetupAttachment(Camera);
    Gauntlet->SetRelativeLocation(FVector(33,-19,-18));
    Gauntlet->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Gauntlet->SetCastShadow(false);
    Cuff=CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("Resonance cuff"));
    Cuff->SetupAttachment(Gauntlet);
    Cuff->SetRelativeLocation(FVector(-2.30,.08,-.24));
    Cuff->SetRelativeRotation(FRotator(0,-90,0));
    Cuff->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Cuff->SetCastShadow(false);
    BareHand=CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("Bare left hand"));
    BareHand->SetupAttachment(Cuff);
    BareHand->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    BareHand->SetCastShadow(false);
    Gem=CreateDefaultSubobject<USceneComponent>(TEXT("Crystal emitter"));
    Gem->SetupAttachment(Cuff,TEXT("Crystal"));
    Flash=CreateDefaultSubobject<UPointLightComponent>(TEXT("Capacitor flash"));
    Flash->SetupAttachment(Gem);Flash->SetCastShadows(false);Flash->SetAttenuationRadius(540);
    Flash->SetLightColor(FLinearColor(.12,.75,1));Flash->SetIntensity(0);
    auto* M=GetCharacterMovement();
    M->MaxWalkSpeed=760; M->MaxAcceleration=2400; M->BrakingDecelerationWalking=2800; M->GroundFriction=8; M->AirControl=.65f; M->BrakingDecelerationFalling=0; M->FallingLateralFriction=0;
    M->JumpZVelocity=635; M->GravityScale=1; M->MaxStepHeight=45; M->PerchRadiusThreshold=6;
}
ARealmGame* ARealmWalker::Game() const {return GetWorld()->GetAuthGameMode<ARealmGame>();}
URealmMovement* ARealmWalker::Move() const {return CastChecked<URealmMovement>(GetCharacterMovement());}
void ARealmWalker::BeginPlay()
{
    Super::BeginPlay(); Previous=GetActorLocation();
    Gauntlet->SetStaticMesh(nullptr);
    Gauntlet->SetRelativeRotation(FRotator(8,36,31));
    Gauntlet->SetRelativeScale3D(FVector(1.02,1.27,1.16));
    Cuff->SetSkeletalMesh(LoadObject<USkeletalMesh>(nullptr,TEXT("/Game/City/ExternalArt/ResonanceCuff/ResonanceCuff/SkeletalMeshes/ResonanceCuff.ResonanceCuff")));
    BareHand->SetSkeletalMesh(LoadObject<USkeletalMesh>(nullptr,TEXT("/Game/City/ExternalArt/Heroes/BareLeftHand/SkeletalMeshes/BareLeftHand.BareLeftHand")));
    RevealClip=LoadObject<UAnimSequence>(nullptr,TEXT("/Game/City/ExternalArt/ResonanceCuff/ResonanceCuff/SkeletalMeshes/ResonanceCuff_Anim.ResonanceCuff_Anim"));
    Cuff->SetAnimationMode(EAnimationMode::AnimationSingleNode);
    Cuff->SetAnimation(RevealClip);
    ShowHands(Game() && Game()->Screen==ERealmScreen::Playing);
    const int32 CrystalSlot=Cuff->GetMaterialIndex(TEXT("09___Wisteria___iolite_crystal"));
    if (CrystalSlot!=INDEX_NONE)
        if (auto* Mat=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/City/ExternalArt/ResonanceCuff/M_EquippedCrystal.M_EquippedCrystal")))
            GemMaterial=Cuff->CreateDynamicMaterialInstance(CrystalSlot,Mat);
}
void ARealmWalker::PawnClientRestart()
{
    Super::PawnClientRestart();
    if (auto* PC=Cast<APlayerController>(Controller))
        if (auto* Sub=ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(PC->GetLocalPlayer()))
            if (Controls) {Sub->RemoveMappingContext(Controls);Sub->AddMappingContext(Controls,0);}
}
void ARealmWalker::SetupPlayerInputComponent(UInputComponent* Input)
{
    Super::SetupPlayerInputComponent(Input);
    auto* Enhanced=CastChecked<UEnhancedInputComponent>(Input);
    Controls=NewObject<UInputMappingContext>(this);
    auto Action=[this](const TCHAR* Name,FKey Key,EInputActionValueType Type=EInputActionValueType::Boolean)
    {
        auto* A=NewObject<UInputAction>(this,Name); A->ValueType=Type; Controls->MapKey(A,Key); Actions.Add(A);return A;
    };
    auto Axis=[&](const TCHAR* Name,FKey Key,void (ARealmWalker::*Handler)(const FInputActionValue&))
    { Enhanced->BindAction(Action(Name,Key,EInputActionValueType::Axis1D),ETriggerEvent::Triggered,this,Handler); };
    Axis(TEXT("Forward"),EKeys::W,&ARealmWalker::MoveAlong); Axis(TEXT("Back"),EKeys::S,&ARealmWalker::MoveAlong);
    Axis(TEXT("Left"),EKeys::A,&ARealmWalker::Strafe); Axis(TEXT("Right"),EKeys::D,&ARealmWalker::Strafe);
    Axis(TEXT("Yaw"),EKeys::MouseX,&ARealmWalker::LookX); Axis(TEXT("Pitch"),EKeys::MouseY,&ARealmWalker::LookY);
    auto* JumpAction=Action(TEXT("Jump"),EKeys::SpaceBar);
    Enhanced->BindAction(JumpAction,ETriggerEvent::Started,this,&ARealmWalker::Leap);
    Enhanced->BindAction(JumpAction,ETriggerEvent::Completed,this,&ARealmWalker::ReleaseJump);
    Enhanced->BindAction(JumpAction,ETriggerEvent::Canceled,this,&ARealmWalker::ReleaseJump);
    auto* Slide=Action(TEXT("Slide"),EKeys::C);Controls->MapKey(Slide,EKeys::LeftControl);Controls->MapKey(Slide,EKeys::ThumbMouseButton);
    Enhanced->BindAction(Slide,ETriggerEvent::Started,this,&ARealmWalker::SlidePressed);
    Enhanced->BindAction(Slide,ETriggerEvent::Completed,this,&ARealmWalker::SlideReleased);
    Enhanced->BindAction(Slide,ETriggerEvent::Canceled,this,&ARealmWalker::SlideReleased);
    auto* Swap=Action(TEXT("Shift"),EKeys::LeftShift); Controls->MapKey(Swap,EKeys::RightShift);
    Enhanced->BindAction(Swap,ETriggerEvent::Started,this,&ARealmWalker::Shift);
    Enhanced->BindAction(Action(TEXT("Pulse"),EKeys::LeftMouseButton),ETriggerEvent::Started,this,&ARealmWalker::Pulse);
    Enhanced->BindAction(Action(TEXT("Pull"),EKeys::RightMouseButton),ETriggerEvent::Started,this,&ARealmWalker::Hook);
    Enhanced->BindAction(Action(TEXT("Read"),EKeys::E),ETriggerEvent::Started,this,&ARealmWalker::Use);
    Enhanced->BindAction(Action(TEXT("Resonance"),EKeys::Tab),ETriggerEvent::Started,this,&ARealmWalker::Resonate);
    auto* Esc=Action(TEXT("Pause"),EKeys::Escape); Esc->bTriggerWhenPaused=true;
    Enhanced->BindAction(Esc,ETriggerEvent::Started,this,&ARealmWalker::PauseKey);
    if (auto* PC=Cast<APlayerController>(Controller))
        if (auto* Sub=ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(PC->GetLocalPlayer())) Sub->AddMappingContext(Controls,0);
}
// The same first-person axes as the base template, with opposite keys cancelling each other.
void ARealmWalker::MoveAlong(const FInputActionValue& Value)
{
    auto* PC=Cast<APlayerController>(Controller);
    if (!PC || !Game()->InPlay() || Game()->EndingStart>0) return;
    const int32 Dir=int32(PC->IsInputKeyDown(EKeys::W))-int32(PC->IsInputKeyDown(EKeys::S));
    FVector Forward=GetActorForwardVector();
    // The induction marks on the introductory runway lead a straight approach to the first contact band.
    if(Dir>0 && !PC->IsInputKeyDown(EKeys::A) && !PC->IsInputKeyDown(EKeys::D))
    {
        const auto* Wall=Game()->BridgeLeadWall.Get();
        if(Wall && Wall->IsActive() && Move()->IsMovingOnGround())
        {
            const FVector Local=Wall->GetActorTransform().InverseTransformPosition(GetActorLocation());
            const double ToStart=-Wall->Extent.X-Local.X;
            const double Gap=Local.Y*Wall->Destination.Y;
            const FVector Normal=Wall->GetActorRightVector()*Wall->Destination.Y;
            if(ToStart>=-40 && ToStart<840 && Gap>48 && Gap<190 && FVector::DotProduct(Forward,Wall->GetActorForwardVector())>.97 &&
                FVector::DotProduct(Forward,Normal)<.035)
            {
                const double Inward=FMath::Clamp((Gap-48.)/FMath::Max(150.,ToStart),0.,.16);
                Forward=(Forward-Normal*FMath::Max(0.,FVector::DotProduct(Forward,Normal)+Inward)).GetSafeNormal2D();
            }
        }
    }
    AddMovementInput(Forward,Dir*Value.Get<float>());
}
void ARealmWalker::Strafe(const FInputActionValue& Value)
{
    auto* PC=Cast<APlayerController>(Controller);
    if (!PC || !Game()->InPlay() || Game()->EndingStart>0) return;
    const int32 Dir=int32(PC->IsInputKeyDown(EKeys::D))-int32(PC->IsInputKeyDown(EKeys::A));
    AddMovementInput(GetActorRightVector(),Dir*Value.Get<float>());
}
void ARealmWalker::LookX(const FInputActionValue& V){if(FMath::Abs(V.Get<float>())>.1f){InspectUntil=0;LastLookInput=Game()->Now();}if(Game()->InPlay())AddControllerYawInput(V.Get<float>()*.09f*Game()->Sensitivity);}
void ARealmWalker::LookY(const FInputActionValue& V){if(FMath::Abs(V.Get<float>())>.1f){InspectUntil=0;LastLookInput=Game()->Now();}if(Game()->InPlay())AddControllerPitchInput(V.Get<float>()*.09f*Game()->Sensitivity);}
void ARealmWalker::PauseKey(){Game()->PauseKey();}
void ARealmWalker::SlidePressed()
{
    if(!Game()->InPlay() || !Game()->Has("SlideWall"))return;
    Move()->SlideHeld=true;Move()->SlideQueued=Move()->IsFalling();Move()->StartSlide();
}
void ARealmWalker::SlideReleased(){Move()->SlideHeld=false;}
void ARealmWalker::Leap()
{
    if (!Game()->InPlay()) return;
    JumpHeld=true;
    URealmMovement* M=Move();
    if(M->InSlide){M->SlideJump();return;}
    if(M->CustomMovementMode==WallRunning || (M->IsFalling() && Game()->Now()<=M->WallCoyoteUntil)){M->WallKick();return;}
    if (M->MovementMode==MOVE_Custom)
    {
        if (M->CustomMovementMode==Riding) M->Release(true);
        else if (M->CustomMovementMode==Magnetic || M->CustomMovementMode==Silk)
        {
            const float Fraction=M->Travel/M->PullRange;
            if((M->Elapsed>=.065f || Fraction>=.12f) && Fraction<=.90f) M->Release(true);
        }
        return;
    }
    if (M->Mantle()) {BufferedUntil=EdgeUntil=-1;return;}
    if (M->IsMovingOnGround() || Game()->Now()<=EdgeUntil) KickOff();
    else if (M->IsFalling()) BufferedUntil=Game()->Now()+.15;
}
void ARealmWalker::ReleaseJump()
{
    JumpHeld=false;Move()->SlideLeap=false;
    if(Move()->VariableJump)Move()->JumpCut=true;
    StopJumping();
}
void ARealmWalker::KickOff()
{
    auto* M=Move();
    const auto* Support=M->GetMovementBase() ? Cast<ARealmNode>(M->GetMovementBase()->GetOwner()) : nullptr;
    const bool Spring=Support && Support->Kind==ERealmKind::Spider && Support->Attack==EStrike::Stunned;
    const auto* PC=Cast<APlayerController>(Controller);
    M->TakeoffCarry=M->IsMovingOnGround() && PC && PC->IsInputKeyDown(EKeys::W) && !PC->IsInputKeyDown(EKeys::S) ? 990.f : 0.f;
    if(M->TakeoffCarry>0 && M->Velocity.Size2D()<860)
    {
        const float StrafeInput=int(PC->IsInputKeyDown(EKeys::D))-int(PC->IsInputKeyDown(EKeys::A));
        const FVector Intent=(GetActorForwardVector()+GetActorRightVector()*StrafeInput).GetSafeNormal2D();
        const FVector Heading=M->Velocity.GetSafeNormal2D();
        M->Velocity=(FVector::DotProduct(Heading,Intent)>.5 ? Heading : Intent)*860.;
    }
    BufferedUntil=EdgeUntil=-1;
    M->VariableJump=true;M->JumpCut=!JumpHeld;
    M->SetMovementMode(MOVE_Falling);
    M->Velocity.Z=M->JumpZVelocity*(Spring ? 1.24f : 1.f);
    JumpTime=Game()->Now();Game()->Sound("JumpKick",nullptr,.78f);
    M->RecordAction("Jump");
}
void ARealmWalker::OnWalkingOffLedge_Implementation(const FVector& Impact,const FVector& Normal,const FVector& At,float Dt)
{
    Super::OnWalkingOffLedge_Implementation(Impact,Normal,At,Dt);
    EdgeUntil=Game()->Now()+.15;
}
void ARealmWalker::Landed(const FHitResult& Hit)
{
    auto* M=Move();
    const float Impact=FMath::Abs(M->Velocity.Z);
    Super::Landed(Hit);
    if(Game()->InPlay() && (Impact>=85.f || M->ArrivedByHook))
    {
        LandTime=Game()->Now();
        const float Weight=FMath::GetMappedRangeValueClamped(FVector2D(320,990),FVector2D(0,1),Impact);
        LandingDepth=2.6f+1.6f*Weight;
        const bool Heavy=Impact>=550.f;
        const FName Cue=Game()->Active==ERealmSide::Iron ? FName("LandIron") : FName("LandStone");
        const bool Played=Game()->Sound(Cue,nullptr,(Heavy?.78f:.46f)+.15f*Weight,Heavy?.92f:1.06f);
        M->RecordAction(Heavy?"LandHeavy":"LandLight",Played ? Cue : NAME_None);
    }
    M->ArrivedByHook=M->VariableJump=false;M->TakeoffCarry=0;
    M->StartCoast();
}
void ARealmWalker::CalcCamera(float Dt,FMinimalViewInfo& View)
{
    Super::CalcCamera(Dt,View);
    auto* G=Game();if(!G || !G->InPlay() || !G->bShakes)return;
    const float JumpAge=G->Now()-JumpTime, PulseAge=G->Now()-LastPulse;
    if(JumpAge>=0 && JumpAge<.22f) View.Rotation.Pitch+=1.5f*FMath::Sin(PI*FMath::Min(JumpAge/.045f,1.f)*.5f)*FMath::Square(1-FMath::Max(0.f,JumpAge-.045f)/.175f);
    View.Rotation.Roll+=1.2f*SlidePose+WallLean;
    if(Move()->InSlide)
        View.Rotation.Pitch-=1.2f*FMath::Sin(PI*FMath::Clamp(float((G->Now()-Move()->SlideStart)/.08),0.f,1.f));
    if(Move()->CustomMovementMode==Mantling)View.Rotation.Roll+=2.2f*FMath::Sin(PI*FMath::Clamp(Move()->Elapsed/Move()->Duration,0.f,1.f));
    if(PulseAge>=0 && PulseAge<.24f) View.Rotation.Pitch+=.95f*FMath::Sin(PulseAge*44)*FMath::Exp(-PulseAge*13);
    const float BiteAge=G->Now()-BiteTime;
    if(BiteAge>=0.f && BiteAge<.13f)
        View.Rotation.Pitch-=2.2f*FMath::Sin(PI*FMath::Min(BiteAge/.044f,1.f)*.5f)*FMath::Square(1.f-BiteAge/.13f);
    const float Compression=LandingCompression();
    View.Location.Z-=LandingDepth*Compression;
    View.Rotation.Pitch-=1.2f*Compression;
    const float WallAge=G->Now()-WallContactTime;
    View.Rotation.Roll+=WallContactSide*1.8f*FMath::Square(FMath::Clamp(1.f-WallAge/.085f,0.f,1.f));
    const float HitAge=G->Now()-PulseHitTime;
    if(HitAge>=0 && HitAge<.035f)View.Rotation.Pitch+=.75f*FMath::Sin(PI*HitAge/.035f);
}
void ARealmWalker::Use(){if(Game()->InPlay()){UpdateAim();if(AimUse) AimUse->Use(this);}}
bool ARealmWalker::HasSight(const FVector& Point,ERealmSide Realm,AActor* Ignore) const
{
    FCollisionQueryParams Q(SCENE_QUERY_STAT(RealmSight),false,this);
    if (Ignore) Q.AddIgnoredActor(Ignore);
    FHitResult Hit;
    const FVector Eye=Camera->GetComponentLocation();
    return !GetWorld()->LineTraceSingleByChannel(Hit,Eye,Point-(Point-Eye).GetSafeNormal()*3,ProbeFor(Realm),Q);
}
EFooting ARealmWalker::TestSide(ERealmSide Target,FVector* WallCorrection) const
{
    auto* Cap=GetCapsuleComponent();
    const float R=Cap->GetScaledCapsuleRadius(),H=Cap->GetScaledCapsuleHalfHeight();
    auto P=GetActorLocation();
    FCollisionQueryParams Q(SCENE_QUERY_STAT(RealmFooting),false,this);
    if(WallCorrection)*WallCorrection=FVector::ZeroVector;
    const auto Channel=ProbeFor(Target);
    const auto Shape=FCollisionShape::MakeCapsule(R-.7f,H-1.5f);
    TArray<FOverlapResult> Overlaps;
    if(GetWorld()->OverlapMultiByChannel(Overlaps,P,FQuat::Identity,Channel,Shape,Q))
    {
        if(!Move()->IsFalling() || !Game()->Has("SlideWall"))return EFooting::Blocked;
        ARealmNode* Wall=nullptr;
        for(const auto& Overlap:Overlaps)
        {
            if(!Overlap.bBlockingHit)continue;
            auto* Candidate=Cast<ARealmNode>(Overlap.GetActor());
            if(!Candidate || Candidate->Kind!=ERealmKind::RunWall || Candidate->Side!=Target ||
                Candidate->Shell!=Overlap.GetComponent() || (Wall && Wall!=Candidate))return EFooting::Blocked;
            Wall=Candidate;
        }
        if(!Wall)return EFooting::Blocked;
        const FVector Local=Wall->GetActorTransform().InverseTransformPosition(P);
        const FVector Normal=Wall->GetActorRightVector()*Wall->Destination.Y;
        const float Depth=R-Local.Y*Wall->Destination.Y;
        if(Depth<0 || Depth>48 || FMath::Abs(Local.X)>Wall->Extent.X || FMath::Abs(Local.Z)>Wall->Extent.Z ||
            -FVector::DotProduct(GetVelocity().GetSafeNormal2D(),Normal)<.06 ||
            FMath::Abs(FVector::DotProduct(GetVelocity(),Wall->GetActorForwardVector()))<360.)return EFooting::Blocked;
        const FVector Correction=Normal*(Depth+4.f);
        const FVector Safe=P+Correction;
        const auto FullCapsule=FCollisionShape::MakeCapsule(R,H);
        if(GetWorld()->OverlapBlockingTestByChannel(Safe,FQuat::Identity,Channel,FullCapsule,Q))return EFooting::Blocked;
        FHitResult Block;
        Q.AddIgnoredActor(Wall);
        if(GetWorld()->SweepSingleByChannel(Block,P,Safe,FQuat::Identity,Channel,FullCapsule,Q) ||
            GetWorld()->SweepSingleByChannel(Block,P,Safe,FQuat::Identity,ProbeFor(Game()->Active),FullCapsule,Q))return EFooting::Blocked;
        if(WallCorrection)*WallCorrection=Correction;
        return EFooting::Air;
    }
    FHitResult Floor;
    const float Skin=2;
    if (GetWorld()->SweepSingleByChannel(Floor,P+FVector(0,0,Skin),P-FVector(0,0,GetCharacterMovement()->MaxStepHeight+Skin),FQuat::Identity,
        ProbeFor(Target),FCollisionShape::MakeCapsule(R-1,H-Skin),Q) && Move()->IsWalkable(Floor)) return EFooting::Ground;
    return EFooting::Air;
}
void ARealmWalker::Shift()
{
    ARealmGame* G=Game();
    if (!G->InPlay() || G->EndingStart>0 || !G->Has("Awake")) return;
    if(G->Now()-LastShift<.18-UE_SMALL_NUMBER){ShiftBufferedUntil=G->Now()+.15;return;}
    ShiftBufferedUntil=-1;
    UpdateAim();
    const ERealmSide Next=G->Active==ERealmSide::Iron ? ERealmSide::Cloud : ERealmSide::Iron;
    FVector Correction;
    const EFooting Test=TestSide(Next,&Correction);
    if (Jam || Test==EFooting::Blocked)
    { LastReject=G->Now();G->Sound("Denied"); return; }
    FVector Speed=Move()->Velocity;
    const bool WasRail=Move()->CustomMovementMode==Riding || Move()->RailSequence;
    SetBase(static_cast<UPrimitiveComponent*>(nullptr));
    if(Move()->CustomMovementMode==Magnetic || Move()->CustomMovementMode==Silk)
    {
        Move()->Release(false); // AfterShift carries the incoming velocity through this frame.
    }
    const bool FromWall=Move()->CustomMovementMode==WallRunning;
    if(FromWall)Move()->Release();
    Move()->Target=nullptr;
    Move()->LandingWind.Reset();
    if(WasRail)InspectUntil=0;
    if(!Correction.IsNearlyZero())
    {
        Move()->RecordAction("WallOverlap");
        SetActorLocation(GetActorLocation()+Correction);
        ShiftViewOffset=-Correction.GetClampedToMaxSize(14.);
        Move()->RecordAction("WallClearance");
    }
    G->ApplyWorld(Next);
    Move()->AfterShift(Test==EFooting::Ground && Speed.Z<=1,Speed);
    if(FromWall || Move()->IsFalling())Move()->TryWallRun();
    Move()->RailSequence=WasRail;
    LastShift=G->Now();G->SlowUntil=LastShift+.5;
    if (RevealClip)
    {
        // A second shift catches the opening shells in place, including during the return stroke.
        const float Position=Cuff->GetPosition();
        constexpr float Release=9.f/24.f, Open=23.f/24.f, Return=37.f/24.f, Closed=52.f/24.f;
        float Resume=FMath::Clamp(Position,Release,Open);
        if (Position>Return)
            Resume=FMath::GetMappedRangeValueClamped(FVector2D(Return,Closed),FVector2D(Open,Release),Position);
        Cuff->SetPosition(Resume,false);
        Cuff->Play(false);
    }
    for(ARealmNode* N:G->Nodes) if(IsValid(N)) N->CustomTimeDilation=.75;
    G->Mark("Shifted",false);
    const bool ShiftSound=G->Sound("Shift");
    Move()->RecordAction("Shift",ShiftSound ? FName("Shift") : NAME_None);
    UpdateAim();
    if (G->Has("Grapple") && Next==ERealmSide::Iron && (WasRail || Move()->IsFalling()))
        for (ARealmNode* N:G->Nodes)
            if (IsValid(N) && N->Kind==ERealmKind::Rail && N->IsActive() && N->Contains(GetActorLocation())) {Move()->Ride(N,N->RailDistance(GetActorLocation()));break;}
}
void ARealmWalker::UpdateAim()
{
    ARealmGame* G=Game();
    const ARealmNode* PreviousHook=AimHook;
    AimUse=nullptr;AimHook=nullptr;NearCounter=nullptr;Wind=nullptr;Jam=nullptr;WarnStrike=false;
    const FVector P=GetActorLocation(),Eye=Camera->GetComponentLocation(),Look=GetControlRotation().Vector();
    double BestHook=-DBL_MAX,BestUse=.18,Closest=DBL_MAX;
    const double HookRange=G->State->Chapter==0 ? 1650. : 2100.;
    const bool CanHook=G->Has("Grapple"),CanPulse=G->Has("PulseReady");
    const FVector TravelAxis=GetVelocity().GetSafeNormal2D();
    for (ARealmNode* N:G->Nodes)
    {
        if (!IsValid(N)) continue;
        if (!N->IsActive())
        {
            if (N->IsThreat() && N->Attack==EStrike::Windup && FVector::DistSquared(P,N->GetActorLocation())<FMath::Square(480.)) WarnStrike=true;
            continue;
        }
        if (N->Kind==ERealmKind::Jammer && !G->Has(N->Key) && N->Contains(P)) Jam=N;
        if (N->Kind==ERealmKind::Wind && (N->Contains(P) || N->Crosses(Previous,P))) Wind=N;
        FVector Focus=N->GetActorLocation();
        if (N->IsThreat()) Focus=N->VisualBounds().Origin;
        const FVector Delta=Focus-Eye; const double Len=Delta.Size(),Dot=FVector::DotProduct(Look,Delta.GetSafeNormal());
        if (CanPulse && N->CanStrike() && Len<=520 && Len<Closest && Dot>=.60 && HasSight(Focus,G->Active,N))
        {Closest=Len;NearCounter=N;}
        if ((N->Kind==ERealmKind::Evidence || N->Kind==ERealmKind::Valve || N->Kind==ERealmKind::Finale)
            && Len<FMath::Max(double(N->Extent.X),280.) && Dot>BestUse && HasSight(Focus,G->Active,N)) {BestUse=Dot;AimUse=N;}
        if (CanHook && (N->Kind==ERealmKind::Anchor || N->Kind==ERealmKind::Rail) && Len<=HookRange && Dot>.58)
        {
            const double Score=Dot+.065*FVector::DotProduct(TravelAxis,Delta.GetSafeNormal2D())-.07*Len/HookRange+(N==PreviousHook?.012:0.);
            if(Score>BestHook && HasSight(Focus,G->Active,N)){BestHook=Score;AimHook=N;}
        }
    }
    Forecast=Jam ? EFooting::Jammed : TestSide(G->Active==ERealmSide::Iron ? ERealmSide::Cloud : ERealmSide::Iron);
    ConsumeHook();
}
void ARealmWalker::Pulse()
{
    ARealmGame* G=Game();
    if (!G->InPlay() || !G->Has("PulseReady") || G->EndingStart>0 || G->Now()-LastPulse<.6) return;
    UpdateAim();LastPulse=G->Now();
    const bool Iron=G->Active==ERealmSide::Iron;
    const FVector At=Gem->GetComponentLocation()+Camera->GetForwardVector()*42,Dir=Camera->GetForwardVector();
    if(Iron){G->FX->Emit("ArcBurst",At,Dir);G->FX->Emit("MagneticWave",At+Dir*16,Dir);Flash->SetWorldLocation(At+Dir*75);Flash->SetIntensity(4200);}
    else{G->FX->Emit("PressureFront",At+Dir*19,Dir);G->FX->Emit("AirSpiral",At+Dir*15,Dir);G->FX->Emit("CurrentLeaf",At,Dir);}
    G->Sound(Iron ? "Pulse" : "Wave");
    const FVector Eye=Camera->GetComponentLocation(), Forward=Camera->GetForwardVector();
    bool Hit=false;ARealmNode* Spring=nullptr;FVector Contact=FVector::ZeroVector;
    for (ARealmNode* N:G->Nodes) if (IsValid(N) && N->IsActive() && N->CanStrike())
    {
        FVector Target=N->GetActorLocation();
        if(N->IsSpring())
        {
            const FBox Bounds=N->VisualBounds().GetBox();
            FVector Surface, Normal;
            float HitTime=0;
            if (Bounds.IsInside(Eye))
                Target=Eye+Forward;
            else if (FMath::LineExtentBoxIntersection(Bounds,Eye,Eye+Forward*520.,FVector::ZeroVector,Surface,Normal,HitTime))
                Target=Surface;
            else
            {
                const double Along=FMath::Clamp(FVector::DotProduct(Bounds.GetCenter()-Eye,Forward),1.,520.);
                Target=Bounds.GetClosestPointTo(Eye+Forward*Along);
            }
        }
        const FVector D=Target-Eye;
        const double Range=N->IsThreat()?520.:300.;
        const double MinDot=N->IsThreat()?.60:.819152;
        if (D.SizeSquared()<=FMath::Square(Range) && FVector::DotProduct(D.GetSafeNormal(),Forward)>=MinDot && HasSight(Target,G->Active,N))
        {
            if(!N->Counter(this))continue;
            Hit=true;if(N->IsSpring()){Spring=N;Contact=Target;}
        }
    }
    if(Spring)
    {
        G->FX->Emit("Contact",Contact,-Dir);
        G->FX->Emit(Iron ? "MagneticWave" : "PressureFront",Contact-Dir*8,-Dir);
        if(Move()->IsMovingOnGround()) Move()->RecordAction("GroundCounter");
    }
    if(Spring && Move()->IsFalling())
    {
        auto* M=Move();
        const FVector Aim=Forward.GetSafeNormal2D().IsNearlyZero() ? GetActorForwardVector() : Forward.GetSafeNormal2D();
        const FVector Heading=(G->Now()-TravelTime<.18 && FVector::DotProduct(TravelHeading,Aim)<.70) ? TravelHeading : Aim;
        if(Spring->Kind==ERealmKind::Spider)
        {
            if(LaunchSupport.IsValid())GetCapsuleComponent()->IgnoreActorWhenMoving(LaunchSupport.Get(),false);
            LaunchSupport=Spring;GetCapsuleComponent()->IgnoreActorWhenMoving(Spring,true);
        }
        M->Release();SetBase(static_cast<UPrimitiveComponent*>(nullptr));
        M->SeekApex=false;M->HoverLeft=0;M->Travel=M->Elapsed=0;
        M->VariableJump=false;M->Velocity=Heading*1150.;M->Velocity.Z=URealmMovement::PulseLaunchZ;
        M->RecordAction("PulseBounce");
        EdgeUntil=G->Now()+.15;BufferedUntil=-1;LastShift=FMath::Min(LastShift,G->Now()-.18);
        LastBounce=JumpTime=G->Now();ImpulseVelocity=M->Velocity;ImpulseSource=Spring->Key;
    }
    if (Hit) {PulseHitTime=G->Now();G->Mark("PulseLearned");G->Sound("Strike",nullptr,.54f);}
}
void ARealmWalker::Hook()
{
    ARealmGame* G=Game();
    if (!G->InPlay() || !G->Has("Grapple") || G->EndingStart>0) return;
    HookBufferedUntil=G->Now()+.14;
    UpdateAim();
}
void ARealmWalker::ConsumeHook()
{
    auto* G=Game();
    if(HookBufferedUntil<0 || !G->InPlay())return;
    if(G->Now()>HookBufferedUntil || G->EndingStart>0){HookBufferedUntil=-1;return;}
    if(!AimHook)return;
    HookBufferedUntil=-1;
    auto* M=Move();
    if(M->MovementMode==MOVE_Custom && M->Target==AimHook)return;
    if(M->IsPulling())M->Release();
    const bool Iron=G->Active==ERealmSide::Iron;
    if(AimHook->Kind==ERealmKind::Rail)
    {
        M->Ride(AimHook,AimHook->RailDistance(GetActorLocation()));
        G->FX->Emit("Contact",AimHook->Home,FVector::UpVector);
    }
    else M->StartPull(AimHook,!Iron);
    G->Mark(Iron ? "MagneticUsed" : "SilkUsed",false);
    const FName Cue=Iron ? FName("Hook") : FName("Silk");
    if(G->Sound(Cue))M->RecordAction("CordFired",Cue);
}
void ARealmWalker::Hurt(ARealmNode* Source,int32 Serial)
{
    auto* G=Game();
    if (!G->InPlay() || !Source->IsActive() || !Source->bEligible || G->EndingStart>0 || (HitSource.Get()==Source && HitSerial==Serial)) return;
    LastDanger=G->Now();
    if (LastDanger-LastHit<.7) return;
    if (Wounded) {G->Respawn();return;}
    Wounded=true;LastHit=LastDanger;HitSource=Source;HitSerial=Serial;G->Sound("Hurt");
}
void ARealmWalker::ResetAt(const FVector& P,const FRotator& R)
{
    if(LaunchSupport.IsValid())GetCapsuleComponent()->IgnoreActorWhenMoving(LaunchSupport.Get(),false);
    LaunchSupport.Reset();TravelTime=-1;ShiftBufferedUntil=HookBufferedUntil=-1;BiteTime=-10;
    Move()->EndSlide();Move()->LandingWind.Reset();Move()->SlideHeld=Move()->SlideQueued=false;
    ShiftViewOffset=FVector::ZeroVector;
    GetCapsuleComponent()->SetCapsuleHalfHeight(88);Camera->SetRelativeLocation(FVector(0,0,66));
    SlidePose=WallLean=SpeedEffect=PullFov=0;
    Move()->Release();Move()->LastWall.Reset();Move()->WallLockUntil=Move()->WallCoyoteUntil=-1;
    Move()->StopMovementImmediately(); SetBase(static_cast<UPrimitiveComponent*>(nullptr));
    SetActorLocationAndRotation(P,FRotator(0,R.Yaw,0),false,nullptr,ETeleportType::TeleportPhysics);
    if (Controller) Controller->SetControlRotation(R);
    Move()->SetMovementMode(MOVE_Falling); Previous=P;Stable=0;Wounded=false;LastShift=LastHit=LastDanger=-10;
    HitSource.Reset();HitSerial=-1;InspectUntil=0;EdgeUntil=BufferedUntil=Move()->CoastUntil=-1;
    GuideUntil=-1;GuideStarted=LastBounce=-10;URealmEffects::Clear(Cord);URealmEffects::Clear(Guide);Flash->SetIntensity(0);
    JumpTime=LandTime=LastPulse=-10;Move()->SeekApex=false;Move()->HoverLeft=0;Camera->SetFieldOfView(86);
    Move()->VariableJump=Move()->JumpCut=Move()->ArrivedByHook=JumpHeld=Striding=LeftFoot=false;
    WallContactTime=HookTime=PulseHitTime=-10;StrideDistance=BrakeLoad=LandingDepth=ReachAmount=0;
    HandOffset=HandRate=HandAngles=HandAngularRate=FVector::ZeroVector;
    Cuff->Stop();Cuff->SetPosition(0,false);
}
void ARealmWalker::Tick(float Dt)
{
    Super::Tick(Dt);
    ARealmGame* G=Game(); if (!G || !G->InPlay()) return;
    const FVector P=GetActorLocation();
    if(GetVelocity().Size2D()>250){TravelHeading=GetVelocity().GetSafeNormal2D();TravelTime=G->Now();}
    if(LaunchSupport.IsValid() && (GetVelocity().Z<=0 || P.Z-GetCapsuleComponent()->GetScaledCapsuleHalfHeight()>LaunchSupport->Shell->Bounds.GetBox().Max.Z+2))
    {GetCapsuleComponent()->IgnoreActorWhenMoving(LaunchSupport.Get(),false);LaunchSupport.Reset();}
    UpdateAim();
    if (GemMaterial)
    {
        const FLinearColor Heart=G->Active==ERealmSide::Iron ? FLinearColor(.38,.14,.70) : FLinearColor(.61,.27,.81);
        GemMaterial->SetVectorParameterValue("Tint",Heart);
        GemMaterial->SetScalarParameterValue("State",Forecast==EFooting::Ground ? 0 : Forecast==EFooting::Air ? 1 : 2);
        GemMaterial->SetScalarParameterValue("Interference",Jam ? 1 : 0);
        GemMaterial->SetScalarParameterValue("Awake",G->Has("Awake") ? 1 : .43f);
    }
    if(ShiftBufferedUntil>=0 && ShiftBufferedUntil>=LastShift+.18-UE_SMALL_NUMBER && G->Now()-LastShift>=.18-UE_SMALL_NUMBER) Shift();
    if(Move()->IsMovingOnGround() && G->Now()<=BufferedUntil)
    {
        if(Move()->InSlide) Move()->SlideJump(); else KickOff();
    }
    const float Fast=FMath::GetMappedRangeValueClamped(FVector2D(820,1350),FVector2D(0,1),GetVelocity().Size2D());
    SpeedEffect=FMath::Lerp(SpeedEffect,Fast,1.f-FMath::Exp(-Dt*(Fast>SpeedEffect ? 9.f : 5.f)));
    const bool Pulling=Move()->IsPulling();
    const float RopeFov=Pulling ? 10.f*FMath::Clamp(Move()->PullSpeed/FMath::Max(1.f,Move()->PullPeak),0.f,1.f) : 0.f;
    PullFov=FMath::Lerp(PullFov,RopeFov,1.f-FMath::Exp(-Dt*(Pulling?27.f:17.f)));
    Camera->SetFieldOfView(86.f+FMath::Max(8.f*SpeedEffect,PullFov));
    const float Lower=88.f-GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight();
    SlidePose=FMath::FInterpConstantTo(SlidePose,FMath::Clamp(Lower/34.f,0.f,1.f),Dt,12.5f);
    ShiftViewOffset=FMath::VInterpConstantTo(ShiftViewOffset,FVector::ZeroVector,Dt,260.f);
    Camera->SetRelativeLocation(FVector(0,0,66.f+Lower-68.f*SlidePose)+GetActorQuat().UnrotateVector(ShiftViewOffset));
    const bool OnWall=Move()->CustomMovementMode==WallRunning;
    const float Roll=OnWall ? 4.5f*FMath::Sign(FVector::DotProduct(Move()->WallNormal,GetActorRightVector())) : 0.f;
    WallLean=FMath::Lerp(WallLean,Roll,1.f-FMath::Exp(-Dt*11.f));
    UpdateHandPose(Dt);
    UpdateHand(Dt);
    if (G->EndingStart>0) return;
    if ((Forecast==EFooting::Air || WarnStrike || Jam) && G->Has("Awake") && G->Now()-LastSignal>(WarnStrike ? .55 : 3.8))
    {LastSignal=G->Now();G->Sound(Jam || WarnStrike ? "Denied" : "Air",Jam ? &Jam->Home : nullptr,.24);}
    bool Danger=false;
    for (ARealmNode* N:G->Nodes) if (IsValid(N) && N->IsActive())
    {
        if ((N->Kind==ERealmKind::Awakening || N->Kind==ERealmKind::Checkpoint || N->Kind==ERealmKind::Threshold || N->Kind==ERealmKind::Echo) && (N->Contains(P) || N->Crosses(Previous,P)))
            G->Arrive(N);
        if (N->IsHazardousAt(P)) Danger=true;
        if (G->Has("Grapple") && Move()->RailSequence && Move()->IsFalling() && N->Kind==ERealmKind::Rail && G->Active==ERealmSide::Iron && (N->Contains(P)||N->Crosses(Previous,P)))
        {Move()->Ride(N,N->RailDistance(P));}
    }
    if (Danger) LastDanger=G->Now();
    if (Wounded && G->Now()-LastDanger>=4) Wounded=false;
    const auto& Floor=Move()->CurrentFloor;
    bool Safe=Move()->IsMovingOnGround() && !Danger && !Wounded && !Jam && Cast<ARealmBatch>(Floor.HitResult.GetActor())!=nullptr;
    const FVector StandPos=P+FVector::UpVector*(88.f-GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight());
    Safe=Safe && SupportsStanding(StandPos,G->Active);
    Stable=Safe ? Stable+Dt : 0;
    if (Stable>=.4f) {G->SafeLocation=StandPos;G->SafeView=GetControlRotation();G->SafeSide=G->Active;G->bHasSafe=true;}
    if (P.Z<(G->bHasSafe ? G->SafeLocation.Z : 0)-950 || P.Z<-1900)
    {
        Move()->RecordAction("FallThreshold");
        G->Respawn();
        return;
    }
    Previous=P;
}
bool ARealmWalker::SupportsStanding(const FVector& At,ERealmSide Side) const
{
    const auto Channel=ProbeFor(Side);
    FCollisionQueryParams Q(SCENE_QUERY_STAT(RetryFooting),false,this);
    if(GetWorld()->OverlapBlockingTestByChannel(At,FQuat::Identity,Channel,FCollisionShape::MakeCapsule(33,86),Q))return false;
    FHitResult Center;
    if(!GetWorld()->LineTraceSingleByChannel(Center,At,At-FVector(0,0,112),Channel,Q) || !Move()->IsWalkable(Center))return false;
    for(const FVector Offset : {FVector(43,0,0),FVector(-43,0,0),FVector(0,43,0),FVector(0,-43,0)})
    {
        const FVector Start=At+Offset;
        FHitResult Edge;
        if(!GetWorld()->LineTraceSingleByChannel(Edge,Start,Start-FVector(0,0,156),Channel,Q) || !Move()->IsWalkable(Edge))return false;
        // Measure the edge against the supporting plane so the downhill foot can reach a steep roof.
        const double PlaneZ=Center.ImpactPoint.Z-FVector::DotProduct(Center.ImpactNormal,Offset)/Center.ImpactNormal.Z;
        if(FMath::Abs(Edge.ImpactPoint.Z-PlaneZ)>32.)return false;
    }
    return true;
}
void ARealmWalker::EndPlay(const EEndPlayReason::Type Reason)
{
    Move()->StopReel();
    Super::EndPlay(Reason);
}
bool ARealmWalker::CheckStillInWorld()
{
    const bool Collidable=GetActorEnableCollision();
    const bool Inside=Super::CheckStillInWorld();
    // The engine disables collision after notifying OutsideWorldBounds, including after a successful return.
    if(!Inside && Collidable && !IsActorBeingDestroyed() && !GetActorEnableCollision())SetActorEnableCollision(true);
    return Inside;
}
void ARealmWalker::OutsideWorldBounds()
{
    if(auto* G=Game();G && G->State){G->Respawn();return;}
    Move()->StopMovementImmediately();
    SetActorLocation(FVector::ZeroVector,false,nullptr,ETeleportType::TeleportPhysics);
    Previous=FVector::ZeroVector;
}
void ARealmWalker::FellOutOfWorld(const UDamageType& DamageType)
{
    OutsideWorldBounds();
}
void ARealmWalker::Inspect(const FVector& Point)
{
    InspectionPoint=Point;InspectUntil=Game()->Now()+.55;
}
void ARealmWalker::UpdateHand(float Dt)
{
    auto* G=Game();const double Now=G->Now();
    const bool Reaching=Move()->MovementMode==MOVE_Custom || Now-LastShift<.30 || Now-LastPulse<.23;
    ReachAmount=FMath::FInterpTo(ReachAmount,Reaching?1.f:0.f,Dt,Reaching?16.f:7.f);
    BareHand->SetMorphTarget(TEXT("Reach"),ReachAmount);
    if(Controller && Now<InspectUntil)
        Controller->SetControlRotation(FMath::RInterpTo(GetControlRotation(),(InspectionPoint-Camera->GetComponentLocation()).Rotation(),Dt,9));
    const bool Iron=G->Active==ERealmSide::Iron;
    if(Flash->Intensity>0)Flash->SetIntensity(Iron ? 4200*FMath::Clamp(1.f-float((Now-LastPulse)/.12),0.f,1.f) : 0.f);
    auto* Target=Move()->Target.Get();const FVector A=Gem->GetComponentLocation();
    if(IsValid(Target) && (Move()->CustomMovementMode==Magnetic || Move()->CustomMovementMode==Silk || Move()->CustomMovementMode==Riding))
    {
        FVector B=Move()->CustomMovementMode==Riding ? GetActorLocation()+GetActorForwardVector()*105-FVector(0,0,85) : Target->GetActorLocation();
        if(Move()->IsPulling())B=FMath::Lerp(A,B,FMath::Min(1.f,Move()->Elapsed/URealmMovement::ShotTime));
        G->FX->Filament(Cord,CordInk,A,B,Iron ? FLinearColor(.11,.82,1) : FLinearColor(.31,1,.69),Iron?4.5f:13.f,Iron?1.f:2.f);
    }
    else URealmEffects::Clear(Cord);
    if(Now<GuideUntil)G->FX->Filament(Guide,GuideInk,A,GuideGoal,Iron ? FLinearColor(.15,.89,1) : FLinearColor(1,.64,.22),9.f,3.f);
    else URealmEffects::Clear(Guide);
}
void ARealmWalker::ShowHands(bool Visible)
{
    Gauntlet->SetVisibility(Visible,true);Gem->SetVisibility(Visible);
    if(!Visible){URealmEffects::Clear(Cord);URealmEffects::Clear(Guide);Flash->SetIntensity(0);GuideUntil=-1;}
}
ARealmNode* ARealmWalker::NearestRoute() const
{
    auto* G=Game();if(!G || !G->State)return nullptr;
    const FVector P=GetActorLocation();ARealmNode* Best=nullptr;double Dist=DBL_MAX;
    for(ARealmNode* N:G->Nodes)
    {
        if(!IsValid(N) || N->Kind!=ERealmKind::Guide || N->Chapter!=G->State->Chapter)continue;
        const FVector A=N->Home,B=A+N->Destination;
        const FVector Q=FMath::ClosestPointOnSegment(P,A,B);
        const double Cost=FVector::DistSquared(P,Q)+(FVector::DistSquared2D(Q,B)<FMath::Square(135.)?90000.:0.);
        if(Cost<Dist){Dist=Cost;Best=N;}
    }
    return Best;
}
void ARealmWalker::Resonate()
{
    auto* G=Game();if(!G || !G->InPlay() || G->EndingStart>0)return;
    GuideStarted=G->Now();GuideUntil=GuideStarted+2;
    if(auto* N=NearestRoute())
    {
        GuideGoal=N->Home+N->Destination+FVector(0,0,32);
        FName Key=N->GuideTarget;
        if(Key=="CraneClip" && G->Active==ERealmSide::Cloud)Key="WindBranch";
        if(Key=="HighLantern" && G->Active==ERealmSide::Iron)Key="UpperCrane";
        if(Key=="CanalJammer" && G->Active==ERealmSide::Cloud)Key="SpringJammer";
        for(ARealmNode* Dest:G->Nodes)if(IsValid(Dest) && Dest->Key==Key)
        {
            if(Dest->Kind==ERealmKind::Valve && G->Has("ValveOpen"))break;
            if((Dest->Kind==ERealmKind::Jammer || Dest->Kind==ERealmKind::Awakening) && G->Has(Dest->Key))break;
            GuideGoal=Dest->IsSpring()?Dest->Body->GetComponentLocation()+FVector(0,0,66):Dest->Home;
            break;
        }
    }
    else GuideGoal=FVector(80300,1050,8520);
    if(Jam)GuideGoal=Jam->Home;
    if(!G->Has("ValveOpen") && G->State->Chapter==1)
        for(ARealmNode* N:G->Nodes)if(IsValid(N) && N->Kind==ERealmKind::Valve && FVector::DistSquared(N->Home,GetActorLocation())<FMath::Square(1200.)){GuideGoal=N->Home;break;}
    G->Sound("Bell",nullptr,.27f);
}
void URealmMovement::AfterShift(bool Land,const FVector& Speed)
{
    const bool StayGrounded=Land && IsMovingOnGround();
    CurrentFloor.Clear();bForceNextFloorCheck=true;
    SetMovementMode(StayGrounded ? MOVE_Walking : MOVE_Falling);
    if(StayGrounded)
    {
        FindFloor(UpdatedComponent->GetComponentLocation(),CurrentFloor,false);
        SetBaseFromFloor(CurrentFloor);
    }
    Velocity=Speed;
}
void URealmMovement::Release(bool Impulse)
{
    const FVector Old=Velocity;
    const uint8 Mode=CustomMovementMode;
    const bool WasRail=Mode==Riding;EndSlide();SlideLeap=false;TakeoffCarry=0;
    if(Mode==WallRunning){LastWall=Target;WallLockUntil=GetWorld()->GetTimeSeconds()+.35;WallCoyoteUntil=GetWorld()->GetTimeSeconds()+.22;}
    if(Mode==Magnetic || Mode==Silk)
    {
        StopReel();
        if(Impulse)
        {
            auto* W=CastChecked<ARealmWalker>(CharacterOwner);
            const FVector Forward=W->GetControlRotation().Vector().GetSafeNormal2D();
            const FVector Chord=(Goal-Origin).GetSafeNormal2D();
            Velocity=(.75*Chord+.25*Forward).GetSafeNormal2D()*1240.;Velocity.Z=520.;
            SeekApex=Mode==Silk && W->Game()->State->Chapter>0;
            W->JumpTime=W->Game()->Now();
            const bool Played=W->Game()->Sound("JumpKick",nullptr,.80f);
            RecordAction(Mode==Magnetic ? "MagneticRelease" : "SilkRelease",Played?FName("JumpKick"):NAME_None);
        }
        else
        {
            Velocity=FVector::ZeroVector;
            RecordAction(ArrivedByHook ? "ArrivalArrest" : "PullInterrupted");
        }
    }
    else if(Impulse && WasRail)Velocity.Z=FMath::Max(Old.Z,380.);
    const FVector Exit=Velocity;
    Target=nullptr;RailSequence=false;SetMovementMode(MOVE_Falling);
    Velocity=Exit;LimitHorizontal(HorizontalLimit);
}
void URealmMovement::StartPull(ARealmNode* Point,bool Cloud)
{
    EndSlide();WallCoyoteUntil=-1;Target=Point;RailSequence=false;Travel=Elapsed=HoverLeft=0;SeekApex=false;
    ArrivedByHook=VariableJump=SlideLeap=false;TakeoffCarry=0;
    // Author the path at standing height. The live capsule can still be rising out of a slide.
    const float CrouchOffset=88.f-CharacterOwner->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
    Origin=UpdatedComponent->GetComponentLocation()+FVector::UpVector*CrouchOffset;
    Goal=Point->GetActorLocation()+Point->Destination;
    auto* W=CastChecked<ARealmWalker>(CharacterOwner);
    const auto Channel=ProbeFor(W->Game()->Active);
    const FVector Foot=Goal-FVector::UpVector*88.f;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(HookLanding),false,W);
    FHitResult Floor;
    if(GetWorld()->LineTraceSingleByChannel(Floor,Foot+FVector::UpVector*55.f,Foot-FVector::UpVector*55.f,Channel,Query) && IsWalkable(Floor))
    {
        Goal.Z=Floor.ImpactPoint.Z+88.5;
        // A crossing balcony can sit above the authored lip. Seat the rounded feet on its highest support.
        FHitResult Seat;
        const auto StandingBody=FCollisionShape::MakeCapsule(W->GetCapsuleComponent()->GetScaledCapsuleRadius(),88.f);
        if(GetWorld()->SweepSingleByChannel(Seat,Goal+FVector::UpVector*36.f,Goal-FVector::UpVector*6.f,FQuat::Identity,Channel,StandingBody,Query) &&
            !Seat.bStartPenetrating && IsWalkable(Seat))
            Goal.Z=FMath::Max(Goal.Z,Seat.Location.Z+.5);
    }
    const float Chord=FVector::Distance(Origin,Goal);
    const float DefaultArc=Cloud ? FMath::Clamp(.089f*Chord,115.f,155.f) : FMath::Clamp(.08f*Chord,95.f,140.f);
    PullArc=FMath::Min(DefaultArc,.4f*Chord);
    if(!PullPathClear(Channel))
    {
        // Isolate the first clear height, then leave room for the skin of the rounded capsule.
        const float Base=PullArc;
        float Blocked=Base;
        for(float Test=Base+36.f;Test<=Base+900.f;Test+=36.f)
        {
            PullArc=Test;
            if(!PullPathClear(Channel)){Blocked=Test;continue;}
            float Clear=Test;
            for(int32 I=0;I<6;++I)
            {
                PullArc=(Blocked+Clear)*.5f;
                if(PullPathClear(Channel))Clear=PullArc;else Blocked=PullArc;
            }
            PullArc=Clear+20.f;
            if(!PullPathClear(Channel))PullArc=Clear;
            break;
        }
        if(PullArc==Blocked)PullArc=Base; // A solid ceiling or wall still blocks the real swept move.
    }
    for(int32 I=1;I<=PullSegments;++I)
        PullDistances[I]=PullDistances[I-1]+PullArcLength(float(I-1)/PullSegments,float(I)/PullSegments);
    PullRange=FMath::Max(.01f,PullDistances[PullSegments]);
    // A very short catch keeps the physical shot, ramp and brake beats by lowering cruise speed.
    // Cruise takes .89 R/V and the shortest monotone brake takes 1.5 * .11 R/V.
    // Limit the peak before integrating, so a minimum-length catch never overshoots the pad.
    PullPeak=FMath::Min(Cloud?2150.f:2350.f,(.89f+1.5f*.11f)*PullRange/(.30f-ShotTime));
    PullEntry=FMath::Clamp(float(Velocity.Size2D()),FMath::Min(480.f,PullPeak),PullPeak);
    const float RampDistance=.5f*(PullEntry+PullPeak)*PullRamp;
    PullBrakeTime=ShotTime+PullRamp+(.89f*PullRange-RampDistance)/PullPeak;
    const float BrakeDistance=.11f*PullRange;
    const float Brake=FMath::Clamp(.095f,1.5f*BrakeDistance/PullPeak,2.5f*BrakeDistance/PullPeak);
    Duration=FMath::Max(.30f,PullBrakeTime+Brake);
    PullSpeed=0;Latched=false;ReelPitch=.96f;Velocity=FVector::ZeroVector;
    SetBase(static_cast<UPrimitiveComponent*>(nullptr));SetMovementMode(MOVE_Custom,Cloud ? Silk : Magnetic);
    W->HookTime=W->Game()->Now();
    RecordAction("PullStart");
}
bool URealmMovement::PullPathClear(ECollisionChannel Channel) const
{
    const auto* Cap=CharacterOwner->GetCapsuleComponent();
    const auto Body=FCollisionShape::MakeCapsule(Cap->GetScaledCapsuleRadius(),88.f);
    FCollisionQueryParams Q(SCENE_QUERY_STAT(HookPath),false,CharacterOwner);
    FVector From=Origin;
    for(int32 I=1;I<=PullSegments;++I)
    {
        const FVector To=PullPoint(float(I)/PullSegments);
        if(GetWorld()->SweepTestByChannel(From,To,FQuat::Identity,Channel,Body,Q))return false;
        From=To;
    }
    return true;
}
void URealmMovement::Bite()
{
    Latched=true;
    auto* W=CastChecked<ARealmWalker>(CharacterOwner);auto* G=W->Game();
    W->BiteTime=G->Now();
    const bool Iron=CustomMovementMode==Magnetic;
    const FVector Pin=Target->GetActorLocation(),Normal=(Origin-Pin).GetSafeNormal();
    G->FX->Emit(Iron?"ArcBurst":"PressureFront",Pin,Normal);
    G->FX->Emit(Iron?"Contact":"CurrentLeaf",Pin,Normal);
    const FName Cue=Iron?FName("ReelIron"):FName("ReelSilk");
    if(auto* Sound=G->Clips.FindRef(Cue).Get())
        Reel=UGameplayStatics::SpawnSound2D(W,Sound,.70f*G->Volume,ReelPitch);
    RecordAction("PullBite",Reel.IsValid()?Cue:NAME_None);
}
void URealmMovement::StopReel()
{
    if(auto* Voice=Reel.Get())Voice->FadeOut(.035f,0.f);
    Reel.Reset();Latched=false;
}
void URealmMovement::FinishPull()
{
    auto* W=CastChecked<ARealmWalker>(CharacterOwner);auto* G=W->Game();
    StopReel();PullSpeed=0;Velocity=FVector::ZeroVector;
    FFindFloorResult Floor;
    FindFloor(UpdatedComponent->GetComponentLocation(),Floor,false);
    if(Floor.IsWalkableFloor() && Floor.FloorDist<=4.f)
    {
        SetMovementMode(MOVE_Walking);FindFloor(UpdatedComponent->GetComponentLocation(),CurrentFloor,false);
        SetBaseFromFloor(CurrentFloor);bForceNextFloorCheck=true;
        W->LandTime=G->Now();W->LandingDepth=3.6f;W->Striding=false;W->StrideDistance=0;
        const FName Cue=G->Active==ERealmSide::Iron?FName("LandIron"):FName("LandStone");
        const bool Played=G->Sound(Cue,nullptr,.83f,.96f);
        RecordAction("ArrivalArrest",Played?Cue:NAME_None);
        ArrivedByHook=false;
    }
    else
    {
        SetMovementMode(MOVE_Falling);RecordAction("ArrivalArrest");
        ArrivedByHook=true;
    }
    Target=nullptr;
}
FVector URealmMovement::PullPoint(float T) const
{
    return FMath::Lerp(Origin,Goal,T)+FVector::UpVector*(4.f*PullArc*T*(1.f-T));
}
float URealmMovement::PullArcLength(float From,float To) const
{
    const FVector Chord=Goal-Origin;
    const auto TangentLength=[&](float T)
    {return FMath::Sqrt(Chord.SizeSquared2D()+FMath::Square(Chord.Z+4.*PullArc*(1.-2.*T)));};
    return (To-From)*(TangentLength(From)+4.*TangentLength(.5f*(From+To))+TangentLength(To))/6.;
}
void URealmMovement::Ride(ARealmNode* Rail,float Distance)
{
    EndSlide();SlideLeap=false;WallCoyoteUntil=-1;RailSequence=true;RailMounting=CastChecked<ARealmWalker>(CharacterOwner)->Game()->State->Chapter==0;Target=Rail;Travel=Distance;Elapsed=0;SetMovementMode(MOVE_Custom,Riding);
}
bool URealmMovement::Mantle()
{
    const bool LeavingWall=MovementMode==MOVE_Custom && CustomMovementMode==WallRunning;
    if(!IsMovingOnGround() && !IsFalling() && !LeavingWall)return false;
    auto* W=CastChecked<ARealmWalker>(CharacterOwner);const FVector P=W->GetActorLocation(),F=W->GetActorForwardVector();
    if(!W->Game()->Has("SlideWall") || InSlide || SlideHeld) return false;
    if(IsFalling() && W->Wind && W->Wind->Destination.Z>3000)return false;
    const bool ForwardInput=FVector::DotProduct(Acceleration.GetSafeNormal2D(),F)>.55;
    const bool AirLunge=(IsFalling() || LeavingWall) && FVector::DotProduct(Velocity,F)>700;
    if(!ForwardInput && !AirLunge)return false;
    FHitResult Wall,Top; FCollisionQueryParams Q(SCENE_QUERY_STAT(Mantle),false,W); auto Channel=ProbeFor(W->Game()->Active);
    const bool WallExit=LeavingWall || (LastWall.IsValid() && GetWorld()->GetTimeSeconds()<WallLockUntil);
    const double Reach=WallExit ? 52. : FMath::Clamp(Velocity.Size2D()*.105+34.,86.,255.);
    bool Found=false;
    const double LowerProbe=WallExit ? -double(W->GetCapsuleComponent()->GetScaledCapsuleHalfHeight())+4. : -55.;
    for(double EyeHeight : {LowerProbe,-32.,-18.,24.})
    {
        const FVector Start=P+FVector(0,0,EyeHeight);
        if(GetWorld()->LineTraceSingleByChannel(Wall,Start,Start+F*Reach,Channel,Q) && FMath::Abs(Wall.ImpactNormal.Z)<.35)
        {Found=true;break;}
    }
    if(!Found || (Wall.GetActor() && Wall.GetActor()->ActorHasTag("LaneGuard")))return false;
    const FVector Probe=Wall.ImpactPoint+F*50+FVector(0,0,125);
    if (!GetWorld()->LineTraceSingleByChannel(Top,Probe,Probe-FVector(0,0,184),Channel,Q) || !IsWalkable(Top)) return false;
    const double LedgeHeight=Top.ImpactPoint.Z-(P.Z-W->GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
    if(LedgeHeight>98. || LedgeHeight<5.)return false;
    if(IsMovingOnGround() && CurrentFloor.IsWalkableFloor())
    {
        const FVector Normal=CurrentFloor.HitResult.ImpactNormal;
        const double StepAboveSlope=FVector::DotProduct(Top.ImpactPoint-CurrentFloor.HitResult.ImpactPoint,Normal)/Normal.Z;
        if(StepAboveSlope<=MaxStepHeight)return false;
    }
    const double ExitSpeed=FMath::Clamp(Velocity.Size2D(),900.,1180.);
    const float VaultTime=WallExit ? .18f : .16f;
    const double Span=ExitSpeed*VaultTime;
    const FVector End=P+F*Span+FVector(0,0,Top.ImpactPoint.Z+90-P.Z);
    if(WallExit && End.Z-P.Z>650.*VaultTime*.88)return false;
    FHitResult Landing;
    if(!GetWorld()->LineTraceSingleByChannel(Landing,End,End-FVector(0,0,104),Channel,Q) || !IsWalkable(Landing))return false;
    if (GetWorld()->OverlapBlockingTestByChannel(End,FQuat::Identity,Channel,FCollisionShape::MakeCapsule(34,87),Q)) return false;
    Target=nullptr;Origin=P;Goal=End;Elapsed=0;Duration=VaultTime;
    MantleExit=F*ExitSpeed;SetMovementMode(MOVE_Custom,Mantling);
    W->Game()->Sound("VaultHand",nullptr,.64f);RecordAction("VaultPlant");return true;
}
void URealmMovement::PhysFalling(float Dt,int32 Iter)
{
    auto* W=Cast<ARealmWalker>(CharacterOwner);
    if(TryWallRun()){StartNewPhysics(Dt,Iter);return;}
    if(VariableJump && Velocity.Z<=0)
    {
        // Take up the last few centimetres of apex hang as the runner extends for contact.
        if(!W->Wind && !SlideLeap)Velocity.Z-=62.f;
        VariableJump=false;
    }
    if(SeekApex && Velocity.Z<=85)
    {
        SeekApex=false;HoverLeft=.35f;
    }
    if (W && W->Wind && W->Wind->IsActive())
    {
        const float Lift=W->Wind->Destination.Z>0 ? W->Wind->Destination.Z : 2100;
        const bool Plume=Lift>3000;
        // Fade the jet at the velocity that will coast to its crest under the character's actual gravity.
        const float Headroom=FMath::Max(0.,W->Wind->Home.Z+W->Wind->Extent.Z-24.-UpdatedComponent->GetComponentLocation().Z);
        const float Cap=Plume ? FMath::Min(910.f,FMath::Sqrt(2.f*FMath::Abs(GetGravityZ())*Headroom)) : 480.f;
        const float JetAcceleration=Lift+FMath::Abs(GetGravityZ())-1323.f;
        if(Velocity.Z<Cap)Velocity.Z=FMath::Min(double(Cap),Velocity.Z+JetAcceleration*Dt);
        const FVector Forward=W->Wind->GetActorForwardVector();
        if(Plume && W->Game()->State->Chapter==0)
        {
            LandingWind=W->Wind;
            FVector Jet=Forward.RotateAngleAxis(W->Wind->Heading,FVector::UpVector)*690.;
            const FVector At=UpdatedComponent->GetComponentLocation();
            const double LastMetre=FMath::Max(0.,At.X-(W->Wind->Home.X+W->Wind->Extent.X-85.));
            const double CrestLine=W->Wind->Home.Y+W->Wind->Extent.Y-66.-2.4*LastMetre;
            Jet.Y=FMath::Clamp((CrestLine-UpdatedComponent->GetComponentLocation().Y)*3.8,-450.,Jet.Y);
            const FVector Horizontal=FMath::VInterpTo(FVector(Velocity.X,Velocity.Y,0),Jet,Dt,4.8f);
            Velocity.X=Horizontal.X;Velocity.Y=Horizontal.Y;
        }
        else if (RailSequence && FVector::DotProduct(Velocity,Forward)<1320) Velocity+=Forward*(530*Dt);
    }
    if(!W->Wind && LandingWind.IsValid())
    {
        const FVector Offset=LandingWind->Home+LandingWind->Destination-UpdatedComponent->GetComponentLocation();
        FVector Desired=FVector(Offset.X,Offset.Y,0).GetClampedToMaxSize(270.)*2.5;
        const FVector Input=Acceleration.GetSafeNormal2D();
        if(Input.X>.35)Desired.X=FMath::Max(Desired.X,Velocity.X);
        if(FMath::Abs(Input.Y)>.5)Desired.Y=Velocity.Y;
        const FVector Adjusted=FMath::VInterpTo(FVector(Velocity.X,Velocity.Y,0),Desired,Dt,9.f);
        Velocity.X=Adjusted.X;Velocity.Y=Adjusted.Y;
    }
    LimitHorizontal(HorizontalLimit);
    Super::PhysFalling(Dt,Iter);
    HoverLeft=FMath::Max(0.f,HoverLeft-Dt);
}
float URealmMovement::GetGravityZ() const
{
    const float Base=Super::GetGravityZ();
    if(!IsFalling())return Base*1.35f;
    if(HoverLeft>0)return Base*.189f;
    if(SlideLeap)return Base*1.18f;
    if(Velocity.Z<=40.f)return Base*2.55f;
    return Base*(VariableJump && JumpCut ? 2.85f : 1.88f);
}
FVector URealmMovement::NewFallVelocity(const FVector& InitialVelocity,const FVector& Gravity,float Dt) const
{
    FVector Next=Super::NewFallVelocity(InitialVelocity,Gravity,Dt);
    Next.Z=FMath::Max(Next.Z,-1650.);
    return Next;
}
float URealmMovement::GetMaxSpeed() const
{
    const float Normal=Super::GetMaxSpeed();
    return IsFalling() ? FMath::Min(HorizontalLimit,FMath::Max(Normal,float(Velocity.Size2D()))) : Normal;
}
void URealmMovement::LimitHorizontal(float Limit)
{
    const FVector Horizontal=Velocity.GetClampedToMaxSize2D(Limit);
    Velocity.X=Horizontal.X;Velocity.Y=Horizontal.Y;
}
void URealmMovement::OnMovementUpdated(float Dt,const FVector& OldLocation,const FVector& OldVelocity)
{
    Super::OnMovementUpdated(Dt,OldLocation,OldVelocity);
    if(CustomMovementMode!=Riding && CustomMovementMode!=Magnetic && CustomMovementMode!=Silk)LimitHorizontal(HorizontalLimit);
    if(auto* W=Cast<ARealmWalker>(CharacterOwner))
        W->UpdateStride(Dt,UpdatedComponent->GetComponentLocation()-OldLocation,OldVelocity);
}
void URealmMovement::StartCoast()
{
    LandingWind.Reset();SeekApex=false;HoverLeft=0;
    CoastUntil=Velocity.Size2D()>MaxWalkSpeed ? GetWorld()->GetTimeSeconds()+.45 : -1;
}
void URealmMovement::CalcVelocity(float Dt,float Friction,bool Fluid,float Braking)
{
    const float Speed=Velocity.Size2D();
    if(InSlide && IsMovingOnGround())
    {
        const FVector Intent=Acceleration.GetSafeNormal2D();
        const double Now=GetWorld()->GetTimeSeconds();
        const float Age=Now-SlideStart;
        const bool Brake=Intent.IsNearlyZero() || FVector::DotProduct(Intent,SlideDirection)<-.2;
        if(Brake)
        {
            Velocity=Velocity.GetSafeNormal2D()*FMath::Max(0.f,Speed-8200.f*Dt);
            if(Velocity.IsNearlyZero() && (SlideTravelled || !SlideHeld) && CanStandFromSlide())EndSlide();
            return;
        }
        SlideTravelled=true;
        SlideDirection=LowSlide ? Intent : FMath::VInterpNormalRotationTo(SlideDirection,Intent,Dt,145);
        const float Boost=FMath::SmoothStep(0.f,.08f,Age);
        const float Glide=FMath::Max(MaxWalkSpeed,920.f-520.f*FMath::Max(0.f,Age-.16f));
        const float Next=LowSlide ? 540.f : FMath::Lerp(SlideEntrySpeed,Glide,Boost);
        Velocity=SlideDirection*Next;
        if(Age>=.34f && !SlideHeld && CanStandFromSlide())
        {
            Velocity=SlideDirection*MaxWalkSpeed;
            EndSlide();
        }
        else if(Now>=NextSlideContact)SlideContact();
        return;
    }
    if(IsFalling() && Speed>MaxWalkSpeed)
    {
        const FVector Intent=Acceleration.GetSafeNormal2D();
        const auto* PC=Cast<APlayerController>(CharacterOwner->GetController());
        if(PC && PC->IsInputKeyDown(EKeys::S) && FVector::DotProduct(Intent,Velocity.GetSafeNormal2D())<-.55)
        {
            const FVector Slowed=Velocity.GetSafeNormal2D()*FMath::Max(0.f,Speed-MaxAcceleration*Dt);
            Velocity.X=Slowed.X;Velocity.Y=Slowed.Y;return;
        }
        if(!Intent.IsNearlyZero())
        {
            const float Z=Velocity.Z;
            const auto* W=CastChecked<ARealmWalker>(CharacterOwner);
            const bool Drive=Speed<TakeoffCarry && GetWorld()->GetTimeSeconds()-W->JumpTime<=.17 &&
                PC && PC->IsInputKeyDown(EKeys::W) && !PC->IsInputKeyDown(EKeys::S);
            const float Carried=Drive ? FMath::Min(TakeoffCarry,Speed+900.f*Dt) : Speed;
            Velocity=FMath::VInterpNormalRotationTo(Velocity.GetSafeNormal2D(),Intent,Dt,105)*Carried;
            Velocity.Z=Z;
        }
        return;
    }
    if(IsMovingOnGround())
    {
        const FVector Heading=Velocity.GetSafeNormal2D(),Intent=Acceleration.GetSafeNormal2D();
        if(Speed>0 && (Intent.IsNearlyZero() || FVector::DotProduct(Heading,Intent)<.1))
        {
            CoastUntil=-1;
            Velocity=Heading*FMath::Max(0.f,Speed-9400.f*Dt);
            return;
        }
        const float Left=CoastUntil-GetWorld()->GetTimeSeconds();
        if(Left>0 && Speed>MaxWalkSpeed)
        {
            const FVector Steered=FMath::VInterpNormalRotationTo(Heading,Intent,Dt,130);
            Velocity=Steered*FMath::Lerp(MaxWalkSpeed,Speed,Left/(Left+Dt));
            return;
        }
    }
    Super::CalcVelocity(Dt,Friction,Fluid,Braking);
}
void URealmMovement::PhysCustom(float Dt,int32 Iter)
{
    if (Dt<MIN_TICK_TIME || !UpdatedComponent) return;
    if (CustomMovementMode!=Mantling && !IsValid(Target)) {Release();return;}
    if(CustomMovementMode==WallRunning)
    {
        const FVector P=UpdatedComponent->GetComponentLocation();
        const FVector Local=Target->GetTransform().InverseTransformPosition(P);
        const double Along=Local.X*FMath::Sign(FVector::DotProduct(WallTangent,Target->GetActorForwardVector()));
        if(Along>=Target->Extent.X-150 && Target->IsActive() && Mantle())
        {StartNewPhysics(Dt,Iter+1);return;}
        const FVector Intent=Acceleration.GetSafeNormal2D();
        const bool Idle=Intent.IsNearlyZero();
        WallIdleTime=Idle ? WallIdleTime+Dt : 0.f;
        WallSpeed=FMath::FInterpConstantTo(WallSpeed,Idle ? 0.f : 1000.f,Dt,Idle ? 1600.f : 900.f);
        if((Idle && WallIdleTime>=.35f && WallSpeed<460.f) || FVector::DotProduct(Intent,WallTangent)<-.35 ||
            Along>Target->Extent.X+3 || FMath::Abs(Local.Z)>Target->Extent.Z+3 || !Target->IsActive())
        {
            Velocity=WallTangent*WallSpeed+FVector::UpVector*WallVerticalSpeed;
            RecordAction("WallRelease");Release();StartNewPhysics(Dt,Iter);return;
        }
        const float Gap=FVector::DotProduct(P-Target->Home,WallNormal);
        const float Contact=CharacterOwner->GetCapsuleComponent()->GetScaledCapsuleRadius()+4.f;
        const float Correction=FMath::Clamp(Contact-Gap,-640.f*Dt,640.f*Dt);
        const float NextVertical=Elapsed<1.15f ? WallEntryVertical*(1.f-FMath::Clamp((Elapsed+Dt)/.10f,0.f,1.f)) :
            FMath::Max(-100.f,WallVerticalSpeed-165.f*Dt);
        const float Rise=(WallVerticalSpeed+NextVertical)*.5f;
        WallVerticalSpeed=NextVertical;
        FHitResult Hit;
        SafeMoveUpdatedComponent(WallNormal*Correction,UpdatedComponent->GetComponentQuat(),true,Hit);
        const float AlongStep=FMath::Min(WallSpeed*Dt,FMath::Sqrt(FMath::Max(0.f,FMath::Square(HorizontalLimit*Dt)-FMath::Square(Correction))));
        SafeMoveUpdatedComponent(WallTangent*AlongStep+FVector::UpVector*(Rise*Dt),UpdatedComponent->GetComponentQuat(),true,Hit);
        Velocity=(UpdatedComponent->GetComponentLocation()-P)/Dt;
        Elapsed+=Dt;
        if(Hit.IsValidBlockingHit() && IsWalkable(Hit))
        {Release();SetMovementMode(MOVE_Walking);Velocity=WallTangent*WallSpeed;StartCoast();}
        else if(Hit.IsValidBlockingHit() && Along>=Target->Extent.X-150 && CanStepUp(Hit))
        {
            // The capsule can brush the vertical lip of a walkable deck a few millimetres below its top.
            FStepDownResult Down;
            if(StepUp(FVector::DownVector,WallTangent*AlongStep*(1.f-Hit.Time),Hit,&Down))
            {
                Release();SetMovementMode(MOVE_Walking);Velocity=WallTangent*WallSpeed;StartCoast();
            }
            else if(!Mantle())Release();
        }
        else if(Hit.IsValidBlockingHit() && FVector::DotProduct(Hit.Normal,WallTangent)<-.4)
        {if(!Mantle())Release();}
        return;
    }
    if (IsPulling())
    {
        float Left=Dt;
        while(Left>=MIN_TICK_TIME && IsPulling())
        {
            const float Boundary=!Latched ? ShotTime : Duration;
            const float Step=FMath::Min3(Left,1.f/120.f,Boundary-Elapsed);
            Elapsed=FMath::Min(Boundary,Elapsed+Step);Left-=Step;
            if(!Latched)
            {
                if(Elapsed>=ShotTime-UE_SMALL_NUMBER){Elapsed=ShotTime;Bite();}
                continue;
            }
            const float Powered=Elapsed-ShotTime;
            if(Powered<PullRamp)
            {
                const float U=Powered/PullRamp;
                PullSpeed=FMath::Lerp(PullEntry,PullPeak,U);
                Travel=Powered*(PullEntry+PullSpeed)*.5f;
            }
            else if(Elapsed<PullBrakeTime)
            {
                PullSpeed=PullPeak;Travel=.89f*PullRange-(PullBrakeTime-Elapsed)*PullPeak;
            }
            else
            {
                const float Brake=Duration-PullBrakeTime;
                const float U=FMath::Clamp((Elapsed-PullBrakeTime)/Brake,0.f,1.f),V=1.f-U;
                const float Distance=.11f*PullRange;
                Travel=PullRange-Distance*V*V*(1.f+2.f*U)+PullPeak*Brake*U*V*V;
                PullSpeed=6.f*Distance*U*V/Brake+PullPeak*V*(1.f-3.f*U);
            }
            Travel=FMath::Clamp(Travel,0.f,PullRange);
            ReelPitch=.96f+.36f*(Travel/PullRange);
            if(auto* Voice=Reel.Get())Voice->SetPitchMultiplier(ReelPitch);
            const bool AtEnd=Elapsed>=Duration-UE_SMALL_NUMBER;
            const int32 I=FMath::Clamp(Algo::UpperBound(PullDistances,Travel)-1,0,PullSegments-1);
            const float SegmentAlpha=(Travel-PullDistances[I])/FMath::Max(UE_SMALL_NUMBER,PullDistances[I+1]-PullDistances[I]);
            const float T0=float(I)/PullSegments, T=(I+SegmentAlpha)/PullSegments;
            const FVector Tangent=Goal-Origin+FVector::UpVector*(4.f*PullArc*(1.f-2.f*T));
            const float ArcError=Travel-PullDistances[I]-PullArcLength(T0,T);
            const FVector CrouchOffset=FVector::UpVector*(88.f-CharacterOwner->GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
            const FVector Next=(AtEnd ? Goal : PullPoint(T+ArcError/FMath::Max(Tangent.Size(),.01)))-CrouchOffset;
            const FVector From=UpdatedComponent->GetComponentLocation(),Delta=Next-From;
            FHitResult Hit;SafeMoveUpdatedComponent(Delta,UpdatedComponent->GetComponentQuat(),true,Hit);
            Velocity=(UpdatedComponent->GetComponentLocation()-From)/FMath::Max(Step,UE_SMALL_NUMBER);
            if(Hit.IsValidBlockingHit() || AtEnd)
            {
                if(AtEnd && UpdatedComponent->GetComponentLocation().Equals(Next,.1))FinishPull();
                else {RecordAction("PullBlocked");ArrivedByHook=false;Release(false);}

                return;
            }
        }
        return;
    }
    const FVector Current=UpdatedComponent->GetComponentLocation();
    Elapsed+=Dt;
    if(CustomMovementMode==Mantling)
    {
        const float T=FMath::Min(1.f,Elapsed/Duration);
        const float Step=FMath::Min(Dt,Duration-(Elapsed-Dt));
        FVector Next=Current+MantleExit*Step;
        constexpr float Ease=.12f;
        const float Rise=T<Ease ? T*T/(2*Ease*(1-Ease)) :
            T>1-Ease ? 1-(1-T)*(1-T)/(2*Ease*(1-Ease)) : (T-Ease*.5f)/(1-Ease);
        Next.Z=FMath::Lerp(Origin.Z,Goal.Z,Rise);
        FHitResult Hit;const FVector Delta=Next-Current;
        SafeMoveUpdatedComponent(Delta,UpdatedComponent->GetComponentQuat(),true,Hit);
        if(Hit.IsValidBlockingHit())SlideAlongSurface(Delta,1-Hit.Time,Hit.Normal,Hit,true);
        Velocity=(UpdatedComponent->GetComponentLocation()-Current)/Dt;
        if(T>=1){Release();Velocity=MantleExit;RecordAction("VaultExit");}
        return;
    }
    const float Length=Target->Track->GetSplineLength();
    auto* W=CastChecked<ARealmWalker>(CharacterOwner);
    const float Cruise=W->Game()->State->Chapter==0 ? 1220.f : 1750.f;
    if(RailMounting)
    {
        const FVector Entry=Target->Track->GetLocationAtDistanceAlongSpline(Travel,ESplineCoordinateSpace::World);
        const FVector Step=(Entry-Current).GetClampedToMaxSize(Cruise*Dt);
        FHitResult Hit;SafeMoveUpdatedComponent(Step,UpdatedComponent->GetComponentQuat(),true,Hit);
        Velocity=Step/Dt;
        if(Hit.IsValidBlockingHit()){Release();return;}
        if(UpdatedComponent->GetComponentLocation().Equals(Entry,.25f)){RailMounting=false;RecordAction("RailCruise");}
        return;
    }
    const float Before=Travel;
    Travel=FMath::Min(Length,Travel+Cruise*Dt);
    if(Target->Key=="IntakeRail" && W->Game()->Now()-W->LastLookInput>.65)
    {
        if(Before<Length*.14f && Travel>=Length*.14f)
            for(ARealmNode* N:W->Game()->Nodes)
                if(IsValid(N) && N->Kind==ERealmKind::ThermalWell && N->IsActive() && N->WellOrder==1){W->Inspect(N->Home);break;}
        if(Before<Length*.64f && Travel>=Length*.64f)
            W->Inspect(Target->Track->GetLocationAtDistanceAlongSpline(Length,ESplineCoordinateSpace::World)+FVector(180,0,70));
    }
    const FVector RailPoint=Target->Track->GetLocationAtDistanceAlongSpline(Travel,ESplineCoordinateSpace::World);
    const FVector Delta=FMath::VInterpConstantTo(Current,RailPoint,Dt,2400)-Current;
    FHitResult Hit;SafeMoveUpdatedComponent(Delta,UpdatedComponent->GetComponentQuat(),true,Hit);
    Velocity=Delta/Dt;
    if(!Hit.IsValidBlockingHit() && Travel>=Length-KINDA_SMALL_NUMBER && W->Game()->State->Chapter==0)
    {
        Velocity=FVector::ZeroVector;
        return;
    }
    if(Hit.IsValidBlockingHit() || Travel>=Length-KINDA_SMALL_NUMBER)
    {
        const FVector Tangent=Target->Track->GetDirectionAtDistanceAlongSpline(Travel,ESplineCoordinateSpace::World)*Cruise;
        Release();RailSequence=true;Velocity=Tangent;LimitHorizontal(HorizontalLimit);
    }
}
