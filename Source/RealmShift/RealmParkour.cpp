#include "RealmWalker.h"
#include "RealmGame.h"
#include "RealmEffects.h"
#include "Components/CapsuleComponent.h"
#include "Components/AudioComponent.h"
#include "Kismet/GameplayStatics.h"
#include "NiagaraComponent.h"

void URealmMovement::RecordAction(FName Name,FName Cue)
{
    ++EventSerial;
    ActionHistory[EventSerial%ActionHistorySize]={Name,Target ? Target->Key : NAME_None,Velocity,Cue,UpdatedComponent->GetComponentLocation(),Elapsed,uint8(MovementMode)};
}

void URealmMovement::StartSlide()
{
    if(!CastChecked<ARealmWalker>(CharacterOwner)->Game()->Has("SlideWall") || InSlide || !IsMovingOnGround())return;
    const double Speed=Velocity.Size2D();
    auto* W=CastChecked<ARealmWalker>(CharacterOwner);
    SlideDirection=Speed>1. ? Velocity.GetSafeNormal2D() : W->GetActorForwardVector();
    InSlide=true;SlideQueued=false;SlideStart=GetWorld()->GetTimeSeconds();
    SlideEntrySpeed=Speed;LowSlide=Speed<420.;SlideTravelled=Speed>1.;
    auto* Cap=W->GetCapsuleComponent();
    const float Lower=Cap->GetUnscaledCapsuleHalfHeight()-54.f;
    Cap->SetCapsuleHalfHeight(54.f);
    MoveUpdatedComponent(-FVector::UpVector*Lower,UpdatedComponent->GetComponentQuat(),false);
    bForceNextFloorCheck=true;
    const bool Iron=W->Game()->Active==ERealmSide::Iron;
    if(SlideTravelled)SkidVoice=UGameplayStatics::SpawnSound2D(W,W->Game()->Clips.FindRef(Iron ? "SkidMetal" : "SkidStone"),.72f*W->Game()->Volume);
    if(SkidVoice.IsValid())
        SkidVoice->OnAudioFinishedNative.AddWeakLambda(this,[this](UAudioComponent*) {RecordAction("SkidQuiet");});
    SlideContact();
    RecordAction("Slide",SkidVoice.IsValid() ? FName(Iron ? "SkidMetal" : "SkidStone") : NAME_None);
}

void URealmMovement::SlideContact()
{
    if(Velocity.SizeSquared2D()<FMath::Square(120.))return;
    auto* W=CastChecked<ARealmWalker>(CharacterOwner);
    const bool Iron=W->Game()->Active==ERealmSide::Iron;
    const FVector Edge=W->GetActorLocation()+SlideDirection*185.+W->GetActorRightVector()*54.
        -FVector::UpVector*W->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
    NextSlideContact=GetWorld()->GetTimeSeconds()+.085;
    FHitResult Floor;
    if(!GetWorld()->LineTraceSingleByChannel(Floor,Edge+FVector::UpVector*34.,Edge-FVector::UpVector*42.,
        ProbeFor(W->Game()->Active),FCollisionQueryParams(SCENE_QUERY_STAT(SkidSurface),false,W)) || !IsWalkable(Floor))return;
    if(auto* FX=W->Game()->FX->Emit(Iron ? "Contact" : "AirSpiral",Floor.ImpactPoint+Floor.ImpactNormal*10.,
        (SlideDirection+Floor.ImpactNormal*.65).GetSafeNormal()))
        FX->SetWorldScale3D(FVector(Iron ? .64 : .20));
}

bool URealmMovement::CanStandFromSlide() const
{
    const auto* W=CastChecked<ARealmWalker>(CharacterOwner);
    const auto* Cap=W->GetCapsuleComponent();
    const FVector Stand=Cap->GetComponentLocation()+FVector::UpVector*(88.f-Cap->GetScaledCapsuleHalfHeight());
    return !GetWorld()->OverlapBlockingTestByChannel(Stand,FQuat::Identity,ProbeFor(W->Game()->Active),
        FCollisionShape::MakeCapsule(Cap->GetScaledCapsuleRadius()-.5f,87.5f),FCollisionQueryParams(SCENE_QUERY_STAT(SlideExit),false,W));
}

