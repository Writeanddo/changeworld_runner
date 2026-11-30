#include "RealmEffects.h"
#include "NiagaraComponent.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"
#include "Materials/MaterialInstanceDynamic.h"

void URealmEffects::Load()
{
    for(const TCHAR* Key:{TEXT("Filament"),TEXT("CurrentLeaf"),TEXT("ArcBurst"),TEXT("MagneticWave"),TEXT("PressureFront"),TEXT("AirSpiral"),TEXT("Contact"),TEXT("Growth"),TEXT("Chime"),TEXT("DriftingLeaves"),TEXT("Rain")})
    {
        const FString Path=FString(TEXT("/Game/City/FX/NS_"))+Key;
        Systems.Add(Key,LoadObject<UNiagaraSystem>(nullptr,*Path));
    }
    ThreadMaterial=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/City/FX/M_Filament"));
}
UNiagaraComponent* URealmEffects::Emit(FName Name,const FVector& P,const FVector& Direction,bool Persistent)
{
    auto* Asset=Systems.FindRef(Name).Get();if(!Asset)return nullptr;
    return UNiagaraFunctionLibrary::SpawnSystemAtLocation(GetOuter(),Asset,P,Direction.Rotation(),FVector::OneVector,!Persistent,true,ENCPoolMethod::None,false);
}
void URealmEffects::Clear(TObjectPtr<UNiagaraComponent>& FX)
{
    if(IsValid(FX))FX->DestroyComponent();FX=nullptr;
}
void URealmEffects::Filament(TObjectPtr<UNiagaraComponent>& FX,TObjectPtr<UMaterialInstanceDynamic>& Ink,
    const FVector& A,const FVector& B,const FLinearColor& Color,float Width,float Pattern)
{
    const FVector Mid=(A+B)*.5;
    if(!IsValid(FX))
    {
        FX=Emit("Filament",Mid,FVector::ForwardVector,true);if(!FX || !ThreadMaterial)return;
        Ink=UMaterialInstanceDynamic::Create(ThreadMaterial,FX);
        FX->SetVariableMaterial(TEXT("User.Surface"),Ink);FX->ReinitializeSystem();
    }
    if(!Ink)return;
    FX->SetWorldLocation(Mid);
    const FVector Half=(B-A)*.5;
    FX->SetSystemFixedBounds(FBox(-Half.GetAbs()-FVector(Width+25),Half.GetAbs()+FVector(Width+25)));
    Ink->SetVectorParameterValue(TEXT("Start"),FLinearColor(A.X,A.Y,A.Z,1));
    Ink->SetVectorParameterValue(TEXT("Finish"),FLinearColor(B.X,B.Y,B.Z,1));
    Ink->SetVectorParameterValue(TEXT("Tint"),Color);
    Ink->SetScalarParameterValue(TEXT("Width"),Width);Ink->SetScalarParameterValue(TEXT("Pattern"),Pattern);
}
