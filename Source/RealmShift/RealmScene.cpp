#include "RealmScene.h"
#include "RealmGame.h"
#include "RealmEffects.h"
#include "NiagaraComponent.h"
#include "RealmWalker.h"
#include "Camera/CameraComponent.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SplineComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "Materials/MaterialInstanceDynamic.h"

void ConfigureShell(UPrimitiveComponent* Shell,ERealmSide Side,bool Solid,bool Here)
{
    const auto Object=Side==ERealmSide::Shared ? ECC_WorldStatic : (Side==ERealmSide::Iron ? ECC_GameTraceChannel1 : ECC_GameTraceChannel2);
    Shell->SetCollisionObjectType(Object);
    Shell->SetCollisionResponseToAllChannels(ECR_Ignore);
    if (Solid)
    {
        Shell->SetCollisionResponseToChannel(ECC_Pawn,ECR_Block);
        Shell->SetCollisionResponseToChannel(ECC_Visibility,ECR_Ignore);
        if (Side!=ERealmSide::Cloud) Shell->SetCollisionResponseToChannel(ProbeFor(ERealmSide::Iron),ECR_Block);
        if (Side!=ERealmSide::Iron) Shell->SetCollisionResponseToChannel(ProbeFor(ERealmSide::Cloud),ECR_Block);
    }
    Shell->SetCollisionEnabled(Solid ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision);
}

ARealmBatch::ARealmBatch()
{
    Pieces=CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("Instances"));
    SetRootComponent(Pieces);
    Pieces->SetMobility(EComponentMobility::Static);
    Pieces->SetGenerateOverlapEvents(false);
    Pieces->SetCanEverAffectNavigation(false);
}
void ARealmBatch::BeginPlay()
{
    Super::BeginPlay();
    if (auto* Game=GetWorld()->GetAuthGameMode<ARealmGame>()) Game->Register(this);
}
void ARealmBatch::Apply(ARealmGame* Game)
{
    const bool Exists=(AppearsAfter.IsNone() || Game->Has(AppearsAfter)) && (DisappearsAfter.IsNone() || !Game->Has(DisappearsAfter));
    const bool Here=Exists && InRealm(Side,Game->Active);
    SetActorHiddenInGame(!Here || ActorHasTag(TEXT("ProbeShell")));
    if (!ShellReady || ShellSolid!=(Exists && Solid)) {ShellSolid=Exists && Solid; ConfigureShell(Pieces,Side,ShellSolid,Here);ShellReady=true;}
}

