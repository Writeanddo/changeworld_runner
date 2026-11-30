#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "RealmScene.h"
#include "RealmWeather.generated.h"

class UNiagaraComponent;
UCLASS()
class ARealmWeather : public AActor
{
    GENERATED_BODY()
public:
    ARealmWeather();
    virtual void Tick(float Dt) override;
    UPROPERTY() TObjectPtr<UNiagaraComponent> Weather;
    ERealmSide Painted=ERealmSide::Shared;
};
