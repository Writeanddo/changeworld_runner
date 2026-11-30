#include "RealmJourneyCheck.h"
#include "RealmGame.h"
#include "RealmOverlay.h"
#include "Framework/Application/SlateApplication.h"
#include "InputKeyEventArgs.h"
#include "RealmWalker.h"
#include "Camera/CameraComponent.h"
#include "Camera/CameraActor.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/CapsuleComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "GameFramework/PlayerController.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "HAL/FileManager.h"
#include "HAL/IConsoleManager.h"
#include "UnrealClient.h"
#include "DynamicRHI.h"
#include "RHI.h"
#include "RenderTimer.h"

// Opt-in acceptance runs drive the game and record observations in the selected user profile.
// Synthetic start states and clock instrumentation are compiled only in development builds.
void TickJourneyCheck(ARealmGame& G)
{
    static bool Init=false,Enabled=false,Done=false;
    static TArray<FString> Lines;
    static int Index=0;
    static double Since=-1;
    static FString Path,Report,Section,DeferredLog;
    auto FlushLog=[&]()
    {
        if(!DeferredLog.IsEmpty() && !Report.IsEmpty())
        {
            FFileHelper::SaveStringToFile(DeferredLog,*Report,FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM,&IFileManager::Get(),FILEWRITE_Append);
            DeferredLog.Reset();
        }
    };
    auto Record=[&](const FString& Line)
    {
        DeferredLog+=Line+LINE_TERMINATOR;
        if(Section.IsEmpty())FlushLog();
    };
    if (!Init)
    {
        Init=true; Enabled=FParse::Value(FCommandLine::Get(),TEXT("RealmAcceptance="),Path);
#if !UE_BUILD_SHIPPING
        if(!Enabled) Enabled=FParse::Value(FCommandLine::Get(),TEXT("RealmCheck="),Path);
#endif
        if (Enabled)
        {
            const auto Dir=FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir()/TEXT("Playtest"));IFileManager::Get().MakeDirectory(*Dir,true);
            Report=Dir/(FPaths::GetBaseFilename(Path)+TEXT("-result.txt"));FFileHelper::SaveStringToFile(TEXT("BEGIN\n"),*Report);
            if(!FFileHelper::LoadFileToStringArray(Lines,*Path)){UE_LOG(LogTemp,Error,TEXT("RealmCheck missing route %s"),*Path);FPlatformMisc::RequestExitWithStatus(false,2);return;}
            Lines.RemoveAll([](const FString& L){return L.TrimStartAndEnd().IsEmpty() || L.TrimStart().StartsWith(TEXT("#"));});
        }
    }
    if(!Enabled || Done || !G.Overlay || !G.Walker()) return;
    auto* W=G.Walker();auto* PC=Cast<APlayerController>(W->Controller);if(!PC)return;
    if(Index>=Lines.Num()){Done=true;Record(TEXT("PASS"));UE_LOG(LogTemp,Display,TEXT("REALM_CHECK_PASS %s"),*Path);FPlatformMisc::RequestExit(false);return;}
    auto Fail=[&](FString Why){Record(FString::Printf(TEXT("FAIL %s at %s side %d"),*Why,*W->GetActorLocation().ToString(),int(G.Active)));FlushLog();UE_LOG(LogTemp,Error,TEXT("REALM_CHECK_FAIL step %d [%s] %s at %s side %d mode %d hint %s"),Index,*Lines[Index],*Why,*W->GetActorLocation().ToString(),int(G.Active),int(W->Move()->MovementMode),*G.Hint());Done=true;FPlatformMisc::RequestExitWithStatus(false,3);};
    TArray<FString> A;Lines[Index].ParseIntoArrayWS(A);if(A.Num()==0) {++Index;return;}
    const FString Op=A[0].ToLower();const double T=G.Now();
    const bool First=Since<0;if(First){Since=T;Record(Lines[Index]);UE_LOG(LogTemp,Display,TEXT("RealmCheck %d %s"),Index,*Lines[Index]);}
    const double Age=T-Since;
    auto Num=[&](int I,double Default=0.){return A.IsValidIndex(I)?FCString::Atod(*A[I]):Default;};
    auto Vec=[&](int I){return FVector(Num(I),Num(I+1),Num(I+2));};
    auto End=[&](){++Index;Since=-1;};
    static TArray<double> FrameTimes;
    struct FTimingSample { double WallMS, GameMS, RenderMS, GPUMS; ERealmSide Realm; };
    static TArray<FTimingSample> Samples;
    static double PreviousTime=0, MaxSwitchFrame=0, StartOfRun=-1;
    if(StartOfRun<0 && G.InPlay())StartOfRun=T;
    if(!Section.IsEmpty())
    {
        const double Wall=FPlatformTime::Seconds();
        const double Ms=(Wall-PreviousTime)*1000;
        FrameTimes.Add(Ms);
        Samples.Add({Ms, FPlatformTime::ToMilliseconds(GGameThreadTime), FPlatformTime::ToMilliseconds(GRenderThreadTime),
                     FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles()), G.Active});
        PreviousTime=Wall;
        if(T<G.SlowUntil && T>G.SlowUntil-.55)MaxSwitchFrame=FMath::Max(MaxSwitchFrame,Ms);
    }
    static TWeakObjectPtr<ARealmNode> TimedSpring;
    static double StunStart=0;
    if(TimedSpring.IsValid() && TimedSpring->Attack!=EStrike::Stunned)
    {
        const double Elapsed=T-StunStart;
        Record(FString::Printf(TEXT("STUN %s observed=%.4f s"),*TimedSpring->Key.ToString(),Elapsed));
        TimedSpring.Reset();
        if(FMath::Abs(Elapsed-4.)>FMath::Max(.050,2.*G.GetWorld()->GetDeltaSeconds())){Fail(TEXT("Stun duration mismatch"));return;}
    }
    static FString MotionFile,MotionRows;
    static double MotionStart=0;
    if(!MotionFile.IsEmpty())
    {
        const FVector P=W->GetActorLocation(),V=W->GetVelocity();
        MotionRows+=FString::Printf(TEXT("%.5f,%.2f,%.2f,%.2f,%.2f,%.2f,%d,%d,%d,%.3f,%.5f,%s\n"),
            T-MotionStart,P.X,P.Y,P.Z,V.Size2D(),V.Z,int(W->Move()->MovementMode),int(W->Move()->CustomMovementMode),
            int(G.Active),W->Camera->FieldOfView,FMath::Max(0.,W->Move()->CoastUntil-T),*Op);
    }
    if(Op=="motionbegin")
    {
        MotionFile=FPaths::GetPath(Report)/(A[1]+TEXT(".csv"));MotionStart=T;
        MotionRows=TEXT("seconds,x_cm,y_cm,z_cm,horizontal_cm_s,vertical_cm_s,movement,custom,realm,fov,coast_remaining_s,input\n");
        End();return;
    }
    if(Op=="motionend")
    {
        if(MotionFile.IsEmpty() || !FFileHelper::SaveStringToFile(MotionRows,*MotionFile,FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM)){Fail(TEXT("Missing velocity trace"));return;}
        MotionFile.Empty();MotionRows.Empty();End();return;
    }
    if(Op=="support" || Op=="stunned")
    {
        for(ARealmNode* N:G.Nodes) if(IsValid(N) && N->Key==FName(*A[1]) && N->Attack==EStrike::Stunned)
        {
            if(Op=="stunned" || (W->GetMovementBase() && W->GetMovementBase()->GetOwner()==N)){End();return;}
        }
        if(Age>.55)Fail(TEXT("Expected the countered route obstacle"));return;
    }
    if(Op=="ground")
    {
        if(W->Move()->IsMovingOnGround())End();else if(Age>3)Fail(TEXT("Did not land"));return;
    }
    if(Op=="landingrange")
    {
        const FVector P=W->GetActorLocation();
        if(!W->Move()->IsMovingOnGround() || P.X<Num(1) || P.X>Num(2) || P.Z<Num(3) || P.Z>Num(4))
            Fail(TEXT("Missed the authored landing"));
        else End();return;
    }
    if(Op=="aimed")
    {
        W->UpdateAim();
        if(W->AimHook && W->AimHook->Key==FName(*A[1]))End();
        else Fail(W->AimHook ? W->AimHook->Key.ToString() : TEXT("Missing anchor"));
        return;
    }
    if(Op=="renderstate")
    {
        for(const TCHAR* Name : {TEXT("r.DynamicGlobalIlluminationMethod"), TEXT("r.ReflectionMethod"),
            TEXT("r.GenerateMeshDistanceFields"), TEXT("r.Lumen.DiffuseIndirect.Allow"), TEXT("r.Lumen.Reflections.Allow"),
            TEXT("sg.GlobalIlluminationQuality"), TEXT("sg.ReflectionQuality"), TEXT("r.Shadow.Virtual.Enable"),
            TEXT("r.ContactShadows"), TEXT("r.ScreenPercentage"), TEXT("r.LumenScene.SurfaceCache.CardCapturesPerFrame"),
            TEXT("r.LumenScene.SurfaceCache.CardCaptureFactor")})
        {
            auto* Variable=IConsoleManager::Get().FindConsoleVariable(Name);
            if (!Variable) {Fail(FString(TEXT("Unknown renderer setting ")) + Name);return;}
            Record(FString::Printf(TEXT("%s=%s"),Name,*Variable->GetString()));
        }
        End();return;
    }
    if(Op=="measure")
    {
        Record(FString::Printf(TEXT("RENDERER %s / %s"),*GRHIAdapterName,GDynamicRHI?GDynamicRHI->GetName():TEXT("None")));
        Section=A[1];FrameTimes.Reset();Samples.Reset();MaxSwitchFrame=0;PreviousTime=FPlatformTime::Seconds();End();return;
    }
    if(Op=="endmeasure")
    {
        if(FrameTimes.IsEmpty()){Fail(TEXT("No measured frames"));return;}
        int32 Consecutive=0, Longest=0;
        for(double Ms : FrameTimes) {Consecutive=Ms>1000./60. ? Consecutive+1 : 0;Longest=FMath::Max(Longest,Consecutive);}
        Record(FString::Printf(TEXT("LONGEST_CONSECUTIVE_OVER_16.667_MS %d"), Longest));
        FString Trace=TEXT("frame,wall_ms,game_thread_ms,render_thread_ms,gpu_ms,realm\n");
        for(int32 I=0; I<Samples.Num(); ++I)
        {
            const FTimingSample& Sample=Samples[I];
            Trace+=FString::Printf(TEXT("%d,%.4f,%.4f,%.4f,%.4f,%d\n"), I, Sample.WallMS, Sample.GameMS,
                                   Sample.RenderMS, Sample.GPUMS, int(Sample.Realm));
        }
        const FString TracePath=FPaths::GetPath(Report)/(Section+TEXT("-frames.csv"));
        if(!FFileHelper::SaveStringToFile(Trace,*TracePath,FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM))
        {Fail(TEXT("Could not save frame timings"));return;}
        FrameTimes.Sort();double Sum=0;int Over=0;for(double Ms:FrameTimes){Sum+=Ms;if(Ms>33.333)++Over;}
        const FIntPoint Size=GEngine->GameViewport->Viewport->GetSizeXY();
        Record(FString::Printf(TEXT("FRAMES %s %dx%d quality %d count %d avg %.2f ms p95 %.2f ms max %.2f ms over33 %d postshift_max %.2f ms"),*Section,Size.X,Size.Y,G.Quality,FrameTimes.Num(),Sum/FrameTimes.Num(),FrameTimes[FMath::Clamp(FMath::CeilToInt(.95*FrameTimes.Num())-1,0,FrameTimes.Num()-1)],FrameTimes.Last(),Over,MaxSwitchFrame));
        Section.Empty();FlushLog();End();return;
    }