ARealmNode::ARealmNode()
{
    PrimaryActorTick.bCanEverTick=true;
    SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Origin")));
    Body=CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Model"));
    Effect=CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Tell"));
    Shell=CreateDefaultSubobject<UBoxComponent>(TEXT("Support"));
    Track=CreateDefaultSubobject<USplineComponent>(TEXT("RailSpline"));
    for (auto* Part : {Body.Get(),Effect.Get()})
    {
        Part->SetupAttachment(RootComponent);
        Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Part->SetGenerateOverlapEvents(false);
        Part->SetCanEverAffectNavigation(false);
    }
    Shell->SetupAttachment(RootComponent);
    Shell->SetGenerateOverlapEvents(false);
    Shell->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Track->SetupAttachment(RootComponent);
}
void ARealmNode::BeginPlay()
{
    Super::BeginPlay();
    Home=GetActorLocation();
    BaseRotation=Body->GetRelativeRotation();
    BaseScale=Body->GetRelativeScale3D();
    EffectScale=Effect->GetRelativeScale3D();
    BodyOffset=Body->GetRelativeLocation();EffectOffset=Effect->GetRelativeLocation();
    if(DetailedThreat)
    {
        ThreatRig=NewObject<USkeletalMeshComponent>(this,TEXT("Articulated threat"));
        ThreatRig->SetupAttachment(Body);
        ThreatRig->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        ThreatRig->SetCanEverAffectNavigation(false);
        ThreatRig->SetSkeletalMesh(DetailedThreat);
        ThreatRig->RegisterComponent();
        for(int32 Slot=0;Slot<ThreatRig->GetNumMaterials();++Slot)
            ThreatRig->CreateDynamicMaterialInstance(Slot);
    }
    else if(Kind==ERealmKind::Spider)
    {
        WarningGlow=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/City/Materials/M_HazardCoil"));
        SpringGlow=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/City/Materials/M_GuideIce"));
    }
    if(Kind==ERealmKind::ThermalWell && Side==ERealmSide::Iron)
    {
        const int32 Ring=Body->GetMaterialIndex(TEXT("ThermalPulse"));
        if(Ring!=INDEX_NONE)WellLight=Body->CreateDynamicMaterialInstance(Ring);
    }
    if(Kind==ERealmKind::RunWall)
    {
        ConfigureShell(Shell,Side,true,false);
        Shell->SetWalkableSlopeOverride(FWalkableSlopeOverride(WalkableSlope_Unwalkable,0));
        Shell->CanCharacterStepUpOn=ECB_No;
    }
    Game=GetWorld()->GetAuthGameMode<ARealmGame>();
    if (Game) Game->Register(this);
    SetActorTickEnabled(IsThreat() || Kind==ERealmKind::TreeBridge || Kind==ERealmKind::Wind || Kind==ERealmKind::Rift || Kind==ERealmKind::Guide || Kind==ERealmKind::Beacon || Kind==ERealmKind::ThermalWell || Kind==ERealmKind::RunWall);
}
bool ARealmNode::Contains(const FVector& P,float Extra) const
{
    return (GetActorTransform().InverseTransformPosition(P).GetAbs()-Extent-FVector(Extra)).GetMax()<=0;
}
bool ARealmNode::Crosses(const FVector& From,const FVector& To) const
{
    auto T=GetActorTransform();
    auto A=T.InverseTransformPosition(From),B=T.InverseTransformPosition(To);
    return FMath::LineBoxIntersection(FBox(-Extent,Extent),A,B,B-A);
}
bool ARealmNode::IsThreat() const
{
    return IsSpring() || Kind==ERealmKind::Thorns;
}
FBoxSphereBounds ARealmNode::VisualBounds() const
{
    return ThreatRig ? ThreatRig->Bounds : Body->Bounds;
}
void ARealmNode::PoseThreat(float Charge,float Stun)
{
    if(!ThreatRig)return;
    if(Kind==ERealmKind::Lizard)
    {
        ThreatRig->SetMorphTarget(TEXT("GillFan"),Charge);
        ThreatRig->SetMorphTarget(TEXT("Recoil"),Stun);
    }
    if(Kind==ERealmKind::Spider)
        ThreatRig->SetMorphTarget(TEXT("SpringLoad"),FMath::Max(.48f*Charge,Stun));
    ThreatRig->SetScalarParameterValueOnMaterials(TEXT("Charge"),Charge);
    ThreatRig->SetScalarParameterValueOnMaterials(TEXT("Stunned"),Stun);
}
bool ARealmNode::IsSpring() const
{
    return Kind==ERealmKind::Spider || Kind==ERealmKind::Hound || Kind==ERealmKind::Lizard || Kind==ERealmKind::Lion;
}
bool ARealmNode::IsActive() const
{
    return Game && InRealm(Side,Game->Active) && (Prerequisite.IsNone() || Game->Has(Prerequisite));
}
bool ARealmNode::CanStrike() const
{
    return (IsThreat() && Attack!=EStrike::Stunned) || (Kind==ERealmKind::Valve && !Game->Has("ValveLock")) || (Kind==ERealmKind::Jammer && !Game->Has(Key));
}
void ARealmNode::Apply(bool Restore)
{
    if (!Game) return;
    bool Here=IsActive();
    if(Here && Kind==ERealmKind::RunWall)ShowWallOutline(false);
    if (bVisibleRealm && !Here) bEligible=false;
    if (Kind==ERealmKind::TreeBridge)
    {
        if (Game->Has(TEXT("ValveOpen")) && (Restore || (Here && Game->Walker() && FVector::DistSquared(Home,Game->Walker()->GetActorLocation())<FMath::Square(3500.))))
        {
            if (Restore) { bGrown=true; TreeProgress=1; bGrowing=false; }
            else if (!bGrown && !bGrowing) {bGrowing=true;Game->Sound("Grow",&Home);Game->FX->Emit("Growth",Home,FVector::UpVector);}
        }
        Body->SetRelativeScale3D(BaseScale*FVector(FMath::Max(.001f,TreeProgress),1,1));
        Body->SetRelativeLocation(BodyOffset*FVector(TreeProgress,1,1));
        Body->SetVisibility(TreeProgress>0);
        ConfigureShell(Shell,Side,bGrown,Here);
    }
    if (Kind==ERealmKind::Valve)
    {
        Body->SetRelativeRotation(BaseRotation+FRotator(0,0,Game->Has(TEXT("ValveOpen")) ? 85 : 0));
        Effect->SetVisibility(!Game->Has(TEXT("ValveLock")));
    }
    if (Kind==ERealmKind::Jammer) Effect->SetVisibility(!Game->Has(Key));
    if (IsThreat())
    {
        const bool Lane=ActorHasTag("LaneGuard");
        const bool Support=Lane ? Attack!=EStrike::Stunned : (Kind==ERealmKind::Spider && Attack==EStrike::Stunned) || (Kind==ERealmKind::Thorns && Attack!=EStrike::Stunned);
        ConfigureShell(Shell,Side,Support,Here);
    }
    
    SetActorHiddenInGame(!Here);
    if (Here!=bVisibleRealm) RealmVisibilityChanged(Here);
    bVisibleRealm=Here;
}
void ARealmNode::SetPhase(EStrike Phase,float Seconds)
{
    Attack=Phase; Clock=Seconds;
    if (Phase==EStrike::Windup) { ++AttackIndex; bEligible=IsActive(); }
    if (Phase==EStrike::Strike && IsActive() && (!ActorHasTag("LaneGuard") || (Game->Walker() && FVector::DistSquared(Home,Game->Walker()->GetActorLocation())<FMath::Square(1600.)))) Game->Sound(Kind==ERealmKind::Lizard ? "Vent" : "Strike",&Home,.7f);
    Effect->SetVisibility(Kind==ERealmKind::Thorns || Phase==EStrike::Strike || Phase==EStrike::Windup);
    if(ThreatRig)
    {
        if(Phase==EStrike::Idle || Phase==EStrike::Windup)PoseThreat(0,0);
        if(Phase==EStrike::Strike)PoseThreat(1,0);
    }
    else if(Kind==ERealmKind::Spider)
    {
        const int32 LampSlot=Body->GetMaterialIndex("HazardCoil");
        if(LampSlot!=INDEX_NONE)Body->SetMaterial(LampSlot,Phase==EStrike::Stunned ? SpringGlow : WarningGlow);
    }
    if(IsSpring() && IsActive() && Game->FX)
    {
        if(Phase==EStrike::Windup || Phase==EStrike::Strike)
        {
            const FVector At=Body->GetComponentLocation()+FVector(0,0,65);
            Game->FX->Emit(Kind==ERealmKind::Spider?"ArcBurst":Kind==ERealmKind::Lizard?"Growth":"Contact",At,(Game->Walker()?Game->Walker()->GetActorLocation()-At:FVector::UpVector).GetSafeNormal());
        }
    }
    if (Phase==EStrike::Windup && IsActive()) Game->Sound(Kind==ERealmKind::Hound ? "Hound" : Kind==ERealmKind::Lion ? "Lion" : Kind==ERealmKind::Lizard ? "Lizard" : "Spider",&Home);
    Apply();
}
void ARealmNode::ResetEncounter()
{
    if (!IsThreat()) return;
    SetActorLocation(Home);
    Body->SetRelativeLocation(BodyOffset);
    Body->SetRelativeRotation(BaseRotation); Body->SetRelativeScale3D(BaseScale);
    Effect->SetRelativeLocation(EffectOffset);Effect->SetRelativeScale3D(EffectScale);
    bEligible=false;
    if(ActorHasTag("LaneGuard")){++AttackIndex;SetPhase(EStrike::Strike,0);}
    else SetPhase(EStrike::Idle,.28f);
}
void ARealmNode::EmitCue(FName Clip, float Gain)
{
    if(Game && IsActive()) Game->Sound(Clip,&Home,Gain);
}
bool ARealmNode::Counter(ARealmWalker* Walker)
{
    if (!IsActive()) return false;
    if (Kind==ERealmKind::Valve && !Game->Has("ValveLock"))
    {
        Game->Mark("ValveLock"); Game->Say(TEXT("锁闩弹开了。再拉下泄压手柄。")); Apply();
    }
    else if (Kind==ERealmKind::Jammer && !Game->Has(Key))
    {
        Game->Mark(Key); Game->Say(TEXT("干扰声停了。护手重新显出对面的路。")); Apply();
    }
    else if (IsThreat() && Attack!=EStrike::Stunned)
    {
        bEligible=false; SetPhase(EStrike::Stunned,4);URealmEffects::Clear(Flow);URealmEffects::Clear(Leaves);
        if (Kind==ERealmKind::Spider) Game->Mark("SpiderCounter",false);
        if(Kind!=ERealmKind::Thorns) Body->SetRelativeScale3D(BaseScale);
    }
    else return false;
    Countered();return true;
}
bool ARealmNode::IsHazardousAt(const FVector& Point) const
{
    if (!IsActive() || Attack!=EStrike::Strike || !bEligible || Kind==ERealmKind::Thorns) return false;
    if (Kind==ERealmKind::Hound || Kind==ERealmKind::Lion)
        return FVector::DistSquared2D(Point,GetActorLocation())<FMath::Square(Kind==ERealmKind::Lion ? 220. : 135.) && FMath::Abs(Point.Z-GetActorLocation().Z)<180;
    if(ActorHasTag("LaneGuard"))
    {
        const FVector Gap=(Point-Shell->GetComponentLocation()).GetAbs()-Shell->GetScaledBoxExtent();
        return Gap.X<=40 && Gap.Y<=28 && Gap.Z<=62;
    }
    return Contains(Point,25);
}
void ARealmNode::ThreatStep(float RealDt,float LocalDt,ARealmWalker* Walker)
{
    if (Attack==EStrike::Stunned)
    {
        Clock-=RealDt;
        const float Fold=FMath::SmoothStep(0.f,.20f,4-Clock);
        const float Tremor=Clock<.8f ? FMath::Sin(Clock*34)*2.7f : 0;
        if(Kind==ERealmKind::Thorns)
        {
            Body->SetRelativeLocation(BodyOffset+FVector(0,-95*Fold,Tremor));
            Effect->SetRelativeLocation(EffectOffset+FVector(0,95*Fold,-Tremor));
            Body->SetRelativeScale3D(BaseScale*FVector(1,1-.64f*Fold,1-.26f*Fold));
            Effect->SetRelativeScale3D(EffectScale*FVector(1,1-.64f*Fold,1-.26f*Fold));
        }
        else
        {
            const float Recover=Clock<.8f ? FMath::SmoothStep(.0f,.8f,Clock) : 1.f;
            const float T=Fold*Recover;
            if(ThreatRig)PoseThreat(0,T);
            else if(Kind==ERealmKind::Spider)
            {
                Body->SetRelativeScale3D(BaseScale*FVector(1-.18f*T,1-.34f*T,1-.45f*T));
                Body->SetRelativeLocation(BodyOffset+FVector(0,0,Tremor));
            }
            else if(Kind==ERealmKind::Lizard)
            {
                Body->SetRelativeScale3D(BaseScale*FVector(1-.20f*T,1-.12f*T,1-.52f*T));
                Body->SetRelativeLocation(BodyOffset+FVector(43*T,0,-16*T+Tremor));
            }
            else
            {
                const bool Lion=Kind==ERealmKind::Lion;
                Body->SetRelativeRotation(BaseRotation+FRotator(Lion?17*T:0,0,(Lion?123.f:81.f)*T+Tremor));
                Body->SetRelativeLocation(BodyOffset+FVector(-23*T,16*T,34*T));
            }
        }
        const FBox Support=Shell->Bounds.GetBox();
        const bool InThorns=Kind==ERealmKind::Thorns && Support.Intersect(Walker->GetCapsuleComponent()->Bounds.GetBox());
        if(Clock<=0 && !(IsActive() && InThorns))ResetEncounter();
        return;
    }
    if(ActorHasTag("LaneGuard"))
    {
        const bool Here=IsActive();
        bEligible=Here;
        const float Half=Shell->GetScaledBoxExtent().Y-12;
        if(Here && FVector::DistSquared(Home,Walker->GetActorLocation())<FMath::Square(3500.))
        {
            const FLinearColor Tint=Kind==ERealmKind::Spider ? FLinearColor(1,.21,.035) : FLinearColor(1,.38,.065);
            const float Flicker=FMath::Sin(Game->Now()*18.+Home.X)*5.;
            const FVector A=Home+FVector(-20,-Half,-26+Flicker), B=Home+FVector(-20,Half,74-Flicker);
            Game->FX->Filament(Flow,FlowInk,A,B,Tint,Kind==ERealmKind::Spider?10.f:26.f,6.f);
            Game->FX->Filament(Leaves,FieldInk,Home+FVector(-22,-Half,78-Flicker),
                Home+FVector(-22,Half,-22+Flicker),Tint,Kind==ERealmKind::Spider?7.f:16.f,3.f);
            PoseThreat(.78f+.18f*FMath::Sin(Game->Now()*5.),0);
            if(IsHazardousAt(Walker->GetActorLocation()))Walker->Hurt(this,AttackIndex);
        }
        else {URealmEffects::Clear(Flow);URealmEffects::Clear(Leaves);}
        return;
    }
    if (Kind==ERealmKind::Thorns) return;
    Clock-=LocalDt;
    const bool Mobile=Kind==ERealmKind::Hound || Kind==ERealmKind::Lion;
    if (Attack==EStrike::Idle)
    {
        if (Clock<=0 && IsActive() && FMath::Abs(Home.Z-Walker->GetActorLocation().Z)<285 &&
            FVector::DistSquared(Home,Walker->GetActorLocation())<FMath::Square(Mobile ? 690. : 1150.) &&
            Walker->HasSight(VisualBounds().Origin,Side,this))
        {
            StrikeDir=(Walker->GetActorLocation()-GetActorLocation()).GetSafeNormal2D();
            if (Mobile) Body->SetWorldRotation(StrikeDir.Rotation()+BaseRotation);
            SetPhase(EStrike::Windup,Kind==ERealmKind::Lion ? 1.15f : .88f);
        }
        return;
    }
    if (Attack==EStrike::Windup)
    {
        const float Windup=1-FMath::Clamp(Clock,0.f,1.f);
        if(ThreatRig)
            PoseThreat(FMath::SmoothStep(0.f,1.f,1-Clock/.88f),0);
        else
        {
            Body->SetRelativeLocation(BodyOffset+FVector(0,0,-12*Windup));
            if(Kind==ERealmKind::Lizard)Body->SetRelativeScale3D(BaseScale*FVector(1,1+.13f*Windup,1+.17f*Windup));
        }
        if(Kind==ERealmKind::Hound)Body->SetRelativeRotation(Body->GetRelativeRotation()+FRotator(-Windup*LocalDt*6,0,0));
        Effect->SetRelativeScale3D(EffectScale*(.13f+.16f*FMath::Abs(FMath::Sin(Clock*16))));
        if (Clock<=0) { SetPhase(EStrike::Strike,Mobile ? .62f : 1.18f); Effect->SetRelativeScale3D(EffectScale); }
        return;
    }
    if (Attack==EStrike::Strike)
    {
        const auto Before=GetActorLocation();
        if (Mobile)
        {
            const FVector Next=Before+StrikeDir*(Kind==ERealmKind::Lion ? 950 : 1450)*LocalDt;
            FHitResult Hit; FCollisionQueryParams Q(SCENE_QUERY_STAT(RealmCharge),false,this);
            const bool Block=GetWorld()->SweepSingleByChannel(Hit,Before+FVector(0,0,75),Next+FVector(0,0,75),FQuat::Identity,ProbeFor(Side),FCollisionShape::MakeSphere(38),Q);
            const bool AtLip=FVector::DistSquared2D(Next,Home)>FMath::Square(215.);
            if (!Block && !AtLip) SetActorLocation(Next);
            const float Height=Kind==ERealmKind::Lion ? 175*FMath::Sin(PI*FMath::Clamp(1-Clock/.62f,0.f,1.f)) : 0;
            Body->SetRelativeLocation(BodyOffset+FVector(0,0,Height));
            if (Block || AtLip) Clock=0;
        }
        const bool Landing=Kind!=ERealmKind::Lion || Clock<.13f;
        if (Landing && IsHazardousAt(Walker->GetActorLocation())) Walker->Hurt(this,AttackIndex);
        if (Clock<=0) SetPhase(EStrike::Recovery,Mobile ? 2.5f : 1.7f);
        return;
    }
    if (Mobile) SetActorLocation(FMath::VInterpConstantTo(GetActorLocation(),Home,LocalDt,360));
    if(ThreatRig)PoseThreat(FMath::SmoothStep(1.22f,1.7f,Clock),0);
    Body->SetRelativeLocation(BodyOffset);
    if (Clock<=0 && (!Mobile || GetActorLocation().Equals(Home,6))) SetPhase(EStrike::Idle,.2f);
}
void ARealmNode::Advance(float RealDt,float LocalDt)
{
    auto* Walker=Game ? Game->Walker() : nullptr;
    if (!Walker || !Game->InPlay()) return;
    if(ActorHasTag("RailBreak"))
    {
        if(!IsActive() || FVector::DistSquared(Home,Walker->GetActorLocation())>FMath::Square(2400.))
        {URealmEffects::Clear(Flow);return;}
        Clock-=RealDt;
        const float Pulse=.5f+.5f*FMath::Sin(Game->Now()*14.f);
        Game->FX->Filament(Flow,FlowInk,Home-FVector(0,118,0),Home+FVector(0,118,0),
            FLinearColor(2.5f,.055f,.008f),2.f+Pulse*4.f,5.f);
        if(Clock<=0)
        {
            Game->FX->Emit("ArcBurst",Home+FVector(0,(AttackIndex++%2 ? 118 : -118),0),FVector::UpVector);
            Clock=.44f;
        }
        return;
    }
    if(Kind==ERealmKind::ThermalWell)
    {
        if(!IsActive())return;
        const float Time=GetWorld()->GetTimeSeconds();
        const float Cycle=Time*(2.f*PI/3.9f)-WellOrder*(2.f*PI/3.f);
        const float Charge=FMath::Pow(.5f+.5f*FMath::Cos(Cycle),2.f);
        if(Side==ERealmSide::Iron)
        {
            Body->SetRelativeRotation(BaseRotation+FRotator(0,FMath::Fmod(Time*94.f+WellOrder*87.f,360.f),0));
            if(WellLight)WellLight->SetScalarParameterValue(TEXT("ThermalCharge"),Charge);
        }
        else Body->SetRelativeScale3D(BaseScale*FVector(1,1,.24f+1.08f*Charge));
        return;
    }
    if(Kind==ERealmKind::Wind && Destination.Z>3000)
    {
        if(!IsActive() || FVector::DistSquared(Home,Walker->GetActorLocation())>FMath::Square(4200.))
        {URealmEffects::Clear(Flow);URealmEffects::Clear(Leaves);return;}
        const FVector Mouth=Home+EffectOffset;
        const FVector Crown=Home+FVector(240,95,Extent.Z-30);
        Game->FX->Filament(Flow,FlowInk,Mouth,Crown,FLinearColor(.34f,.88f,.73f),56.f,5.f);
        if(!IsValid(Leaves))Leaves=Game->FX->Emit("DriftingLeaves",FMath::Lerp(Mouth,Crown,.62),(Crown-Mouth).GetSafeNormal(),true);
        return;
    }
    if(Kind==ERealmKind::Guide || Kind==ERealmKind::Beacon)
    {
        if(!Game->FX)return;
        bool Beacon=Kind==ERealmKind::Beacon,Iron=Game->Active==ERealmSide::Iron;
        const bool BridgeVista=Beacon && !Game->Has("ReachedOldStreet");
        const FVector A=BridgeVista ? FVector(11200,2600,Iron ? 3690 : 4870) : Home;
        const FVector B=A+Destination*(BridgeVista ? .28f : 1.f);
        const bool Show=IsActive() && (Beacon || FVector::DistSquared(Walker->GetActorLocation(),FMath::ClosestPointOnSegment(Walker->GetActorLocation(),A,B))<FMath::Square(2800.));
        if(!Show){URealmEffects::Clear(Flow);URealmEffects::Clear(Leaves);return;}
        if(Beacon && !Iron)
        {
            const float Scale=BridgeVista ? .28f : 1.f;
            Game->FX->Filament(Flow,FlowInk,A-FVector(0,0,420*Scale),A+FVector(0,0,1700*Scale),
                FLinearColor(3.1f,1.25f,.20f),3350.f*Scale,6.f);
            if(!IsValid(Leaves))Leaves=Game->FX->Emit("Chime",A,FVector::UpVector,true);
            return;
        }
        const float Width=Beacon ? (BridgeVista ? 84.f : 420.f) : (Iron ? 7.f : 24.f);
        Game->FX->Filament(Flow,FlowInk,A,B,Iron?FLinearColor(.11,.78,1):FLinearColor(.96,.58,.17),Width,Beacon?4.f:Iron?0.f:5.f);
        if(!Iron && !IsValid(Leaves))Leaves=Game->FX->Emit("DriftingLeaves",A+(B-A)*.20,(B-A).GetSafeNormal(),true);
        if(Iron)URealmEffects::Clear(Leaves);
        return;
    }
    if (IsThreat()) ThreatStep(RealDt,LocalDt,Walker);
    else if (Kind==ERealmKind::TreeBridge)
    {
        if (!bGrown && !bGrowing && bVisibleRealm && Game->Has("ValveOpen")) Apply();
        if (bGrowing)
        {
            TreeProgress=FMath::Min(1.f,TreeProgress+LocalDt*.55f);
            if(FMath::FloorToInt(TreeProgress*7)!=FMath::FloorToInt((TreeProgress-LocalDt*.55f)*7))
            {const FVector Tip=Home+FVector(2000*TreeProgress,0,45);Game->FX->Emit("CurrentLeaf",Tip,FVector(.5,0,1));Game->FX->Emit("Growth",Tip,FVector::UpVector);}
            bGrown=TreeProgress>=1; bGrowing=!bGrown; Apply();
        }
    }
    else if (Kind==ERealmKind::Wind && IsActive()) Effect->AddLocalRotation(FRotator(0,LocalDt*40,0));
    else if (Kind==ERealmKind::Rift && Game->EndingStart>0)
    {
        const float T=FMath::Clamp((Game->Now()-Game->EndingStart-1.8)/3.2,0.,1.);
        Body->SetRelativeLocation(BodyOffset+FVector(310*T,0,0)); Body->SetRelativeRotation(BaseRotation+FRotator(-18*(1-T),0,0));
    }
}
void ARealmNode::ShowWallOutline(bool Show)
{
    if(Show==!WallOutline.IsEmpty())return;
    if(!Show)
    {
        for(auto& Line:WallOutline)URealmEffects::Clear(Line);
        WallOutline.Reset();WallInk.Reset();return;
    }
    const auto T=GetActorTransform();
    const FVector Corners[]={T.TransformPosition(FVector(-Extent.X,0,-Extent.Z)),T.TransformPosition(FVector(Extent.X,0,-Extent.Z)),
        T.TransformPosition(FVector(Extent.X,0,Extent.Z)),T.TransformPosition(FVector(-Extent.X,0,Extent.Z))};
    const FLinearColor Tint=Side==ERealmSide::Iron ? FLinearColor(.15,.80,.91) : FLinearColor(1.35,.67,.22);
    WallOutline.SetNum(4);WallInk.SetNum(4);
    for(int32 I=0;I<4;++I)Game->FX->Filament(WallOutline[I],WallInk[I],Corners[I],Corners[(I+1)%4],Tint,8.f,0.f);
}

