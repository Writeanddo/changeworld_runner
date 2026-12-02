#include "RealmOverlay.h"
#include "RealmGame.h"
#include "RealmWalker.h"
#include "Rendering/DrawElements.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Styling/CoreStyle.h"
#include "Framework/Application/SlateApplication.h"
#include "Fonts/FontMeasure.h"
#include "Widgets/Layout/SBox.h"
#include "Engine/Texture2D.h"
#include "GameFramework/PlayerController.h"
#include "Misc/Paths.h"

namespace
{
FSlateFontInfo Typeface(float Size,bool Bold=false)
{
    static const FString Regular=FPaths::ProjectContentDir()/TEXT("Fonts/NotoSansSC-Regular.otf");
    static const FString Heavy=FPaths::ProjectContentDir()/TEXT("Fonts/NotoSansSC-Bold.otf");
    return FSlateFontInfo(Bold ? Heavy : Regular,FMath::Max(8,FMath::RoundToInt(Size)));
}
constexpr float Width=1280,Height=720;
constexpr float TrackX=318.f,TrackW=206.f;
float ButtonY(ERealmScreen Screen){return Screen==ERealmScreen::Settings ? 217 : 328;}
}
TSharedRef<SWidget> URealmOverlay::RebuildWidget()
{
    Feather=LoadObject<UTexture2D>(nullptr,TEXT("/Game/City/Surfaces/T_EdgeFeather.T_EdgeFeather"));
    Dot=LoadObject<UTexture2D>(nullptr,TEXT("/Game/City/Surfaces/T_SoftPoint.T_SoftPoint"));
    SetIsFocusable(true);return SNew(SBox);
}
void URealmOverlay::Refresh()
{
    if(!Host || Host->Screen!=ERealmScreen::Settings || PreviousScreen!=int32(Host->Screen)) Selected=0;
    PreviousScreen=Host ? int32(Host->Screen) : INDEX_NONE;
    if(Host && (Host->Screen==ERealmScreen::Title || Host->bWaiting)) LastChapter=INDEX_NONE;
    Hover.Reset();InvalidateLayoutAndVolatility();
}
int32 URealmOverlay::NativePaint(const FPaintArgs&,const FGeometry& Geo,const FSlateRect&,FSlateWindowElementList& Out,int32 Layer,const FWidgetStyle&,bool) const
{
    if(!Host)return Layer;
    const FVector2D S=Geo.GetLocalSize();
    const float Scale=FMath::Min(S.X/Width,S.Y/Height);
    if(Scale<=0)return Layer;
    const float W=S.X/Scale,H=S.Y/Scale;
    const double Real=FSlateApplication::Get().GetCurrentTime();
    const float Dt=FMath::Clamp(float(Real-PaintTime),0.f,.08f);PaintTime=Real;
    const double Now=Host->Now();
    const FLinearColor Ink(.95,.965,.94),Muted(.66,.75,.74),Accent=Host->Accent();
    const auto Screen=Host->Screen;
    auto Geometry=[&](float X,float Y,float BW,float BH){return Geo.ToPaintGeometry(FVector2f(BW*Scale,BH*Scale),FSlateLayoutTransform(FVector2f(X*Scale,Y*Scale)));};
    auto Measure=FSlateApplication::Get().GetRenderer()->GetFontMeasureService();
    auto TextWidth=[&](const FString& Str,float Size){return Measure->Measure(Str,Typeface(Size*Scale)).X/Scale;};
    auto Text=[&](float X,float Y,const FString& Str,float Size,FLinearColor C,bool Heavy=false)
    {
        if(Str.IsEmpty() || C.A<.003f)return;
        auto Font=Typeface(Size*Scale,Heavy);
        Font.OutlineSettings.OutlineSize=FMath::Max(1,FMath::RoundToInt(Scale));
        Font.OutlineSettings.OutlineColor=FLinearColor(.01,.018,.02,.29f*C.A);
        FSlateDrawElement::MakeText(Out,++Layer,Geometry(X+.6f,Y+1.6f,W,H),Str,Font,ESlateDrawEffect::None,FLinearColor(.01,.016,.018,.55f*C.A));
        FSlateDrawElement::MakeText(Out,++Layer,Geometry(X,Y,W,H),Str,Font,ESlateDrawEffect::None,C);
    };
    auto Line=[&](TArray<FVector2f> Points,FLinearColor Color,float Weight=1.f)
    {
        for(auto& Pos:Points)Pos*=Scale;
        FSlateDrawElement::MakeLines(Out,++Layer,Geo.ToPaintGeometry(),MoveTemp(Points),ESlateDrawEffect::None,Color,true,Weight*Scale);
    };
    auto Image=[&](UTexture2D* Texture,float X,float Y,float BW,float BH,FLinearColor C)
    {
        if(!Texture || C.A<.002f)return;
        FSlateBrush Brush;Brush.SetResourceObject(Texture);Brush.DrawAs=ESlateBrushDrawType::Image;
        FSlateDrawElement::MakeBox(Out,++Layer,Geometry(X,Y,BW,BH),&Brush,ESlateDrawEffect::None,C);
    };
    auto Round=[&](float X,float Y,float BW,float BH,float R,FLinearColor Fill,FLinearColor Edge=FLinearColor::Transparent,float Stroke=0.f)
    {
        const FSlateRoundedBoxBrush Brush(FLinearColor::White,R*Scale,Edge,Stroke*Scale);
        FSlateDrawElement::MakeBox(Out,++Layer,Geometry(X,Y,BW,BH),&Brush,ESlateDrawEffect::None,Fill);
    };
    auto Center=[&](float X,float Y,float BW,float BH,const FString& Str,float Size,FLinearColor C)
    {
        const FVector2D Ext=Measure->Measure(Str,Typeface(Size*Scale))/Scale;
        Text(X+(BW-Ext.X)*.5,Y+(BH-Ext.Y)*.5,Str,Size,C);
    };
    if(Screen!=ERealmScreen::Playing)
    {
        const FVector2D Pixels=Geo.GetAbsoluteSize();
        FSlateDrawElement::MakePostProcessBlur(Out,++Layer,Geo.ToPaintGeometry(),FVector4f(7,2,Pixels.X*.5f,Pixels.Y*.5f),2);
        TArray<FSlateGradientStop> Stops;
        Stops.Emplace(FVector2f(0,0),FLinearColor(.013,.027,.033,.85));
        Stops.Emplace(FVector2f(S.X*.38f,0),FLinearColor(.016,.030,.036,.62));
        Stops.Emplace(FVector2f(S.X*.83f,0),FLinearColor(.024,.037,.042,.15));
        FSlateDrawElement::MakeGradient(Out,++Layer,Geo.ToPaintGeometry(),MoveTemp(Stops),Orient_Vertical);
        Image(Feather,0,0,W,H,FLinearColor(.017,.027,.031,.40));
        const bool Title=Screen==ERealmScreen::Title,End=Screen==ERealmScreen::Ending;
        Text(65,78,Title ? TEXT("下城区管网巡检处   /   北桥分站") : Host->ChapterName(),14,Accent);
        const FString Head=Title ? TEXT("双界调律") : End ? TEXT("钟还在响") : Screen==ERealmScreen::Settings ? TEXT("设置") : Screen==ERealmScreen::ConfirmNew ? TEXT("重新开始？") : TEXT("暂停巡检");
        Text(59,123,Head,Title ? 60 : 44,Ink,true);
        if(Title)Text(65,237,TEXT("R E A L M   S H I F T"),13,Muted);
        if(End)Text(65,239,TEXT("街口的巡检员抬起头，向封锁墙走去。"),17,Ink);
        if(Screen==ERealmScreen::Pause)Text(65,235,Host->Objective(),17,Ink);
        if(Screen==ERealmScreen::ConfirmNew)Text(65,239,TEXT("新的巡检记录将覆盖当前旅程。"),17,Ink);
        const auto Rows=Host->MenuChoices();Hover.SetNumZeroed(Rows.Num());
        for(int I=0;I<Rows.Num();++I)
        {
            const bool Chosen=I==Selected, Disabled=Title && I==1 && (!Host->bHasSave || Host->Has("Ending"));
            const float Focus=Hover[I]=FMath::FInterpTo(Hover[I],Chosen ? 1.f : 0.f,Dt,14);
            const float Y=ButtonY(Screen)+I*49;
            auto Color=FMath::Lerp(Muted,Ink,Focus);if(Disabled)Color.A=.44f;
            if(Focus>.02f)Line({{63,Y+21},{63+13*Focus,Y+21}},Accent.CopyWithNewOpacity(Focus),1.4);
            Text(83+6*Focus,Y+4,Rows[I],19,Color);
            if(Screen==ERealmScreen::Settings && I<5)
            {
                if(I<2)
                {
                    const float T=I==0 ? (Host->Sensitivity-.5f)/1.5f : Host->Volume;
                    const float Cy=Y+20,Thumb=TrackX+T*TrackW;
                    Round(TrackX,Cy-3,TrackW,6,3,FLinearColor(.53,.65,.66,.37));
                    if(T>0)Round(TrackX,Cy-3,FMath::Max(6.f,TrackW*T),6,3,Accent);
                    Round(Thumb-10,Cy-10,20,20,10,Accent.CopyWithNewOpacity(.14f));
                    Round(Thumb-6,Cy-6,12,12,6,Ink,Accent,1);
                    Text(TrackX+TrackW+19,Y+7,I==0 ? FString::Printf(TEXT("%.2f"),Host->Sensitivity) : FString::Printf(TEXT("%d%%"),FMath::RoundToInt(T*100)),14,Ink);
                }
                else
                {
                    const int Count=I==3?3:2,Index=I==3?Host->Quality-1:I==2?int(Host->bSubtitles):int(Host->bShakes);
                    const float Cell=TrackW/Count;
                    Round(TrackX,Y+4,TrackW,32,16,FLinearColor(.055,.09,.095,.82),Muted.CopyWithNewOpacity(.25f),1);
                    Round(TrackX+Index*Cell+3,Y+7,Cell-6,26,13,Accent.CopyWithNewOpacity(.86f));
                    for(int J=0;J<Count;++J)Center(TrackX+J*Cell,Y+4,Cell,32,I==3?(J==0?TEXT("低"):J==1?TEXT("中"):TEXT("高")):(J?TEXT("开"):TEXT("关")),14,J==Index?FLinearColor(.018,.043,.045):Ink);
                }
            }
        }
        if(Screen==ERealmScreen::Pause && Host->bSaveFailed)Text(65,H-72,TEXT("进度写入失败，可重试保存。"),15,FLinearColor(1,.54,.35));
        return Layer;
    }
    if(Host->bWaiting){Text(48,H-86,TEXT("正在接入巡检点…"),17,Ink);return Layer;}
    auto* P=Host->Walker();if(!P)return Layer;
    if(P->Wounded)
    {
        const float Fade=FMath::Clamp(float((P->LastDanger+4-Now)/.8),0.f,1.f);
        Image(Feather,0,0,W,H,FLinearColor(.28,.012,.021,Fade*(.58f+.15f*FMath::Cos((Now-P->LastHit)*8))));
    }
    const float ShiftAge=Now-P->LastShift;
    if(ShiftAge>=0 && ShiftAge<.18f)Image(Feather,0,0,W,H,Accent.CopyWithNewOpacity(.20f*FMath::Square(1-ShiftAge/.18f)));
    const FString Objective=Host->Objective();const int Chapter=Host->State->Chapter;
    if(LastObjective!=Objective || LastChapter!=Chapter)
    {LastObjective=Objective;LastChapter=Chapter;ObjectiveSince=Now;}
    const float Age=Now-FMath::Max(ObjectiveSince,P->GuideStarted);
    const float Opacity=FMath::SmoothStep(0.f,.28f,Age)*(1-FMath::SmoothStep(3.62f,4.f,Age));
    if(Opacity>.002f)
    {
        Text(43,34,Host->ChapterName()+FString(TEXT("   /   "))+(Host->Active==ERealmSide::Iron ? TEXT("覆铁城") : TEXT("栖云城")),13,Accent.CopyWithNewOpacity(Opacity));
        Text(43,58,Objective,17,Ink.CopyWithNewOpacity(Opacity),true);
    }
    if(Host->EndingStart<=0)
    {
        const float CX=W*.5f,CY=H*.5f;
        if(P->SpeedEffect>.015f && Host->bShakes)
        {
            for(int I=0;I<24;++I)
            {
                const float Angle=I*2.399963f+.17f;
                const FVector2f Axis(FMath::Cos(Angle),FMath::Sin(Angle));
                const float Edge=1.f/FMath::Max(FMath::Abs(Axis.X)/CX,FMath::Abs(Axis.Y)/CY);
                const float Phase=FMath::Frac(float(Now*.85+I*.618));
                const float Dist=Edge*(.77f+.25f*Phase);
                const FVector2f Start=FVector2f(CX,CY)+Axis*Dist;
                Line({Start,Start+Axis*(9+24*P->SpeedEffect)},Ink.CopyWithNewOpacity(.22f*P->SpeedEffect*FMath::Sin(PI*Phase)),.85f);
            }
        }
        const bool Pull=P->Move()->CustomMovementMode==Magnetic || P->Move()->CustomMovementMode==Silk;
        const ARealmNode* Anchor=Pull ? P->Move()->Target.Get() : P->AimHook.Get();
        auto* PC=GetOwningPlayer();int32 SX=0,SY=0;PC->GetViewportSize(SX,SY);
        FVector2D Pixel;
        const bool Locked=Anchor && Host->Has("Grapple") && SX>0 && SY>0 &&
            PC->ProjectWorldLocationToScreen(Anchor->GetActorLocation(),Pixel);
        const float Blend=1-FMath::Exp(-Dt*18);
        if(Locked)
        {
            const FVector2D Dest(Pixel.X*W/SX-CX,Pixel.Y*H/SY-CY);
            AimOffset=LockAmount<.045f ? Dest : FMath::Lerp(AimOffset,Dest,Blend);
        }
        LockAmount=FMath::Lerp(LockAmount,Locked ? 1.f : 0.f,Blend);
        const float X=CX,Y=CY;
        Image(Dot,X-1.6f,Y-1.6f,3.2f,3.2f,Ink.CopyWithNewOpacity(.82f));
        if(LockAmount>.015f)
        {
            const float Radius=11+(1-LockAmount)*9+1.4f*FMath::Sin(Now*4);
            for(float Half:{0.f,PI})
            {
                TArray<FVector2f> Points;
                for(int I=0;I<=18;++I)
                {
                    const float A=Half-1.05f+2.1f*I/18;
                    Points.Emplace(CX+AimOffset.X+Radius*FMath::Cos(A),CY+AimOffset.Y+Radius*FMath::Sin(A));
                }
                Line(MoveTemp(Points),Accent.CopyWithNewOpacity(LockAmount*.96f),1.5f);
            }
        }
        const FString Hint=Host->Hint();
        if(!Hint.IsEmpty())
        {
            FString Key,Action;const int Split=Hint.Find(TEXT("    "));
            if(Split>0){Key=Hint.Left(Split);Action=Hint.Mid(Split+4);}else Action=Hint;
            const bool Near=P->AimUse!=nullptr;
            const float HW=TextWidth(Key,13),AW=TextWidth(Action,15);
            const float HX=Near ? X+22 : (W-HW-AW-29)*.5f,HY=Near ? Y+9 : H-69;
            if(!Key.IsEmpty())
            {
                Round(HX-2,HY-2,HW+20,29,8,Accent.CopyWithNewOpacity(.09f));
                Round(HX,HY,HW+16,25,6,FLinearColor(.055,.092,.103,.82),Accent.CopyWithNewOpacity(.60f),1.1f);
                Center(HX,HY,HW+16,25,Key,13,Ink);
            }
            Text(HX+(Key.IsEmpty()?0:HW+26),HY-2,Action,15,Ink);
        }
    }
    if(Host->bSubtitles && Now<Host->CaptionUntil)
    {
        TArray<FString> Lines;Host->Caption.ParseIntoArrayLines(Lines);
        TArray<FString> Wrapped;
        for(auto Str:Lines){while(Str.Len()>36){Wrapped.Add(Str.Left(36));Str.RightChopInline(36);}Wrapped.Add(Str);}
        for(int I=0;I<Wrapped.Num();++I)
            Text((W-TextWidth(Wrapped[I],19))*.5f,H-128-(Wrapped.Num()-1-I)*33,Wrapped[I],19,Ink);
    }
    if(Host->RetryFlash>Now)Image(Feather,0,0,W,H,Muted.CopyWithNewOpacity(FMath::Clamp((Host->RetryFlash-Now)/.22,0.,.6)));
    if(Host->EndingStart>0 && Now-Host->EndingStart>6.1)Image(Feather,0,0,W,H,FLinearColor(.02,.03,.04,FMath::Clamp((Now-Host->EndingStart-6.1)/1.9,0.,1.)));
    return Layer;
}
int URealmOverlay::Pick(const FGeometry& G,const FPointerEvent& E) const
{
    if(!Host || Host->Screen==ERealmScreen::Playing)return -1;
    const auto Size=G.GetLocalSize();const auto P=G.AbsoluteToLocal(E.GetScreenSpacePosition())/FMath::Min(Size.X/Width,Size.Y/Height);
    const float Y=P.Y-ButtonY(Host->Screen);if(P.X<64 || P.X>(Host->Screen==ERealmScreen::Settings ? TrackX+TrackW+77 : 426) || Y<0 || FMath::Fmod(Y,49.f)>40)return -1;
    const int I=int(Y/49);return Host->MenuChoices().IsValidIndex(I)?I:-1;
}
namespace
{
float MenuMouseX(const FGeometry& G,const FPointerEvent& E)
{
    const auto S=G.GetLocalSize();
    return G.AbsoluteToLocal(E.GetScreenSpacePosition()).X/FMath::Min(S.X/Width,S.Y/Height);
}
}
void URealmOverlay::SetSlider(int32 Row,float Fraction)
{
    float T=FMath::Clamp(Fraction,0.f,1.f);
    if(Row==0)Host->Sensitivity=.5f+T*1.5f;
    else Host->Volume=T;
}
FReply URealmOverlay::NativeOnMouseMove(const FGeometry& G,const FPointerEvent& E)
{
    if(DragRow!=INDEX_NONE){SetSlider(DragRow,(MenuMouseX(G,E)-TrackX)/TrackW);return FReply::Handled();}
    int I=Pick(G,E);if(I>=0)Selected=I;return FReply::Unhandled();
}
FReply URealmOverlay::NativeOnMouseButtonDown(const FGeometry& G,const FPointerEvent& E)
{
    const int I=Pick(G,E);if(I<0 || E.GetEffectingButton()!=EKeys::LeftMouseButton)return FReply::Unhandled();
    Selected=I;const float X=MenuMouseX(G,E);
    if(Host->Screen==ERealmScreen::Settings && I<5 && X>=TrackX-9 && X<=TrackX+TrackW+9)
    {
        if(I<2)
        {
            DragRow=I;SetSlider(I,(X-TrackX)/TrackW);
            return FReply::Handled().CaptureMouse(TakeWidget());
        }
        const int Parts=I==3?3:2,Index=FMath::Clamp(int((X-TrackX)*Parts/TrackW),0,Parts-1);
        if(I==2)Host->bSubtitles=Index==1;
        if(I==3)Host->Quality=Index+1;
        if(I==4)Host->bShakes=Index==1;
        Host->StoreOptions();return FReply::Handled();
    }
    Host->Choose(I);return FReply::Handled();
}
FReply URealmOverlay::NativeOnMouseButtonUp(const FGeometry& G,const FPointerEvent& E)
{
    if(DragRow!=INDEX_NONE && E.GetEffectingButton()==EKeys::LeftMouseButton)
    {
        SetSlider(DragRow,(MenuMouseX(G,E)-TrackX)/TrackW);DragRow=INDEX_NONE;
        Host->StoreOptions();Host->ApplyWorld(Host->Active);return FReply::Handled().ReleaseMouseCapture();
    }
    return FReply::Unhandled();
}
void URealmOverlay::NativeOnMouseCaptureLost(const FCaptureLostEvent& E)
{
    Super::NativeOnMouseCaptureLost(E);
    if(DragRow!=INDEX_NONE){DragRow=INDEX_NONE;Host->StoreOptions();Host->ApplyWorld(Host->Active);}
}
FReply URealmOverlay::NativeOnKeyDown(const FGeometry&,const FKeyEvent& E)
{
    if(!Host || Host->Screen==ERealmScreen::Playing) return FReply::Unhandled();
    const int Num=Host->MenuChoices().Num();auto K=E.GetKey();
    if(K==EKeys::Escape){Host->PauseKey();return FReply::Handled();}
    if(Num<1)return FReply::Unhandled();
    if(K==EKeys::Up || K==EKeys::W)Selected=(Selected+Num-1)%Num;
    else if(K==EKeys::Down || K==EKeys::S)Selected=(Selected+1)%Num;
    else if(K==EKeys::Enter || K==EKeys::SpaceBar){if(!E.IsRepeat())Host->Choose(Selected);}
    else return FReply::Unhandled();
    return FReply::Handled();
}
