#pragma once
#include "CoreMinimal.h"
#include "GameFramework/SaveGame.h"
#include "RealmScene.h"
#include "RealmSave.generated.h"

UCLASS()
class REALMSHIFT_API URealmSave : public USaveGame
{
    GENERATED_BODY()
public:
    UPROPERTY() int32 Version=1;
    UPROPERTY() int64 Serial=0;
    UPROPERTY() int32 Chapter=0;
    UPROPERTY() FName Checkpoint=TEXT("StreetCorner");
    UPROPERTY() ERealmSide Side=ERealmSide::Iron;
    UPROPERTY() TArray<FName> Facts;
};