#if !UE_BUILD_SHIPPING
    if(Op=="cuffvisible")
    {
        W->Gauntlet->SetVisibility(Num(1)>0,true);End();return;
    }
    if(Op=="ledge" || Op=="beforeland")
    {
        if(Op=="ledge" && W->Move()->IsFalling() && W->EdgeUntil>=T){End();return;}
        if(Op=="beforeland" && W->Move()->IsFalling() && W->GetVelocity().Z < -160)
        {
            FHitResult Floor;const FVector P=W->GetActorLocation();
            FCollisionQueryParams Query(SCENE_QUERY_STAT(BufferTiming),false,W);
            if(G.GetWorld()->LineTraceSingleByChannel(Floor,P,P-FVector(0,0,240),ProbeFor(G.Active),Query))
            {
                const double TimeToFloor=(Floor.Distance-W->GetCapsuleComponent()->GetScaledCapsuleHalfHeight())/-W->GetVelocity().Z;
                if(TimeToFloor>.035 && TimeToFloor<.105){Record(FString::Printf(TEXT("floor ETA %.3f s"),TimeToFloor));End();return;}
            }
        }
        if(Age>3)Fail(TEXT("Missed the jump timing window"));return;
    }
    if(Op=="rising")
    {
        if(!W->Move()->IsFalling() || W->GetVelocity().Z<Num(1))Fail(TEXT("Expected a fresh upward jump"));
        else {Record(FString::Printf(TEXT("jump velocity %.2f cm/s"),W->GetVelocity().Z));End();}
        return;
    }
    if(Op=="clockpair")
    {
        struct FClockReading { TWeakObjectPtr<ARealmNode> Actor;double Elapsed,End; };
        static TArray<FClockReading> Readings;
        if(First)
        {
            Readings.Reset();
            for(int I=1;I<A.Num();++I)
            {
                ARealmNode* N=nullptr;
                for(ARealmNode* Candidate:G.Nodes)if(IsValid(Candidate) && Candidate->Key==FName(*A[I])){N=Candidate;break;}
                if(!N){Fail(TEXT("Missing timed actor"));return;}
                Readings.Add({N,N->LocalElapsed,N->LastTickEnd});
            }
            const auto Former=G.Active;W->Shift();
            if(Former==G.Active)Fail(TEXT("Cannot start timed shift"));return;
        }
        if(Age<.54)return;
        for(const FClockReading& Reading:Readings)
        {
            ARealmNode* N=Reading.Actor.Get();
            if(!N || !N->IsActive() || N->LastTickEnd<Since+.5){Fail(TEXT("Clock observation incomplete"));return;}
            const double Outside=(Since-Reading.End)+(N->LastTickEnd-(Since+.5));
            const double Local=N->LocalElapsed-Reading.Elapsed-Outside;
            Record(FString::Printf(TEXT("%s elapsed %.5f s over the first 0.50000 s"),*N->Key.ToString(),Local));
            if(FMath::Abs(Local-.375)>.001 || W->CustomTimeDilation!=1){Fail(TEXT("Half-second actor rates diverged"));return;}
        }
        End();return;
    }
    if(Op=="windup" || Op=="barrier" || Op=="oldsafe")
    {
        ARealmNode* N=nullptr;for(ARealmNode* Candidate:G.Nodes)if(IsValid(Candidate) && Candidate->Key==FName(*A[1])){N=Candidate;break;}
        if(!N){Fail(TEXT("Missing charge actor"));return;}
        if(Op=="windup"){if(N->Attack==EStrike::Windup)End();else if(Age>3)Fail(TEXT("No windup"));return;}
        if(Op=="oldsafe"){if(W->Wounded || N->bEligible || N->IsHazardousAt(W->GetActorLocation()))Fail(TEXT("A previous charge remained dangerous"));else End();return;}
        if(N->Attack==EStrike::Recovery)
        {
            const double Run=FVector::Dist2D(N->GetActorLocation(),N->Home);
            Record(FString::Printf(TEXT("charge reached own-world barrier after %.1f cm"),Run));
            if(Run<250 || Run>680 || N->bEligible || W->Wounded) Fail(TEXT("Charge missed its own-world barrier"));else End();
        }
        else if(Age>3)Fail(TEXT("Charge did not end"));
        return;
    }
    if(Op=="fixture")
    {
        if(First)
        {
            G.State=NewObject<URealmSave>(&G);G.State->Chapter=int(Num(1));G.State->Checkpoint=*A[2];G.State->Side=Num(3)>0?ERealmSide::Cloud:ERealmSide::Iron;
            for(int I=4;I<A.Num();++I) G.State->Facts.Add(*A[I]);
            G.bHasSave=true;G.StartJourney(true);
        }
        if(G.InPlay())End();else if(Age>18)Fail(TEXT("Fixture checkpoint missing"));return;
    }