void ARealmNode::Tick(float Dt)
{
    Super::Tick(Dt);
    if(Kind==ERealmKind::RunWall)
    {
        auto* W=Game ? Game->Walker() : nullptr;
        bool Show=false;
        if(W && Game->InPlay() && !IsActive())
        {
            const FVector P=GetActorTransform().InverseTransformPosition(W->GetActorLocation());
            Show=FBox(FVector(-Extent.X,0,-Extent.Z),FVector(Extent.X,0,Extent.Z)).ComputeSquaredDistanceToPoint(P)<=FMath::Square(2800.);
        }
        ShowWallOutline(Show);return;
    }
    if (!Game || !Game->InPlay()) return;
    const float Real=GetWorld()->GetDeltaSeconds();
    const double End=Game->Now(), Start=End-Real;
    const float Slowed=float(FMath::Max(0.,FMath::Min(End,Game->SlowUntil)-FMath::Max(Start,Game->SlowUntil-.5)));
    const float Local=Real-.25f*Slowed;
#if !UE_BUILD_SHIPPING
    LocalElapsed+=Local;LastTickEnd=End;
#endif
    Advance(Real,Local);
    CustomTimeDilation=Game->SlowUntil>End ? .75f : 1.f;
}
float ARealmNode::RailDistance(const FVector& P) const
{
    return Track->GetDistanceAlongSplineAtLocation(P,ESplineCoordinateSpace::World);
}
void ARealmNode::Use(ARealmWalker* Walker)
{
    if (!IsActive() || !Game->InPlay()) return;
    if (Kind==ERealmKind::Valve)
    {
        if (Game->Has("ValveOpen")) {Game->Say(TEXT("阀门已经泄压。去看另一界的谷底。"));return;}
        if (!Game->Has("ValveLock")) {Game->Say(TEXT("手柄被带电锁闩扣住。靠近锁芯，按鼠标左键放出脉冲。"));return;}
        Game->Mark("ValveOpen"); Game->Sound("Vent",&Home); Game->Say(TEXT("热流下去了。护手另一侧传来木头开裂的声音。")); Apply();
    }
    else if (Kind==ERealmKind::Evidence)
    {
        Game->Mark(Key); Game->Sound("Page",&Home); Game->Say(Inscription,9);
        if(!Destination.IsNearlyZero()){Walker->Inspect(Home+Destination);Game->LookoutUntil=Game->Now()+2.5;Game->Sound(Side==ERealmSide::Cloud ? "Bell" : "Vent",&Home,.72f);}
    }
    else if (Kind==ERealmKind::Finale) Game->EndJourney();
}

void ARealmNode::EndPlay(const EEndPlayReason::Type Reason)
{
    URealmEffects::Clear(Flow);URealmEffects::Clear(Leaves);
    ShowWallOutline(false);
    Super::EndPlay(Reason);
}
