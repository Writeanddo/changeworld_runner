#include "RealmWeather.h"
#include "RealmGame.h"
#include "RealmWalker.h"
#include "RealmEffects.h"
#include "NiagaraComponent.h"

ARealmWeather::ARealmWeather()
{
    PrimaryActorTick.bCanEverTick=true;
    SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Climate origin")));
}

void ARealmWeather::Tick(float Dt)
{
    Super::Tick(Dt);
    auto* G=GetWorld()->GetAuthGameMode<ARealmGame>();auto* W=G?G->Walker():nullptr;
    if(!W)return;
    const bool Iron=G->Active==ERealmSide::Iron;
    if(!G->FX)return;
    const FVector P=W->GetActorLocation();
    if(Painted!=G->Active)
    {
        URealmEffects::Clear(Weather);
        Weather=G->FX->Emit(Iron?"Rain":"DriftingLeaves",P,Iron?FVector(-.14,-.05,-1):FVector(1,.17,-.23),true);
        Painted=G->Active;
    }
    if(Weather)Weather->SetWorldLocation(P+W->GetActorForwardVector()*270+FVector(0,0,Iron?415:140));
}