#endif
    if(Op=="realm")
    {
        const auto Want=Num(1)>0?ERealmSide::Cloud:ERealmSide::Iron;
        if(G.Active==Want){End();return;}
        W->Shift();if(Age>2)Fail(TEXT("Cannot enter required realm"));return;
    }
    if(Op=="untilx")
    {if(W->GetActorLocation().X>=Num(1)){End();return;}if(Age>8)Fail(TEXT("Did not reach the next transfer"));return;}
#if !UE_BUILD_SHIPPING
    if(Op=="pullrate")
    {
        if(First){W->Hook();if(!W->Move()->Target || W->Move()->Target->Key!=FName(*A[1])){Fail(TEXT("Expected aimed grapple"));}return;}
        if(Age>=.24){
            const float Observed=W->Move()->Elapsed;
            Record(FString::Printf(TEXT("grapple elapsed %.4f / %.4f unpaused seconds"),Observed,Age));
            if(G.Now()>=G.SlowUntil || FMath::Abs(Observed-Age)>G.GetWorld()->GetDeltaSeconds()*1.2 || W->CustomTimeDilation!=1)Fail(TEXT("Player grapple clock diverged"));else End();
        }return;
    }
    if(Op=="counter4" || Op=="watchstrike")
    {
        ARealmNode* N=nullptr;for(ARealmNode* Candidate:G.Nodes)if(IsValid(Candidate) && Candidate->Key==FName(*A[1])){N=Candidate;break;}
        if(!N){Fail(TEXT("Missing encounter"));return;}
        if(Op=="counter4")
        {
            if(First){W->Pulse();if(N->Attack!=EStrike::Stunned)Fail(TEXT("Pulse missed the actor"));return;}
            if(N->Attack==EStrike::Stunned){if(Age>4.09)Fail(TEXT("Control outlasted four seconds"));return;}
            if(Age<3.96){Fail(TEXT("Control ended early"));return;}
            Record(FString::Printf(TEXT("stun duration %.4f s"),Age));End();return;
        }
        if(N->Attack==EStrike::Windup && N->IsHazardousAt(W->GetActorLocation())){Fail(TEXT("Windup dealt damage"));return;}
        if(W->Wounded && W->HitSource.Get()==N && W->HitSerial==N->AttackIndex)
        {
            if(N->Attack!=EStrike::Strike || !N->Effect->IsVisible()){Fail(TEXT("The hit landed outside the visible attack"));return;}
            Record(TEXT("hit during visible strike"));End();return;
        }
        if(Age>8)Fail(TEXT("No observed hit"));return;
    }
    if(Op=="watchretry")
    {
        if(!W->Wounded && G.RetryFlash>G.Now()){Record(TEXT("second strike returned to safe landing"));End();return;}
        if(Age>9)Fail(TEXT("Second independent strike did not reset encounter"));return;
    }
    if(Op=="clock")
    {
        static TWeakObjectPtr<ARealmNode> Subject;static double Initial,Start;
        if(First){Subject=nullptr;for(ARealmNode* N:G.Nodes) if(IsValid(N) && N->IsThreat()){Subject=N;break;}
            if(!Subject.IsValid()){Fail(TEXT("No ticking threat"));return;}Initial=Subject->LocalElapsed;Start=T;}
        if(Age>=Num(1)){
            double overlap=FMath::Max(0.,FMath::Min(T,G.SlowUntil)-FMath::Max(Start,G.SlowUntil-.5));
            double observed=Subject->LocalElapsed-Initial,expected=Age-.25*overlap;
            UE_LOG(LogTemp,Display,TEXT("RealmCheck clock actual=%.5f expected=%.5f real=%.5f playerDilation=%.2f"),observed,expected,Age,W->CustomTimeDilation);
            if(FMath::Abs(observed-expected)>.018 || W->CustomTimeDilation!=1)Fail(TEXT("Independent clocks diverged"));else End();
        }return;
    }
