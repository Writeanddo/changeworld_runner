#include "RealmWalker.h"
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
    M->MaxWalkSpeed=600; M->AirControl=.48f; M->BrakingDecelerationFalling=40; M->FallingLateralFriction=0;
    M->JumpZVelocity=520; M->GravityScale=1.35f; M->MaxStepHeight=45; M->PerchRadiusThreshold=6;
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
    Enhanced->BindAction(JumpAction,ETriggerEvent::Completed,this,&ACharacter::StopJumping);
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
    AddMovementInput(GetActorForwardVector(),Dir*Value.Get<float>());
}
void ARealmWalker::Strafe(const FInputActionValue& Value)
{
    auto* PC=Cast<APlayerController>(Controller);
    if (!PC || !Game()->InPlay() || Game()->EndingStart>0) return;
    const int32 Dir=int32(PC->IsInputKeyDown(EKeys::D))-int32(PC->IsInputKeyDown(EKeys::A));
    AddMovementInput(GetActorRightVector(),Dir*Value.Get<float>());
}
void ARealmWalker::LookX(const FInputActionValue& V){if(FMath::Abs(V.Get<float>())>.1f)InspectUntil=0;if(Game()->InPlay())AddControllerYawInput(V.Get<float>()*.09f*Game()->Sensitivity);}
void ARealmWalker::LookY(const FInputActionValue& V){if(FMath::Abs(V.Get<float>())>.1f)InspectUntil=0;if(Game()->InPlay())AddControllerPitchInput(V.Get<float>()*.09f*Game()->Sensitivity);}
void ARealmWalker::PauseKey(){Game()->PauseKey();}
void ARealmWalker::Leap()
{
    if (!Game()->InPlay()) return;
    URealmMovement* M=Move();
    if (M->MovementMode==MOVE_Custom)
    {
        if (M->CustomMovementMode!=Mantling) M->Release(true);
        return;
    }
    if (M->Mantle()) {BufferedUntil=EdgeUntil=-1;return;}
    if (M->IsMovingOnGround() || Game()->Now()<=EdgeUntil) KickOff();
    else if (M->IsFalling()) BufferedUntil=Game()->Now()+.15;
}
void ARealmWalker::KickOff()
{
    auto* M=Move();
    const auto* Support=M->GetMovementBase() ? Cast<ARealmNode>(M->GetMovementBase()->GetOwner()) : nullptr;
    const bool Spring=Support && Support->Kind==ERealmKind::Spider && Support->Attack==EStrike::Stunned;
    BufferedUntil=EdgeUntil=-1;
    M->SetMovementMode(MOVE_Falling);
    M->Velocity.Z=M->JumpZVelocity*(Spring ? 1.24f : 1.f);
    JumpTime=Game()->Now();Game()->Sound("Metal",nullptr,.46f);
}
void ARealmWalker::OnWalkingOffLedge_Implementation(const FVector& Impact,const FVector& Normal,const FVector& At,float Dt)
{
    Super::OnWalkingOffLedge_Implementation(Impact,Normal,At,Dt);
    EdgeUntil=Game()->Now()+.15;
}
void ARealmWalker::Landed(const FHitResult& Hit)
{
    Super::Landed(Hit);
    if(Move()->Velocity.Z < -430 || Move()->Velocity.Size2D()>Move()->MaxWalkSpeed+25)
        LandTime=Game()->Now();
    Move()->StartCoast();
}
void ARealmWalker::CalcCamera(float Dt,FMinimalViewInfo& View)
{
    Super::CalcCamera(Dt,View);
    auto* G=Game();if(!G || !G->InPlay() || !G->bShakes)return;
    const float JumpAge=G->Now()-JumpTime, LandAge=G->Now()-LandTime, PulseAge=G->Now()-LastPulse;
    if(JumpAge>=0 && JumpAge<.22f) View.Rotation.Pitch+=1.5f*FMath::Sin(PI*FMath::Min(JumpAge/.045f,1.f)*.5f)*FMath::Square(1-FMath::Max(0.f,JumpAge-.045f)/.175f);
    if(LandAge>=0 && LandAge<.4f) View.Location.Z-=5.4f*FMath::Sin(LandAge/.4f*PI*1.75f)*FMath::Exp(-2.8f*FMath::Max(0.f,LandAge-.08f)/.32f);
    if(PulseAge>=0 && PulseAge<.24f) View.Rotation.Pitch+=.95f*FMath::Sin(PulseAge*44)*FMath::Exp(-PulseAge*13);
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
EFooting ARealmWalker::TestSide(ERealmSide Target) const
{
    auto* Cap=GetCapsuleComponent();
    const float R=Cap->GetScaledCapsuleRadius(),H=Cap->GetScaledCapsuleHalfHeight();
    auto P=GetActorLocation();
    FCollisionQueryParams Q(SCENE_QUERY_STAT(RealmFooting),false,this);
    if (GetWorld()->OverlapBlockingTestByChannel(P,FQuat::Identity,ProbeFor(Target),FCollisionShape::MakeCapsule(R-.7f,H-1.5f),Q)) return EFooting::Blocked;
    FHitResult Floor;
    const float Skin=2;
    if (GetWorld()->SweepSingleByChannel(Floor,P+FVector(0,0,Skin),P-FVector(0,0,GetCharacterMovement()->MaxStepHeight+Skin),FQuat::Identity,
        ProbeFor(Target),FCollisionShape::MakeCapsule(R-1,H-Skin),Q) && Move()->IsWalkable(Floor)) return EFooting::Ground;
    return EFooting::Air;
}
void ARealmWalker::Shift()
{
    ARealmGame* G=Game();
    if (!G->InPlay() || G->EndingStart>0 || !G->Has("Awake") || G->Now()-LastShift<.8-0.00001) return;
    UpdateAim();
    const ERealmSide Next=G->Active==ERealmSide::Iron ? ERealmSide::Cloud : ERealmSide::Iron;
    const EFooting Test=TestSide(Next);
    if (Jam || Test==EFooting::Blocked)
    { LastReject=G->Now();G->Sound("Denied"); return; }
    const FVector Speed=Move()->Velocity;
    const bool WasRail=Move()->CustomMovementMode==Riding || Move()->RailSequence;
    SetBase(static_cast<UPrimitiveComponent*>(nullptr));
    if(Move()->CustomMovementMode==Silk) Move()->SeekApex=true;
    Move()->Target=nullptr;
    G->ApplyWorld(Next);
    Move()->AfterShift(Test==EFooting::Ground && Speed.Z<=1,Speed);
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
    G->Mark("Shifted",false); G->Sound("Shift"); UpdateAim();
    if (WasRail && Next==ERealmSide::Iron)
        for (ARealmNode* N:G->Nodes)
            if (IsValid(N) && N->Kind==ERealmKind::Rail && N->IsActive() && N->Contains(GetActorLocation())) {Move()->Ride(N,N->RailDistance(GetActorLocation()));break;}
}
void ARealmWalker::UpdateAim()
{
    ARealmGame* G=Game();
    AimUse=nullptr;AimHook=nullptr;NearCounter=nullptr;Wind=nullptr;Jam=nullptr;WarnStrike=false;
    const FVector P=GetActorLocation(),Eye=Camera->GetComponentLocation(),Look=Camera->GetForwardVector();
    double BestHook=.81,BestUse=.18,Closest=DBL_MAX,BestLen=DBL_MAX;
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
        if (N->CanStrike() && Len<350 && Len<Closest && Dot>.48 && HasSight(Focus,G->Active,N))
        {Closest=Len;NearCounter=N;}
        if ((N->Kind==ERealmKind::Evidence || N->Kind==ERealmKind::Valve || N->Kind==ERealmKind::Finale)
            && Len<FMath::Max(double(N->Extent.X),280.) && Dot>BestUse && HasSight(Focus,G->Active,N)) {BestUse=Dot;AimUse=N;}
        if ((N->Kind==ERealmKind::Anchor || N->Kind==ERealmKind::Rail) && Len<=1800
            && (Dot>BestHook+.0001 || (FMath::Abs(Dot-BestHook)<.0001 && Len<BestLen)) && HasSight(Focus,G->Active,N))
        {BestHook=Dot;BestLen=Len;AimHook=N;}
    }
    Forecast=Jam ? EFooting::Jammed : TestSide(G->Active==ERealmSide::Iron ? ERealmSide::Cloud : ERealmSide::Iron);
}
void ARealmWalker::Pulse()
{
    ARealmGame* G=Game();
    if (!G->InPlay() || !G->Has("Shifted") || G->EndingStart>0 || G->Now()-LastPulse<.6) return;
    UpdateAim();LastPulse=G->Now();
    const bool Iron=G->Active==ERealmSide::Iron;
    const FVector At=Gem->GetComponentLocation()+Camera->GetForwardVector()*42,Dir=Camera->GetForwardVector();
    if(Iron){G->FX->Emit("ArcBurst",At,Dir);G->FX->Emit("MagneticWave",At+Dir*16,Dir);Flash->SetIntensity(10500);}
    else{G->FX->Emit("PressureFront",At+Dir*19,Dir);G->FX->Emit("AirSpiral",At+Dir*15,Dir);G->FX->Emit("CurrentLeaf",At,Dir);}
    G->Sound(Iron ? "Pulse" : "Wave");
    const FVector Eye=Camera->GetComponentLocation(), Forward=Camera->GetForwardVector();
    bool Hit=false;ARealmNode* Spring=nullptr;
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
            else if (FMath::LineExtentBoxIntersection(Bounds,Eye,Eye+Forward*300.,FVector::ZeroVector,Surface,Normal,HitTime))
                Target=Surface;
            else
            {
                const double Along=FMath::Clamp(FVector::DotProduct(Bounds.GetCenter()-Eye,Forward),1.,300.);
                Target=Bounds.GetClosestPointTo(Eye+Forward*Along);
            }
        }
        const FVector D=Target-Eye;
        if (D.SizeSquared()<=FMath::Square(300.) && FVector::DotProduct(D.GetSafeNormal(),Forward)>=.819152 && HasSight(Target,G->Active,N))
        {
            if(!N->Counter(this))continue;
            Hit=true;if(N->IsSpring())Spring=N;
        }
    }
    if(Spring)
    {
        auto* M=Move();const FVector Incoming=M->Velocity;
        const FVector Aim=Forward.GetSafeNormal2D().IsNearlyZero() ? GetActorForwardVector() : Forward.GetSafeNormal2D();
        const FVector Heading=(G->Now()-TravelTime<.18 && FVector::DotProduct(TravelHeading,Aim)<.70) ? TravelHeading : Aim;
        if(Spring->Kind==ERealmKind::Spider)
        {
            if(LaunchSupport.IsValid())GetCapsuleComponent()->IgnoreActorWhenMoving(LaunchSupport.Get(),false);
            LaunchSupport=Spring;GetCapsuleComponent()->IgnoreActorWhenMoving(Spring,true);
        }
        M->Release();SetBase(static_cast<UPrimitiveComponent*>(nullptr));
        M->SeekApex=false;M->HoverLeft=0;M->Travel=M->Elapsed=0;
        M->Velocity=Heading*FMath::Max(1080.,Incoming.Size2D());M->Velocity.Z=FMath::Max(560.,Incoming.Z);
        EdgeUntil=G->Now()+.15;BufferedUntil=-1;LastShift=FMath::Min(LastShift,G->Now()-.8);
        LastBounce=JumpTime=G->Now();ImpulseVelocity=M->Velocity;ImpulseSource=Spring->Key;
        Camera->SetFieldOfView(FMath::Max(Camera->FieldOfView,91.f));G->FX->Emit("Contact",Spring->Body->GetComponentLocation()+FVector(0,0,54),FVector::UpVector);
    }
    if (Hit) {G->Mark("PulseLearned");G->Sound("Strike",nullptr,.42f);}
}
void ARealmWalker::Hook()
{
    ARealmGame* G=Game();
    if (!G->InPlay() || !G->Has("Grapple") || G->EndingStart>0) return;
    UpdateAim(); if (!AimHook) return;
    if (AimHook->Kind==ERealmKind::Rail) Move()->Ride(AimHook,AimHook->RailDistance(GetActorLocation()));
    else Move()->StartPull(AimHook,G->Active==ERealmSide::Cloud);
    G->FX->Emit(G->Active==ERealmSide::Iron ? "Contact" : "CurrentLeaf",AimHook->Home,FVector::UpVector);
    G->Mark(G->Active==ERealmSide::Iron ? "MagneticUsed" : "SilkUsed",false);
    G->Sound(G->Active==ERealmSide::Iron ? "Hook" : "Silk");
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
    LaunchSupport.Reset();TravelTime=-1;
    Move()->Release(); Move()->StopMovementImmediately(); SetBase(static_cast<UPrimitiveComponent*>(nullptr));
    SetActorLocationAndRotation(P,FRotator(0,R.Yaw,0),false,nullptr,ETeleportType::TeleportPhysics);
    if (Controller) Controller->SetControlRotation(R);
    Move()->SetMovementMode(MOVE_Falling); Previous=P;Stable=0;Wounded=false;LastShift=LastHit=LastDanger=-10;
    HitSource.Reset();HitSerial=-1;InspectUntil=0;EdgeUntil=BufferedUntil=Move()->CoastUntil=-1;
    GuideUntil=-1;GuideStarted=LastBounce=-10;URealmEffects::Clear(Cord);URealmEffects::Clear(Guide);Flash->SetIntensity(0);
    JumpTime=LandTime=LastPulse=-10;Move()->SeekApex=false;Move()->HoverLeft=0;Camera->SetFieldOfView(86);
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
    if(Move()->IsMovingOnGround() && G->Now()<=BufferedUntil) KickOff();
    const bool Pull=Move()->CustomMovementMode==Magnetic || Move()->CustomMovementMode==Silk;
    const float Stretch=Pull ? FMath::Clamp(Move()->Elapsed/.48f,0.f,1.f) : 0.f;
    Camera->SetFieldOfView(FMath::FInterpTo(Camera->FieldOfView,86.f+8.f*Stretch,Dt,Pull ? 12.f : 4.3f));
    const float Age=G->Now()-LastPulse;
    const float Push=Age>=0 && Age<.28f ? FMath::Sin(PI*Age/.28f)*FMath::Exp(-4*Age) : 0;
    const float Bob=G->bShakes && Move()->IsMovingOnGround() ? FMath::Sin(G->Now()*12)*FMath::Min(1.,GetVelocity().Size2D()/600.) : 0;
    Gauntlet->SetRelativeLocation(FVector(31.4+Push*4,-17.05,-11.95+Bob*.26+Push*1.5));
    UpdateHand(Dt);
    if (G->EndingStart>0) return;
    if ((Forecast==EFooting::Air || WarnStrike || Jam) && G->Has("Awake") && G->Now()-LastSignal>(WarnStrike ? .55 : 3.8))
    {LastSignal=G->Now();G->Sound(Jam || WarnStrike ? "Denied" : "Air",Jam ? &Jam->Home : nullptr,.24);}
    bool Danger=false;
    for (ARealmNode* N:G->Nodes) if (IsValid(N) && N->IsActive())
    {
        if ((N->Kind==ERealmKind::Awakening || N->Kind==ERealmKind::Checkpoint || N->Kind==ERealmKind::Threshold || N->Kind==ERealmKind::Echo) && N->Contains(P))
            G->Arrive(N);
        if (N->IsHazardousAt(P)) Danger=true;
        if (Move()->RailSequence && Move()->IsFalling() && N->Kind==ERealmKind::Rail && G->Active==ERealmSide::Iron && (N->Contains(P)||N->Crosses(Previous,P)))
        {Move()->Ride(N,N->RailDistance(P));}
    }
    if (Danger) LastDanger=G->Now();
    if (Wounded && G->Now()-LastDanger>=4) Wounded=false;
    const auto& Floor=Move()->CurrentFloor;
    bool Safe=Move()->IsMovingOnGround() && !Danger && !Wounded && !Jam && Cast<ARealmBatch>(Floor.HitResult.GetActor())!=nullptr;
    if (Safe)
    {
        // Require a full footprint. A capsule perched on a broken lip is a poor retry position.
        for (FVector Direction : {FVector(43,0,0),FVector(-43,0,0),FVector(0,43,0),FVector(0,-43,0)})
        {
            FHitResult Edge; FCollisionQueryParams Query(SCENE_QUERY_STAT(RetryFooting),false,this);
            const FVector Start=P+Direction;
            if (!GetWorld()->LineTraceSingleByChannel(Edge,Start,Start-FVector(0,0,110),ProbeFor(G->Active),Query) || !Move()->IsWalkable(Edge)) {Safe=false;break;}
        }
    }
    Stable=Safe ? Stable+Dt : 0;
    if (Stable>=.4f) {G->SafeLocation=P;G->SafeView=GetControlRotation();G->SafeSide=G->Active;G->bHasSafe=true;}
    if (P.Z<(G->bHasSafe ? G->SafeLocation.Z : 0)-950 || P.Z<-1900) G->Respawn();
    Previous=P;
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
    if(Flash->Intensity>0)Flash->SetIntensity(Iron ? 10500*FMath::Clamp(1.f-float((Now-LastPulse)/.12),0.f,1.f) : 0.f);
    auto* Target=Move()->Target.Get();const FVector A=Gem->GetComponentLocation();
    if(IsValid(Target) && Move()->MovementMode==MOVE_Custom)
    {
        FVector B=Move()->CustomMovementMode==Riding ? GetActorLocation()+GetActorForwardVector()*105-FVector(0,0,85) : Target->GetActorLocation();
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
    SetMovementMode(StayGrounded ? MOVE_Walking : MOVE_Falling);Velocity=Speed;
}
void URealmMovement::Release(bool Impulse)
{
    const FVector Old=Velocity;
    const bool WasRail=CustomMovementMode==Riding;
    if(CustomMovementMode==Silk) SeekApex=true;
    Target=nullptr;RailSequence=false;
    SetMovementMode(MOVE_Falling);
    Velocity=Old;
    if(Impulse && WasRail) Velocity.Z=FMath::Max(Velocity.Z,330.);
}
void URealmMovement::StartPull(ARealmNode* Point,bool Cloud)
{
    Target=Point;RailSequence=false;Travel=Elapsed=HoverLeft=0;SeekApex=false;
    Origin=UpdatedComponent->GetComponentLocation();Goal=Point->GetActorLocation()+Point->Destination;
    if(Cloud) Goal.Z+=32;
    PullRange=FMath::Max(1.f,float(FVector::Dist(Origin,Goal)));
    const FVector Heading=(Goal-Origin).GetSafeNormal();
    PullSpeed=FMath::Max(Cloud ? 790.f : 1090.f,float(FVector::DotProduct(Velocity,Heading)));
    SetMovementMode(MOVE_Custom,Cloud ? Silk : Magnetic);
}
void URealmMovement::Ride(ARealmNode* Rail,float Distance)
{
    RailSequence=true;Target=Rail;Travel=Distance;Elapsed=0;SetMovementMode(MOVE_Custom,Riding);
}
bool URealmMovement::Mantle()
{
    if (!IsMovingOnGround() && !IsFalling()) return false;
    auto* W=CastChecked<ARealmWalker>(CharacterOwner);const FVector P=W->GetActorLocation(),F=W->GetActorForwardVector();
    FHitResult Wall,Top; FCollisionQueryParams Q(SCENE_QUERY_STAT(Mantle),false,W); auto Channel=ProbeFor(W->Game()->Active);
    if (!GetWorld()->LineTraceSingleByChannel(Wall,P-FVector(0,0,14),P+F*65-FVector(0,0,14),Channel,Q)) return false;
    const FVector Probe=P+F*88+FVector(0,0,111);
    if (!GetWorld()->LineTraceSingleByChannel(Top,Probe,Probe-FVector(0,0,155),Channel,Q) || !IsWalkable(Top)) return false;
    const FVector End=Top.ImpactPoint+FVector(0,0,90);
    if (GetWorld()->OverlapBlockingTestByChannel(End,FQuat::Identity,Channel,FCollisionShape::MakeCapsule(34,87),Q)) return false;
    Target=nullptr;Origin=P;Goal=End;Elapsed=0;Duration=.32;
    MantleExit=F*FMath::Max(410.,Velocity.Size2D());SetMovementMode(MOVE_Custom,Mantling);return true;
}
void URealmMovement::PhysFalling(float Dt,int32 Iter)
{
    auto* W=Cast<ARealmWalker>(CharacterOwner);
    if(SeekApex && Velocity.Z<=85)
    {
        SeekApex=false;HoverLeft=.35f;
    }
    if (W && W->Wind && W->Wind->IsActive())
    {
        const float Lift=W->Wind->Destination.Z>0 ? W->Wind->Destination.Z : 2100;
        Velocity.Z=FMath::Min(480.,Velocity.Z+Lift*Dt);
        const FVector Forward=W->Wind->GetActorForwardVector();
        if (RailSequence && FVector::DotProduct(Velocity,Forward)<1520) Velocity+=Forward*(530*Dt);
    }
    Super::PhysFalling(Dt,Iter);
    HoverLeft=FMath::Max(0.f,HoverLeft-Dt);
}
float URealmMovement::GetGravityZ() const
{
    return Super::GetGravityZ()*(IsFalling() && HoverLeft>0 ? .14f : 1.f);
}
float URealmMovement::GetMaxSpeed() const
{
    const float Normal=Super::GetMaxSpeed();
    return IsFalling() ? FMath::Max(Normal,float(Velocity.Size2D())) : Normal;
}
void URealmMovement::StartCoast()
{
    SeekApex=false;HoverLeft=0;
    if(Velocity.Size2D()>MaxWalkSpeed+20)CoastUntil=GetWorld()->GetTimeSeconds()+1.2;
}
void URealmMovement::CalcVelocity(float Dt,float Friction,bool Fluid,float Braking)
{
    const float Speed=Velocity.Size2D();
    if(IsMovingOnGround() && Speed>MaxWalkSpeed && GetWorld()->GetTimeSeconds()<CoastUntil)
    {
        const FVector Heading=Velocity.GetSafeNormal2D(),Intent=Acceleration.GetSafeNormal2D();
        if(FVector::DotProduct(Heading,Intent)>-.35)
        {
            const FVector Steered=Intent.IsNearlyZero() ? Heading : FMath::VInterpNormalRotationTo(Heading,Intent,Dt,130);
            Velocity=Steered*FMath::Max(MaxWalkSpeed,Speed*FMath::Exp(-.14f*Dt));
            return;
        }
        CoastUntil=-1;
    }
    if(IsMovingOnGround() && CoastUntil>0)
    {
        const float Blend=FMath::SmoothStep(0.f,.48f,float(GetWorld()->GetTimeSeconds()-CoastUntil));
        Friction*=Blend;Braking*=Blend;
    }
    Super::CalcVelocity(Dt,Friction,Fluid,Braking);
}
void URealmMovement::PhysCustom(float Dt,int32 Iter)
{
    if (Dt<MIN_TICK_TIME || !UpdatedComponent) return;
    if (CustomMovementMode!=Mantling && !IsValid(Target)) {Release();return;}
    if (CustomMovementMode==Magnetic || CustomMovementMode==Silk)
    {
        const bool Cloud=CustomMovementMode==Silk;
        float Left=Dt;
        const FVector Axis=(Goal-Origin)/PullRange;
        while(Left>=MIN_TICK_TIME && MovementMode==MOVE_Custom)
        {
            const float Step=FMath::Min(Left,1.f/120.f);
            const float Accel=Elapsed<.1f ? (Cloud ? 4350.f : 6250.f) : (Cloud ? 740.f : 900.f);
            const float NextSpeed=FMath::Min(PullSpeed+Accel*Step,FMath::Max(PullSpeed,Cloud ? 1690.f : 2190.f));
            const float Distance=FMath::Min(PullRange-Travel,(PullSpeed+NextSpeed)*.5f*Step);
            const float Mid=(Travel+Distance*.5f)/PullRange;
            FVector Tangent=Axis;
            if(Cloud)
            {
                // A Hermite height profile carries the initial lift into a shallow, rising exit.
                const float M2=Mid*Mid;
                Tangent.Z=Axis.Z*(6*Mid-6*M2)+(Axis.Z+.34f)*(1-4*Mid+3*M2)+.095f*(3*M2-2*Mid);
            }
            // Lift away from the launch roof, then converge on the anchor with the original exit tangent.
            const float Clearance=FMath::Clamp(PullRange*(Cloud?.067f:.105f),55.f,180.f);
            Tangent.Z+=(6.75f*Clearance/PullRange)*(1-4*Mid+3*Mid*Mid);
            const FVector Delta=Tangent*Distance;
            FHitResult Hit;SafeMoveUpdatedComponent(Delta,UpdatedComponent->GetComponentQuat(),true,Hit);
            Velocity=Tangent*NextSpeed;
            Travel+=Distance;Elapsed+=Step;PullSpeed=NextSpeed;Left-=Step;
            if(Hit.IsValidBlockingHit() || Travel>=PullRange-.01f)
            {
                if(Hit.IsValidBlockingHit()) Velocity=FVector::VectorPlaneProject(Velocity,Hit.Normal);
                Release();
                if(Left>=MIN_TICK_TIME) StartNewPhysics(Left,Iter+1);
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
        FVector Next=Origin+(Goal-Origin)*FMath::SmoothStep(0.f,1.f,T);
        Next.Z=Origin.Z+(Goal.Z-Origin.Z)*(1-FMath::Square(1-T))+33*FMath::Sin(PI*T);
        FHitResult Hit;const FVector Delta=Next-Current;
        SafeMoveUpdatedComponent(Delta,UpdatedComponent->GetComponentQuat(),true,Hit);
        if(Hit.IsValidBlockingHit())SlideAlongSurface(Delta,1-Hit.Time,Hit.Normal,Hit,true);
        Velocity=(UpdatedComponent->GetComponentLocation()-Current)/Dt;
        if(T>=1){Release();Velocity=MantleExit;}
        return;
    }
    const float Length=Target->Track->GetSplineLength();
    Travel=FMath::Min(Length,Travel+1600*Dt);
    const FVector RailPoint=Target->Track->GetLocationAtDistanceAlongSpline(Travel,ESplineCoordinateSpace::World);
    const FVector Delta=FMath::VInterpConstantTo(Current,RailPoint,Dt,2400)-Current;
    FHitResult Hit;SafeMoveUpdatedComponent(Delta,UpdatedComponent->GetComponentQuat(),true,Hit);
    Velocity=Delta/Dt;
    if(Hit.IsValidBlockingHit() || Travel>=Length-KINDA_SMALL_NUMBER)
    {
        const FVector Tangent=Target->Track->GetDirectionAtDistanceAlongSpline(Travel,ESplineCoordinateSpace::World)*1600;
        Release();RailSequence=true;Velocity=Tangent;
    }
}
