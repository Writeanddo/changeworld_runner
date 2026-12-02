#include "RealmWalker.h"
#include "RealmGame.h"
#include "Camera/CameraComponent.h"
#include "Components/StaticMeshComponent.h"

namespace
{
// Fast compression followed by two decaying modes. The return has no bounce past rest.
float ContactStroke(float Age,float Attack,float Recovery)
{
    if(Age<0.f || Age>=Attack+Recovery)return 0.f;
    if(Age<Attack)return FMath::SmoothStep(0.f,Attack,Age);
    const float U=(Age-Attack)/Recovery;
    const float E=FMath::Exp(-6.f*U);
    constexpr float End=.00495136f; // 2*exp(-6) - exp(-12)
    return (E*(2.f-E)-End)/(1.f-End);
}
}

float ARealmWalker::LandingCompression() const
{
    return ContactStroke(Game()->Now()-LandTime,.05f,.14f);
}

void ARealmWalker::WallContact()
{
    WallContactTime=Game()->Now();
    WallContactSide=FMath::Sign(FVector::DotProduct(Move()->WallNormal,GetActorRightVector()));
    Striding=true;StrideDistance=0;
    const bool Played=Game()->Sound("WallSlap",nullptr,.82f,Game()->Active==ERealmSide::Iron?1.05f:.94f);
    Move()->RecordAction("WallContact",Played ? FName("WallSlap") : NAME_None);
}

void ARealmWalker::UpdateStride(float Dt,const FVector& Displacement,const FVector& OldVelocity)
{
    auto* G=Game();auto* M=Move();
    if(!G || !G->InPlay() || Dt<=0.f)return;
    const bool Wall=M->CustomMovementMode==WallRunning;
    const float Speed=M->Velocity.Size2D();
    BrakeLoad=M->IsMovingOnGround() && !M->InSlide ?
        FMath::Clamp(float(OldVelocity.Size2D()-Speed)/(9400.f*Dt),0.f,1.f) : 0.f;
    if((!Wall && (!M->IsMovingOnGround() || M->InSlide)) || Speed<35.f)
    {
        Striding=false;return;
    }
    const float Length=Wall ? 155.f : 195.f;
    if(!Striding)
    {
        Striding=true;
        // The landing itself supplies the first beat; a standing start plants the foot promptly.
        StrideDistance=G->Now()-LandTime<.12 ? 0.f : Length-30.f;
    }
    if(G->Now()==LandTime || (Wall && G->Now()==WallContactTime))return;
    StrideDistance+=Wall ? FMath::Abs(FVector::DotProduct(Displacement,M->WallTangent)) : Displacement.Size2D();
    while(StrideDistance>=Length)
    {
        StrideDistance-=Length;LeftFoot=!LeftFoot;
        const bool Iron=G->Active==ERealmSide::Iron;
        const FName Cue=Iron ? (LeftFoot?"StepIron1":"StepIron2") :
            Wall ? (LeftFoot?"StepWood1":"StepWood2") : (LeftFoot?"StepStone1":"StepStone2");
        const float Force=FMath::GetMappedRangeValueClamped(FVector2D(150,1000),FVector2D(.36,.68),Speed);
        const bool Played=G->Sound(Cue,nullptr,Force*(LeftFoot?1.04f:.96f),LeftFoot?1.035f:.965f);
        M->RecordAction(Wall?"WallStep":"Footstep",Played ? Cue : NAME_None);
    }
}

void ARealmWalker::UpdateHandPose(float Dt)
{
    auto* G=Game();auto* M=Move();const double Now=G->Now();
    const bool Wall=M->CustomMovementMode==WallRunning;
    const float Phase=PI*((LeftFoot?1.f:0.f)+StrideDistance/(Wall?155.f:195.f));
    const float Swing=(Striding && G->bShakes) ? FMath::Clamp(float(GetVelocity().Size2D())/760.f,0.f,1.f) : 0.f;
    const float Across=FMath::Sin(Phase)*Swing, Up=FMath::Sin(2.f*Phase)*Swing;
    const float Fall=M->IsFalling() ? FMath::Clamp(float(-M->Velocity.Z)/850.f,0.f,1.f) : 0.f;
    const float WallReach=-WallLean/4.5f;
    const bool Pull=M->IsPulling() && IsValid(M->Target);
    const FVector Pin=Pull ? Camera->GetComponentQuat().UnrotateVector((M->Target->Home-Camera->GetComponentLocation()).GetSafeNormal()) : FVector::ZeroVector;
    const float Tension=Pull ? FMath::Min(1.f,M->Elapsed/URealmMovement::ShotTime) : 0.f;
    const float Shiver=(Pull && M->Latched && G->bShakes) ? .13f*FMath::Sin(M->Elapsed*123.f) : 0.f;
    const FVector Rest(.45f*Across+1.9f*BrakeLoad-1.5f*SlidePose+5.8f*Tension,
        1.1f*Across+2.3f*WallReach+2.6f*SlidePose+Pin.Y*1.5f+Shiver,.9f*Up+.85f*Fall-2.2f*SlidePose+1.3f*FMath::Abs(WallReach));
    const FVector Angles(1.6f*Up-2.8f*BrakeLoad+2.2f*Fall-9.f*SlidePose+Pin.Z*9.f,
        1.1f*Across+4.f*WallReach+19.f*SlidePose+Pin.Y*13.f,29.f*SlidePose+4.f*WallReach-5.f*Tension);
    FMath::SpringDamper(HandOffset,HandRate,Rest,FVector::ZeroVector,Dt,11.f,.92f);
    FMath::SpringDamper(HandAngles,HandAngularRate,Angles,FVector::ZeroVector,Dt,11.f,.92f);

    const float Lift=ContactStroke(Now-JumpTime,.045f,.22f);
    const float Push=ContactStroke(Now-LastPulse,.034f,.18f);
    const float Twist=ContactStroke(Now-LastShift,.034f,.13f);
    const float Latch=ContactStroke(Now-HookTime,.038f,.13f);
    const float Slap=ContactStroke(Now-WallContactTime,.027f,.105f);
    const float Hit=ContactStroke(Now-PulseHitTime,.012f,.023f);
    const float Land=LandingCompression();
    FVector Offset=HandOffset+FVector(1.6f*Lift+9.5f*Push-.85f*Hit+.9f*Latch,
        -.8f*WallContactSide*Slap,2.2f*Lift-2.8f*Land+1.3f*Push+.55f*Slap);
    if(G->bShakes)
        Offset+=Camera->GetComponentQuat().UnrotateVector(FVector::DownVector*(LandingDepth*Land));
    const FRotator Rotation(8.f+HandAngles.X+4.f*Lift+5.f*Push+2.f*Hit-2.f*Land,
        36.f+HandAngles.Y+1.4f*Latch,31.f+HandAngles.Z+7.f*Twist-2.f*Hit);
    Gauntlet->SetRelativeLocationAndRotation(FVector(31.4,-17.05,-11.95)+Offset,Rotation);
}