#endif
    if(Op=="new"){if(First){G.Choose(0);if(G.Screen==ERealmScreen::ConfirmNew)G.Choose(0);}if(G.InPlay())End();else if(Age>15)Fail(TEXT("Starting checkpoint unavailable"));return;}
    if(Op=="continue"){if(First)G.Choose(1);if(G.InPlay())End();else if(Age>15)Fail(TEXT("Continue unavailable"));return;}
    if(Op=="wait"){if(Age>=Num(1))End();return;}
    if(Op=="point")
    {
        const FGeometry& Geometry=G.Overlay->GetCachedGeometry();
        const FVector2D Size=Geometry.GetLocalSize();
        const float Scale=FMath::Min(Size.X/1280.,Size.Y/720.);
        const FVector2D Position=Geometry.LocalToAbsolute(FVector2D(Num(1),Num(2))*Scale);
        auto& App=FSlateApplication::Get();
        FPointerEvent Pointer(FSlateApplication::CursorPointerIndex,Position,App.GetLastCursorPos(),
            App.GetPressedMouseButtons(),EKeys::Invalid,0,App.GetModifierKeys());
        App.ProcessMouseMoveEvent(Pointer);
        End();return;
    }
    auto KeyEvent=[&](FKey Key,bool Down)
    { PC->InputKey(FInputKeyEventArgs::CreateSimulated(Key,Down?IE_Pressed:IE_Released,Down?1.f:0.f)); };
    if(Op=="catch")
    {
        static bool Pressed=false;
        if(First)Pressed=false;
        ARealmNode* Anchor=nullptr;
        for(ARealmNode* N:G.Nodes)if(IsValid(N) && N->Key==FName(*A[1]) && N->IsActive()){Anchor=N;break;}
        if(!Anchor){Fail(TEXT("Requested grapple point absent"));return;}
        if(Pressed)
        {
            if(W->Move()->Target==Anchor && W->Move()->MovementMode==MOVE_Custom)
            {KeyEvent(EKeys::RightMouseButton,false);Record(TEXT("GRAPPLE ")+A[1]);End();return;}
        }
        else
        {
            PC->SetControlRotation((Anchor->Home-W->Camera->GetComponentLocation()).Rotation());
            W->UpdateAim();
            if(!First && W->AimHook==Anchor){KeyEvent(EKeys::RightMouseButton,true);Pressed=true;}
        }
        if(Age>.55){KeyEvent(EKeys::RightMouseButton,false);Fail(TEXT("Could not catch the selected anchor"));}return;
    }
    if(Op=="press" || Op=="release"){KeyEvent(FKey(*A[1]),Op=="press");End();return;}
    if(Op=="exitbutton")
    {
        if(G.Screen!=ERealmScreen::Title || G.bSaving || G.bDirty){Fail(TEXT("Cannot exit safely from title"));return;}
        Record(FString::Printf(TEXT("Journey simulation %.2f s"),T-StartOfRun));
        Record(TEXT("READY TO EXIT"));auto& App=FSlateApplication::Get();
        App.ProcessKeyDownEvent(FKeyEvent(EKeys::Enter,FModifierKeysState(),0,false,0,0));
        if(!IsEngineExitRequested()){Fail(TEXT("Title did not request exit"));return;}
        Record(TEXT("PASS"));Done=true;return;
    }
    if(Op=="key")
    {
        static int PressFrame=0;FKey Key(*A[1]);
        if(First){PressFrame=0;
            if(G.Screen==ERealmScreen::Playing)KeyEvent(Key,true);
            else{
                auto& App=FSlateApplication::Get();
                App.ProcessKeyDownEvent(FKeyEvent(Key,FModifierKeysState(),0,false,0,0));
                App.ProcessKeyUpEvent(FKeyEvent(Key,FModifierKeysState(),0,false,0,0));
            }
        } else if(++PressFrame>=2 && (!G.InPlay() || Age>=.045)){KeyEvent(Key,false);End();}
        return;
    }
    if(Op=="screen")
    {
        static double Started=0;
        if(First)Started=FPlatformTime::Seconds();
        if(int(G.Screen)==int(Num(1)))End();
        else if(FPlatformTime::Seconds()-Started>=Num(2))Fail(TEXT("Menu state mismatch"));
        return;
    }
    if(Op=="ready"){if(G.InPlay())End();else if(Age>25)Fail(TEXT("Startup timeout"));return;}
    if(Op=="walk")
    {
        FVector D=FVector(Num(1),Num(2),W->GetActorLocation().Z)-W->GetActorLocation();
        if(D.Size2D()<Num(3,38)){KeyEvent(EKeys::W,false);End();return;}
        if(Age>Num(4,20)){Fail(TEXT("Could not reach on foot"));return;}
        PC->SetControlRotation(FRotator(0,D.Rotation().Yaw,0));if(First) KeyEvent(EKeys::W,true);return;
    }
    if(Op=="hands")
    {
        const bool Visible=Num(1)>0;
        if(W->Gauntlet->IsVisible()!=Visible || W->Gem->IsVisible()!=Visible)Fail(TEXT("Menu hand visibility"));
        else End();return;
    }
    if(Op=="impulse")
    {
        if(!A.IsValidIndex(1) || W->ImpulseSource!=FName(*A[1]) || W->ImpulseVelocity.Size2D()<979.99 || W->ImpulseVelocity.Z<479.99 || T-W->LastBounce>.8)
            Fail(TEXT("Missing fresh pulse launch"));
        else
        {
            for(ARealmNode* N:G.Nodes)if(IsValid(N) && N->Key==W->ImpulseSource && N->Attack==EStrike::Stunned){TimedSpring=N;StunStart=W->LastBounce;break;}
            Record(FString::Printf(TEXT("IMPULSE %s horizontal=%.3f vertical=%.3f cm/s"),*A[1],W->ImpulseVelocity.Size2D(),W->ImpulseVelocity.Z));End();
        }
        return;
    }
    if(Op=="halt")
    {
        const FVector V=W->GetVelocity();static double BrakeHeading=0;
        if(First)BrakeHeading=V.Rotation().Yaw;
        if(V.Size2D()<65 || FVector::DotProduct(V,FRotator(0,BrakeHeading,0).Vector())<=0)
        {KeyEvent(EKeys::S,false);End();return;}
        PC->SetControlRotation(FRotator(0,BrakeHeading,0));if(First)KeyEvent(EKeys::S,true);
        if(Age>2.5){KeyEvent(EKeys::S,false);Fail(TEXT("Failed to brake on the landing"));}return;
    }
    if(Op=="faceactor")
    {
        ARealmNode* Target=nullptr;
        for(ARealmNode* N:G.Nodes)if(IsValid(N)&&N->Key==FName(*A[1])){Target=N;break;}
        if(!Target){Fail(TEXT("Encounter absent"));return;}
        const FVector Point=Target->IsSpring()?Target->VisualBounds().Origin:Target->Body->GetComponentLocation();
        PC->SetControlRotation((Point-W->Camera->GetComponentLocation()).Rotation());
        const FVector Direction=(Point-W->Camera->GetComponentLocation()).GetSafeNormal();
        if(Age>.045 && FVector::DotProduct(W->Camera->GetForwardVector(),Direction)>.995)
        {
            Record(FString::Printf(TEXT("AIM %s distance_to_surface=%.1f cm phase=%d"),*A[1],
                FVector::Distance(W->Camera->GetComponentLocation(),Target->VisualBounds().GetBox().GetClosestPointTo(W->Camera->GetComponentLocation())),int(Target->Attack)));
            End();
        }
        else if(Age>.65)Fail(TEXT("Camera failed to settle on encounter"));
        return;
    }
    if(Op=="face")
    {
        const FRotator Goal=(Vec(1)-W->Camera->GetComponentLocation()).Rotation();
        const FRotator Delta=(Goal-PC->GetControlRotation()).GetNormalized();
        if(!First && FMath::Abs(Delta.Yaw)<2.3 && FMath::Abs(Delta.Pitch)<2.3){End();return;}
        const float Gain=.09f*G.Sensitivity;
        PC->InputKey(FInputKeyEventArgs::CreateSimulated(EKeys::MouseX,IE_Axis,Delta.Yaw/Gain,1));
        PC->InputKey(FInputKeyEventArgs::CreateSimulated(EKeys::MouseY,IE_Axis,Delta.Pitch/Gain,1));
        if(Age>.65)Fail(FString::Printf(TEXT("Mouse aim failed: %s"),*Delta.ToString()));
        return;
    }
    if(Op=="view"){PC->SetControlRotation(FRotator(Num(2),Num(1),0));if(!First)End();return;}
    if(Op=="shift" || Op=="reject")
    {
        auto Side=G.Active;auto Pos=W->GetActorLocation();auto View=PC->GetControlRotation();auto Speed=W->GetVelocity();auto Fov=W->Camera->FieldOfView;
        W->Shift();
        const bool Moved=Side!=G.Active;
        if(Moved!=(Op=="shift") || !Pos.Equals(W->GetActorLocation(),.001) || !View.Equals(PC->GetControlRotation(),.001) || !Speed.Equals(W->GetVelocity(),.01) || Fov!=W->Camera->FieldOfView){Fail(TEXT("Switch continuity or admission"));return;}
        UE_LOG(LogTemp,Display,TEXT("RealmCheck continuity position=%.4f velocity=%.4f speed=%.1f"),FVector::Distance(Pos,W->GetActorLocation()),FVector::Distance(Speed,W->GetVelocity()),Speed.Size());End();return;
    }
    if(Op=="pulse"){W->Pulse();End();return;}
    if(Op=="hook"){W->Hook();if(W->Move()->MovementMode!=MOVE_Custom) {Fail(TEXT("No valid anchor"));return;}End();return;}
    if(Op=="use"){W->Use();End();return;}
    if(Op=="jump"){W->Leap();End();return;}
    if(Op=="retry"){G.Respawn();End();return;}
    if(Op=="title"){G.OpenScreen(ERealmScreen::Pause);G.Choose(3);End();return;}
    if(Op=="waitsave"){if(!G.bSaving && !G.bDirty){if(G.bSaveFailed)Fail(TEXT("Save failed"));else End();}return;}
    if(Op=="has" || Op=="lacks"){if(G.Has(*A[1])!=(Op=="has")){Fail(TEXT("Unexpected progression"));return;}End();return;}
    if(Op=="checkpoint"){if(G.State->Checkpoint!=FName(*A[1])){Fail(G.State->Checkpoint.ToString());return;}End();return;}
    if(Op=="mode"){if(W->Move()->CustomMovementMode!=int(Num(1))){Fail(TEXT("Wrong movement mode"));return;}End();return;}
    if(Op=="side"){if(int(G.Active)!=int(Num(1))){Fail(TEXT("Wrong realm"));return;}End();return;}
    if(Op=="at"){if(FVector::Distance(W->GetActorLocation(),Vec(1))>Num(4,160)){Fail(TEXT("Outside landing"));return;}End();return;}
    if(Op=="probe"){W->UpdateAim();if(int(W->Forecast)!=int(Num(1))){Fail(FString::FromInt(int(W->Forecast)));return;}End();return;}
    if(Op=="stamp"){Record(FString::Printf(TEXT("%s at %s v=%s fov=%.2f footing=%d"),*A[1],*W->GetActorLocation().ToString(),*W->GetVelocity().ToString(),W->Camera->FieldOfView,int(W->Forecast)));UE_LOG(LogTemp,Display,TEXT("RealmCheck sample %s pos=%s vel=%s mode=%d/%d side=%d"),*A[1],*W->GetActorLocation().ToString(),*W->GetVelocity().ToString(),int(W->Move()->MovementMode),int(W->Move()->CustomMovementMode),int(G.Active));End();return;}
    // Review camera frames an existing instance while the pawn and world simulation continue.
    static TWeakObjectPtr<ACameraActor> ReviewCamera;
    static TOptional<FVector> SavedCameraOffset;
    if(Op=="bookmark")
    {
        if (First)
        {
            if (!SavedCameraOffset.IsSet()) SavedCameraOffset=W->Camera->GetRelativeLocation();
            W->Camera->SetWorldLocation(Vec(1));
            PC->SetControlRotation(FRotator(Num(5),Num(4),0));
            W->Camera->SetFieldOfView(Num(6,86));
        }
        if (Age>.12) End();
        return;
    }
    if(Op=="backview")
    {
        if (SavedCameraOffset.IsSet())
        {
            W->Camera->SetRelativeLocation(SavedCameraOffset.GetValue());
            SavedCameraOffset.Reset();
        }
        G.Overlay->SetVisibility(ESlateVisibility::HitTestInvisible);PC->SetViewTarget(W);W->ShowHands(G.Screen==ERealmScreen::Playing);
        if(ReviewCamera.IsValid())ReviewCamera->Destroy();ReviewCamera.Reset();End();return;
    }
    if(Op=="viewat")
    {
        if(First)
        {
            const FVector Eye=Vec(1),Look=Vec(4);
            if(!ReviewCamera.IsValid())ReviewCamera=G.GetWorld()->SpawnActor<ACameraActor>();
            ReviewCamera->SetActorLocationAndRotation(Eye,(Look-Eye).Rotation());
            auto* Lens=ReviewCamera->GetCameraComponent();Lens->FieldOfView=Num(7,54);Lens->bConstrainAspectRatio=false;Lens->PostProcessSettings=W->Camera->PostProcessSettings;
            G.Overlay->SetVisibility(ESlateVisibility::Collapsed);PC->SetViewTarget(ReviewCamera.Get());W->ShowHands(false);
        }
        if(Age>.14)End();return;
    }
    if(Op=="portrait" || Op=="detail" || Op=="handdetail")
    {
        if(First)
        {
            FVector Focus=FVector::ZeroVector;float Facing=0;bool Found=false;
            if(Op=="handdetail")
            {
                Focus=W->Gauntlet->GetComponentTransform().TransformPosition(FVector(-3,0,1.2));
                Facing=W->Gauntlet->GetComponentRotation().Yaw;Found=true;
            }
            else if(Op=="portrait")
            {
                for(ARealmNode* N:G.Nodes)if(IsValid(N)&&N->Key==FName(*A[1])&&N->IsActive())
                {Focus=N->VisualBounds().Origin;Facing=N->Body->GetComponentRotation().Yaw;Found=true;break;}
            }
            else
            {
                double Best=DBL_MAX;
                for(ARealmBatch* Batch:G.Batches)if(IsValid(Batch) && !Batch->IsHidden() && Batch->Pieces->GetStaticMesh() && Batch->Pieces->GetStaticMesh()->GetName()==A[1])
                    for(int I=0;I<Batch->Pieces->GetInstanceCount();++I)
                    {
                        FTransform Tr;Batch->Pieces->GetInstanceTransform(I,Tr,true);
                        const FVector Center=Tr.TransformPosition(Batch->Pieces->GetStaticMesh()->GetBounds().Origin);
                        const double Dist=FVector::DistSquared(Center,W->GetActorLocation());
                        if(Dist<Best){Best=Dist;Focus=Center;Facing=Tr.Rotator().Yaw;Found=true;}
                    }
            }
            if(!Found){Fail(TEXT("Photographic subject absent"));return;}
            Focus.Z+=Num(5);
            const FVector Eye=Op=="handdetail" ? W->Camera->GetComponentLocation() :
                Focus+FRotator(Num(4,15),Facing+Num(3,34),0).Vector()*Num(2,300);
            if(!ReviewCamera.IsValid())ReviewCamera=G.GetWorld()->SpawnActor<ACameraActor>();
            ReviewCamera->SetActorLocationAndRotation(Eye,(Focus-Eye).Rotation());
            auto* Lens=ReviewCamera->GetCameraComponent();Lens->FieldOfView=Op=="handdetail"?38:53;Lens->bConstrainAspectRatio=false;Lens->PostProcessSettings=W->Camera->PostProcessSettings;
            G.Overlay->SetVisibility(ESlateVisibility::Collapsed);PC->SetViewTarget(ReviewCamera.Get());W->ShowHands(Op=="handdetail");
        }
        if(Age>.12)End();return;
    }
    if(Op=="shot")
    {
        const FString Dir=FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir()/TEXT("Playtest"));
        const FString File=Dir/TEXT("")+TEXT("/")+A[1]+TEXT(".png");
        if(First)
        {
            FVector Eye; FRotator Aim;
            PC->GetPlayerViewPoint(Eye,Aim);
            Record(FString::Printf(TEXT("CAMERA %s %s %s fov=%.2f"),*A[1],*Eye.ToString(),*Aim.ToString(),PC->PlayerCameraManager->GetFOVAngle()));
            if(A.Num()>2)
            {
                ARealmNode* Subject=nullptr;
                for(ARealmNode* N:G.Nodes)if(IsValid(N)&&N->Key==FName(*A[2])){Subject=N;break;}
                if(!Subject||!Subject->IsThreat()){Fail(TEXT("Screenshot encounter absent"));return;}
                Record(FString::Printf(TEXT("TELL %s %s phase=%d remaining=%.3f"),*A[1],*A[2],int(Subject->Attack),Subject->Clock));
            }
            IFileManager::Get().MakeDirectory(*Dir,true);
            FScreenshotRequest::RequestScreenshot(File,true,false);
        }
        if(!First && !FScreenshotRequest::IsScreenshotRequested() && IFileManager::Get().FileSize(*File)>0){End();return;}
        if(Age>8)Fail(TEXT("No rendered screenshot"));return;
    }
    Fail(TEXT("Unknown input"));
}
