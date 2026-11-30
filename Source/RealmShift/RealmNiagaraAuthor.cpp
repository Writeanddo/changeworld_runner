#if WITH_EDITOR
#include "NiagaraSystem.h"
#include "NiagaraEmitterHandle.h"
#include "NiagaraSpriteRendererProperties.h"
#include "Stateless/NiagaraStatelessEmitter.h"
#include "Stateless/Modules/NiagaraStatelessModule_InitializeParticle.h"
#include "Stateless/Modules/NiagaraStatelessModule_AddVelocity.h"
#include "Stateless/Modules/NiagaraStatelessModule_ShapeLocation.h"
#include "Stateless/Modules/NiagaraStatelessModule_SpriteRotationRate.h"
#include "HAL/IConsoleManager.h"
#include "UObject/UnrealType.h"

namespace
{
struct FSpritePass
{
    const TCHAR* Name;
    const TCHAR* Surface;
    int Count;
    float Life, Width, Height, Speed, Cone, Spin;
    bool Loop, Beam;
};
void AuthorRealmParticles()
{
    const FSpritePass Passes[]={
        {TEXT("Filament"),TEXT("Filament"),1,2,20,20,0,0,0,true,true},
        {TEXT("CurrentLeaf"),TEXT("LeafFlight"),17,.70f,10,15,810,66,330,false,false},
        {TEXT("ArcBurst"),TEXT("ForkedArc"),15,.31f,35,110,1240,62,30,false,false},
        {TEXT("MagneticWave"),TEXT("FluxRing"),1,.37f,205,205,1160,0,0,false,false},
        {TEXT("PressureFront"),TEXT("AirLens"),1,.48f,235,235,1040,0,0,false,false},
        {TEXT("AirSpiral"),TEXT("AirSpiral"),7,.49f,129,110,895,25,260,false,false},
        {TEXT("Contact"),TEXT("HotSpark"),10,.34f,2.7f,14,210,130,40,false,false},
        {TEXT("Growth"),TEXT("Vapour"),12,1.45f,115,170,112,62,29,false,false},
        {TEXT("Chime"),TEXT("Chime"),1,3.0f,5800,2850,0,0,0,true,false},
        {TEXT("DriftingLeaves"),TEXT("LeafFlight"),6,1.9f,8,13,170,22,140,true,false},
        {TEXT("Rain"),TEXT("Rain"),64,.75f,1.9f,36,880,6,0,true,false}
    };
    for(const FSpritePass& P:Passes)
    {
        const FString Path=FString(TEXT("/Game/City/FX/NS_"))+P.Name;
        auto* S=LoadObject<UNiagaraSystem>(nullptr,*Path);
        if(!S || S->GetEmitterHandles().Num()!=1){UE_LOG(LogTemp,Error,TEXT("Particle asset missing %s"),*Path);continue;}
        auto* E=S->GetEmitterHandle(0).GetStatelessEmitter();
        if(!E){UE_LOG(LogTemp,Error,TEXT("Expected lightweight emitter %s"),*Path);continue;}
        auto* Init=CastChecked<UNiagaraStatelessModule_InitializeParticle>(E->GetModule(UNiagaraStatelessModule_InitializeParticle::StaticClass()));
        for(UNiagaraStatelessModule* M:E->GetModules())
        {
            const FString N=M->GetClass()->GetName();
            M->SetIsModuleEnabled(M==Init || N.Contains(TEXT("SolveVelocitiesAndForces")));
        }
        Init->LifetimeDistribution.InitConstant(P.Life);
        Init->SpriteSizeDistribution.InitConstant(FVector2f(P.Width,P.Height));
        const FString PassName=P.Name;
        if(P.Count>1 && PassName!="Rain")Init->SpriteRotationDistribution.InitRange(-165.f,165.f);
        if(PassName=="Rain" || PassName=="DriftingLeaves")
        {
            if(auto* Shape=Cast<UNiagaraStatelessModule_ShapeLocation>(E->GetModule(UNiagaraStatelessModule_ShapeLocation::StaticClass())))
            {
                Shape->SetIsModuleEnabled(true);Shape->ShapePrimitive=ENSM_ShapePrimitive::Box;
                Shape->BoxSize.InitConstant(PassName=="Rain" ? FVector3f(680,1330,290) : FVector3f(260,145,80));
            }
        }
        if(auto* V=Cast<UNiagaraStatelessModule_AddVelocity>(E->GetModule(UNiagaraStatelessModule_AddVelocity::StaticClass()));V && P.Speed>0)
        {
            V->SetIsModuleEnabled(true);V->VelocityType=ENSM_VelocityType::InCone;V->ConeRotationType=ENSM_ConeRotationType::Direction;
            V->ConeDirection.InitConstant(FVector3f::XAxisVector);
            V->ConeAngle=P.Cone;V->ConeVelocityDistribution.InitRange(P.Speed*.68f,P.Speed*1.12f);
        }
        if(auto* R=Cast<UNiagaraStatelessModule_SpriteRotationRate>(E->GetModule(UNiagaraStatelessModule_SpriteRotationRate::StaticClass()));R && P.Spin>0)
        {R->SetIsModuleEnabled(true);R->RotationRateDistribution.InitRange(-P.Spin,P.Spin);}
        auto* Spawn=E->GetSpawnInfoByIndex(0);
        if(!Spawn)Spawn=&E->AddSpawnInfo();
        Spawn->Type=ENiagaraStatelessSpawnInfoType::Burst;Spawn->Amount.InitConstant(P.Count);Spawn->SpawnTime=0;Spawn->bEnabled=true;
        auto* State=FindFProperty<FStructProperty>(E->GetClass(),TEXT("EmitterState"))->ContainerPtrToValuePtr<FNiagaraEmitterStateData>(E);
        State->LoopBehavior=P.Loop ? ENiagaraLoopBehavior::Infinite : ENiagaraLoopBehavior::Once;
        State->LoopDuration.InitConstant(P.Loop && !P.Beam ? P.Life*.56f : P.Life);
        auto* Sprite=CastChecked<UNiagaraSpriteRendererProperties>(E->GetRenderers()[0]);
        Sprite->Material=LoadObject<UMaterialInterface>(nullptr,*(FString(TEXT("/Game/City/FX/M_"))+P.Surface));
        if(!Sprite->Material){UE_LOG(LogTemp,Error,TEXT("Missing particle material %s"),P.Surface);continue;}
        if(P.Beam)
        {
            FNiagaraVariable V(FNiagaraTypeDefinition(UMaterialInterface::StaticClass()),TEXT("User.Surface"));
            S->GetExposedParameters().AddParameter(V,false);Sprite->MaterialUserParamBinding.Parameter=V;
        }
        const float Radius=P.Beam ? 3000.f : FMath::Max(P.Width+P.Speed*P.Life,400.f);
        const FBox Bounds(FVector(-Radius),FVector(Radius));
        *FindFProperty<FStructProperty>(E->GetClass(),TEXT("FixedBounds"))->ContainerPtrToValuePtr<FBox>(E)=Bounds;
        S->SetFixedBounds(Bounds);E->PostEditChange();S->PostEditChange();S->RequestCompile(true);S->WaitForCompilationComplete(false,false);S->MarkPackageDirty();
        UE_LOG(LogTemp,Display,TEXT("REALM_PARTICLES_READY %s"),P.Name);
    }
}
FAutoConsoleCommand BuildParticles(TEXT("Realm.AuthorParticles"),TEXT("Compile city Niagara emitters."),FConsoleCommandDelegate::CreateStatic(&AuthorRealmParticles));
}
#endif