void URealmMovement::EndSlide()
{
    if(!InSlide)return;
    InSlide=false;
    if(SkidVoice.IsValid())SkidVoice->FadeOut(.040f,0.f);
    SkidVoice.Reset();StartCoast();
    RecordAction("SlideEnd");
}

void URealmMovement::SlideJump()
{
    auto* W=CastChecked<ARealmWalker>(CharacterOwner);
    const FVector Forward=W->GetControlRotation().Vector().GetSafeNormal2D();
    FVector Direction=Forward;
    if(const auto* PC=Cast<APlayerController>(W->GetController()))
    {
        const int Along=int(PC->IsInputKeyDown(EKeys::W))-int(PC->IsInputKeyDown(EKeys::S));
        const int Across=int(PC->IsInputKeyDown(EKeys::D))-int(PC->IsInputKeyDown(EKeys::A));
        if(Along || Across)Direction=(Forward*Along+FVector::CrossProduct(FVector::UpVector,Forward)*Across).GetSafeNormal2D();
    }
    const double Speed=FMath::Clamp(Velocity.Size2D()+220.,1080.,1160.);
    EndSlide();SetMovementMode(MOVE_Falling);
    Velocity=Direction*Speed;Velocity.Z=620;VariableJump=SlideLeap=true;JumpCut=false;TakeoffCarry=Speed;
    W->BufferedUntil=W->EdgeUntil=-1;W->JumpTime=W->Game()->Now();
    W->Game()->Sound("JumpKick",nullptr,.78f,.93f);RecordAction("SlideJump");
}

void URealmMovement::SetPostLandedPhysics(const FHitResult& Hit)
{
    const FVector Incoming=Velocity;
    SlideLeap=false;WallCoyoteUntil=-1;
    Super::SetPostLandedPhysics(Hit);
    if((SlideHeld || SlideQueued) && IsMovingOnGround())
    {
        Velocity.X=Incoming.X;Velocity.Y=Incoming.Y;StartSlide();
    }
    auto* W=CastChecked<ARealmWalker>(CharacterOwner);
    if(IsMovingOnGround() && W->BufferedUntil>=W->Game()->Now())
    {
        if(InSlide)SlideJump();else W->KickOff();
    }
}

void URealmMovement::UpdateCharacterStateBeforeMovement(float Dt)
{
    Super::UpdateCharacterStateBeforeMovement(Dt);
    if(!IsMovingOnGround())EndSlide();
    else if(SlideQueued)StartSlide();
    if((IsMovingOnGround() || IsFalling()) && !InSlide && Velocity.Size2D()>700)Mantle();
    auto* Cap=CharacterOwner->GetCapsuleComponent();
    const float Old=Cap->GetUnscaledCapsuleHalfHeight(),Wanted=InSlide ? 54.f : 88.f;
    if(Old==Wanted)return;
    float Height=FMath::Lerp(Old,Wanted,1.f-FMath::Exp(-Dt*(InSlide ? 38.f : 19.f)));
    if(FMath::Abs(Height-Wanted)<.25f)Height=Wanted;
    const FVector Lift=FVector::UpVector*(Height-Old);
    if(Height>Old)
    {
        const auto* W=CastChecked<ARealmWalker>(CharacterOwner);
        FCollisionQueryParams Q(SCENE_QUERY_STAT(SlideHeadroom),false,W);
        if(GetWorld()->OverlapBlockingTestByChannel(Cap->GetComponentLocation()+Lift,FQuat::Identity,ProbeFor(W->Game()->Active),
            FCollisionShape::MakeCapsule(Cap->GetUnscaledCapsuleRadius()-.5f,Height-.5f),Q))return;
    }
    if(Height<Old)Cap->SetCapsuleHalfHeight(Height);
    MoveUpdatedComponent(Lift,UpdatedComponent->GetComponentQuat(),false);
    if(Height>Old)Cap->SetCapsuleHalfHeight(Height);
    bForceNextFloorCheck=true;
}

