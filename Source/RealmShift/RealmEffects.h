#pragma once
#include "CoreMinimal.h"
#include "UObject/Object.h"
#include "RealmEffects.generated.h"
class UNiagaraSystem;
class UNiagaraComponent;
class UMaterialInterface;
class UMaterialInstanceDynamic;

UCLASS()
class URealmEffects : public UObject
{
    GENERATED_BODY()
public:
    void Load();
    UNiagaraComponent* Emit(FName Name,const FVector& P,const FVector& Direction,bool Persistent=false);
    void Filament(TObjectPtr<UNiagaraComponent>& FX,TObjectPtr<UMaterialInstanceDynamic>& Ink,
        const FVector& A,const FVector& B,const FLinearColor& Color,float Width,float Pattern);
    static void Clear(TObjectPtr<UNiagaraComponent>& FX);
private:
    UPROPERTY() TMap<FName,TObjectPtr<UNiagaraSystem>> Systems;
    UPROPERTY() TObjectPtr<UMaterialInterface> ThreadMaterial;
};
