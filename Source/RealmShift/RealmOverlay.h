#pragma once
#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "RealmOverlay.generated.h"

class ARealmGame;

UCLASS()
class REALMSHIFT_API URealmOverlay : public UUserWidget
{
    GENERATED_BODY()
public:
    UPROPERTY() TObjectPtr<ARealmGame> Host;
    void Refresh();
    virtual TSharedRef<SWidget> RebuildWidget() override;
    virtual int32 NativePaint(const FPaintArgs&,const FGeometry&,const FSlateRect&,FSlateWindowElementList&,int32,const FWidgetStyle&,bool) const override;
    virtual FReply NativeOnKeyDown(const FGeometry&,const FKeyEvent&) override;
    virtual FReply NativeOnMouseMove(const FGeometry&,const FPointerEvent&) override;
    virtual FReply NativeOnMouseButtonUp(const FGeometry&,const FPointerEvent&) override;
    virtual void NativeOnMouseCaptureLost(const FCaptureLostEvent&) override;
    virtual FReply NativeOnMouseButtonDown(const FGeometry&,const FPointerEvent&) override;
private:
    int32 Pick(const FGeometry&,const FPointerEvent&) const;
    void SetSlider(int32 Row,float Fraction);
    int32 DragRow=INDEX_NONE;
    int32 Selected=0,PreviousScreen=INDEX_NONE;
    mutable FString LastObjective;
    mutable int32 LastChapter=INDEX_NONE;
    mutable double ObjectiveSince=0,PaintTime=0;
    mutable FVector2D AimOffset=FVector2D::ZeroVector;
    mutable float LockAmount=0;
    mutable TArray<float> Hover;
    UPROPERTY() TObjectPtr<UTexture2D> Feather;
    UPROPERTY() TObjectPtr<UTexture2D> Dot;
};