bool URealmMovement::TryWallRun()
{
    auto* W=CastChecked<ARealmWalker>(CharacterOwner);
    if(!W->Game() || !W->Game()->Has("SlideWall") || Velocity.Size2D()<370)return false;
    const FVector P=UpdatedComponent->GetComponentLocation(),Direction=Velocity.GetSafeNormal2D();
    for(ARealmNode* N:W->Game()->Nodes)
    {
        if(!IsValid(N) || N->Kind!=ERealmKind::RunWall || !N->IsActive() || (LastWall==N && W->Game()->Now()<WallLockUntil))continue;
        const FVector Local=N->GetTransform().InverseTransformPosition(P);
        const float Distance=Local.Y*N->Destination.Y;
        const float Radius=W->GetCapsuleComponent()->GetScaledCapsuleRadius();
        const double Along=Local.X*FMath::Sign(FVector::DotProduct(Direction,N->GetActorForwardVector()));
        const double Lead=16.;
        if(Along < -N->Extent.X-Lead || Along>N->Extent.X+3 || FMath::Abs(Local.Z)>N->Extent.Z ||
            Distance<Radius-3 || Distance>Radius+48)continue;
        const FVector Normal=N->GetActorRightVector()*N->Destination.Y;
        const float Approach=-FVector::DotProduct(Direction,Normal);
        const bool Relay=LastWall.IsValid() && LastWall!=N && W->Game()->Now()<=WallCoyoteUntil &&
            FVector::DotProduct(WallNormal,Normal)>.98 && FMath::Abs(FVector::DotProduct(LastWall->Home-N->Home,Normal))<8.;
        if((!Relay && Approach<-.025f) || FMath::Abs(FVector::DotProduct(Velocity,N->GetActorForwardVector()))<360.)continue;
        WallNormal=Normal;WallTangent=N->GetActorForwardVector()*FMath::Sign(FVector::DotProduct(Direction,N->GetActorForwardVector()));
        EndSlide();Target=N;RecordAction("WallApproach");
        WallEntryVertical=FMath::Clamp(Velocity.Z*.45,-110.,125.);
        WallVerticalSpeed=WallEntryVertical;WallIdleTime=0;
        if(!Relay)WallSpeed=FMath::Clamp(Velocity.Size2D(),960.,1040.);
        Elapsed=0;RailSequence=false;WallCoyoteUntil=-1;
        SetMovementMode(MOVE_Custom,WallRunning);Velocity=WallTangent*WallSpeed+FVector::UpVector*WallVerticalSpeed;
        VariableJump=SlideLeap=false;TakeoffCarry=0;
        if(Relay)RecordAction("WallRelay");else W->WallContact();
        RecordAction("WallRun");return true;
    }
    return false;
}

void URealmMovement::WallKick()
{
    auto* W=CastChecked<ARealmWalker>(CharacterOwner);
    const FVector Look=W->GetControlRotation().Vector().GetSafeNormal2D();
    const double Out=490.+30.*FVector::DotProduct(Look,WallNormal);
    const double Along=FMath::Clamp(double(WallSpeed)-65.,915.,960.);
    Release();WallCoyoteUntil=-1;
    Velocity=WallTangent*Along+WallNormal*Out;Velocity.Z=635;VariableJump=true;JumpCut=false;TakeoffCarry=Velocity.Size2D();
    W->JumpTime=W->Game()->Now();W->BufferedUntil=W->EdgeUntil=-1;
    RecordAction("WallKick");W->Game()->Sound("JumpKick",nullptr,.68f,1.06f);
}

void URealmMovement::HandleImpact(const FHitResult& Hit,float TimeSlice,const FVector& MoveDelta)
{
    Super::HandleImpact(Hit,TimeSlice,MoveDelta);
    if(IsFalling() && Cast<ARealmNode>(Hit.GetActor()) && TryWallRun())return;
    if((IsFalling() || IsMovingOnGround()) && Velocity.Size2D()>500 && Hit.ImpactNormal.Z<.2
        && FVector::DotProduct(Velocity.GetSafeNormal2D(),-Hit.ImpactNormal)>.65)
        Mantle();
}
