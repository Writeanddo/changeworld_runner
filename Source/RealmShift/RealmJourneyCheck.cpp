#include "RealmJourneyCheck.h"
#include "RealmGame.h"
#include "RealmOverlay.h"
#include "Framework/Application/SlateApplication.h"
#include "InputKeyEventArgs.h"
#include "RealmWalker.h"
#include "AudioMixerBlueprintLibrary.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Camera/CameraActor.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/WorldSettings.h"
#include "Misc/CommandLine.h"
#include "Misc/App.h"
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
            // Campaign routes replay the same physical crossing from the normal title screen.
            for(int I=Lines.Num()-1;I>=0;--I)
            {
                const FString Line=Lines[I].TrimStartAndEnd();
                if(!Line.StartsWith(TEXT("include ")))continue;
                const FString Name=Line.Mid(8).TrimStartAndEnd();
                TArray<FString> Inputs;
                if(Name!=FPaths::GetBaseFilename(Name) || !FFileHelper::LoadFileToStringArray(Inputs,*(FPaths::GetPath(Path)/(Name+TEXT(".inputs")))))
                {FPlatformMisc::RequestExitWithStatus(false,2);return;}
                Lines.RemoveAt(I);Lines.Insert(Inputs,I);
            }
            Lines.RemoveAll([](const FString& L){return L.TrimStartAndEnd().IsEmpty() || L.TrimStart().StartsWith(TEXT("#"));});
        }
    }
    if(!Enabled || Done || !G.Overlay || !G.Walker()) return;
    auto* W=G.Walker();auto* PC=Cast<APlayerController>(W->Controller);if(!PC)return;
    if(Index>=Lines.Num()){Done=true;Record(TEXT("PASS"));UE_LOG(LogTemp,Display,TEXT("REALM_CHECK_PASS %s"),*Path);FPlatformMisc::RequestExit(false);return;}
    static FString MotionFile,MotionRows;
    auto Fail=[&](FString Why){if(!MotionFile.IsEmpty())FFileHelper::SaveStringToFile(MotionRows,*MotionFile,FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);Record(FString::Printf(TEXT("FAIL %s at %s side %d"),*Why,*W->GetActorLocation().ToString(),int(G.Active)));FlushLog();UE_LOG(LogTemp,Error,TEXT("REALM_CHECK_FAIL step %d [%s] %s at %s side %d mode %d hint %s"),Index,*Lines[Index],*Why,*W->GetActorLocation().ToString(),int(G.Active),int(W->Move()->MovementMode),*G.Hint());Done=true;FPlatformMisc::RequestExitWithStatus(false,3);};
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
    static TMap<TWeakObjectPtr<ARealmNode>,double> TimedStuns;
    for(auto It=TimedStuns.CreateIterator();It;++It)
    {
        ARealmNode* Spring=It.Key().Get();
        if(!Spring){It.RemoveCurrent();continue;}
        if(Spring->Attack==EStrike::Stunned)continue;
        const double Elapsed=T-It.Value();
        Record(FString::Printf(TEXT("STUN %s observed=%.4f s"),*Spring->Key.ToString(),Elapsed));
        It.RemoveCurrent();
        if(FMath::Abs(Elapsed-4.)>FMath::Max(.050,2.*G.GetWorld()->GetDeltaSeconds())){Fail(TEXT("Stun duration mismatch"));return;}
    }
    struct FActionShot {FName Action,Target; FString File; int32 Serial; float Delay; double Due;};
    static TArray<FActionShot> ActionShots;
    auto* M=W->Move();
    for(int32 J=ActionShots.Num()-1;J>=0;--J)
    {
        auto& Shot=ActionShots[J];
        if(Shot.Due<0)
            for(int32 I=FMath::Max(Shot.Serial+1,M->EventSerial-M->ActionHistorySize+1);I<=M->EventSerial;++I)
            {
                const auto& Action=M->ActionHistory[I%M->ActionHistorySize];
                if(Action.Name==Shot.Action && (Shot.Target.IsNone() || Shot.Target==Action.Target))
                {Shot.Due=T+Shot.Delay;break;}
            }
        Shot.Serial=M->EventSerial;
        if(Shot.Due<0 || T<Shot.Due || FScreenshotRequest::IsScreenshotRequested())continue;
        FScreenshotRequest::RequestScreenshot(FPaths::GetPath(Report)/(Shot.File+TEXT(".png")),true,false);
        Record(FString::Printf(TEXT("SHOT %s hand=%s rotation=%s fov=%.2f"),*Shot.File,*W->Gauntlet->GetRelativeLocation().ToString(),
            *W->Gauntlet->GetRelativeRotation().ToString(),W->Camera->FieldOfView));
        ActionShots.RemoveAt(J);
    }
    static int ReportedAction=0;
    for(int I=FMath::Max(ReportedAction+1,M->EventSerial-M->ActionHistorySize+1);I<=M->EventSerial;++I)
    {
        const auto& E=M->ActionHistory[I%M->ActionHistorySize];
        if(E.Name=="PullStart" || E.Name=="ArrivalArrest" || E.Name=="PullBlocked" || E.Name=="PullInterrupted" || E.Name=="SilkRelease" || E.Name=="MagneticRelease")
            Record(FString::Printf(TEXT("ROPE %s %s clock=%.5f mode=%d at=%s goal=%s arc=%.2f"),*E.Name.ToString(),*E.Target.ToString(),E.PullClock,int(E.Movement),*E.Location.ToString(),*M->Goal.ToString(),M->PullArc));
    }
    ReportedAction=M->EventSerial;
    static int LastEvent=0;
    static double MotionStart=0;
    if(!MotionFile.IsEmpty())
    {
        const FVector P=W->GetActorLocation(),V=W->GetVelocity();
        auto Sample=[&](const FTraversalAction* Action)
        {
            const FName Target=Action ? Action->Target : M->Target ? M->Target->Key : NAME_None;
            const FVector Hand=W->Gauntlet->GetRelativeLocation();
            const FRotator Angles=W->Gauntlet->GetRelativeRotation();
            MotionRows+=FString::Printf(TEXT("%.5f,%.2f,%.2f,%.2f,%.2f,%.2f,%d,%d,%d,%.3f,%.5f,%s,%s,%.2f,%.2f,%s,%s,%.2f,%.2f,%.2f,%.4f,%d,%d,%.5f,%.5f,%.3f,%.2f,%.3f,%.3f,%.3f,%.2f,%.2f,%.3f,%.4f,%s,%.2f,%d,%d,%d,%.2f,%.2f,%.2f,%.2f,%.2f,%.2f,%d,%d,%d,%d,%.3f,%.4f,%.3f,%.5f,%.4f,%d,%.5f,%d,%.2f,%.2f,%.2f,%.2f\n"),
                T-MotionStart,P.X,P.Y,P.Z,V.Size2D(),V.Z,int(M->MovementMode),int(M->TraversalMode()),int(G.Active),
                W->Camera->FieldOfView,FMath::Max(0.,M->CoastUntil-T),*Op,Action?*Action->Name.ToString():TEXT(""),
                Action?Action->Velocity.Size2D():0.,Action?Action->Velocity.Z:0.,Target.IsNone()?TEXT(""):*Target.ToString(),
                W->Wind?*W->Wind->Key.ToString():TEXT(""),W->WallLean,W->SlidePose,V.X,W->GetControlRotation().Yaw,G.RetryFlash>T?1:0,W->Wounded?1:0,(M->CustomMovementMode==Magnetic || M->CustomMovementMode==Silk) ? M->Travel/M->PullRange : 0.f,
                M->Elapsed,M->PullRange,M->PullSpeed,Hand.X,Hand.Y,Hand.Z,Angles.Pitch,Angles.Roll,W->LandingDepth,W->LandingCompression(),
                Action && !Action->Cue.IsNone()?*Action->Cue.ToString():TEXT(""),V.Y,
                M->SlideHeld,W->JumpHeld,PC->IsInputKeyDown(EKeys::LeftShift),W->GetCapsuleComponent()->GetScaledCapsuleHalfHeight(),
                Action?Action->Location.X:P.X,Action?Action->Location.Y:P.Y,Action?Action->Location.Z:P.Z,
                Action?Action->Velocity.X:V.X,Action?Action->Velocity.Y:V.Y,
                PC->IsInputKeyDown(EKeys::W),PC->IsInputKeyDown(EKeys::A),PC->IsInputKeyDown(EKeys::S),PC->IsInputKeyDown(EKeys::D),
                PC->PlayerCameraManager ? PC->PlayerCameraManager->GetCameraRotation().Roll : 0.,FMath::Max(0.,M->WallCoyoteUntil-T),
                M->PullArc,M->Duration,M->ReelPitch,M->Reel.IsValid()?1:0,Action?Action->PullClock:M->Elapsed,Action?int(Action->Movement):int(M->MovementMode),
                G.SafeLocation.X,G.SafeLocation.Y,G.SafeLocation.Z,PC->PlayerCameraManager?PC->PlayerCameraManager->GetCameraRotation().Pitch:0.);
        };
        // A rope release and a wall catch can occupy the same physics frame. Keep both applied impulses.
        if(LastEvent==M->EventSerial)Sample(nullptr);
        else for(int32 I=FMath::Max(LastEvent+1,M->EventSerial-M->ActionHistorySize+1);I<=M->EventSerial;++I)
            Sample(&M->ActionHistory[I%M->ActionHistorySize]);
        LastEvent=M->EventSerial;
    }
    if(Op=="motionbegin")
    {
        MotionFile=FPaths::GetPath(Report)/(A[1]+TEXT(".csv"));MotionStart=T;LastEvent=W->Move()->EventSerial;
        MotionRows=TEXT("seconds,x_cm,y_cm,z_cm,horizontal_cm_s,vertical_cm_s,movement,custom,realm,fov,coast_remaining_s,input,event,event_horizontal_cm_s,event_vertical_cm_s,target,wind,wall_roll,slide_pose,vx_cm_s,yaw_deg,retry,wounded,pull_fraction,pull_elapsed_s,pull_range_cm,pull_speed_cm_s,hand_x_cm,hand_y_cm,hand_z_cm,hand_pitch_deg,hand_roll_deg,land_depth_cm,land_compression,cue,vy_cm_s,slide_key,jump_key,shift_key,capsule_half_cm,event_x,event_y,event_z,event_vx,event_vy,w_down,a_down,s_down,d_down,camera_roll_deg,wall_grace_s,pull_arc_cm,pull_duration_s,reel_pitch,reel_active,event_pull_clock_s,event_movement,safe_x,safe_y,safe_z,camera_pitch_deg\n");
        End();return;
    }
    static float PreviousUnfocusedGain=0,PreviousMasterGain=1;
    if(Op=="mixbegin")
    {
        PreviousUnfocusedGain=FApp::GetUnfocusedVolumeMultiplier();
        PreviousMasterGain=FApp::GetVolumeMultiplier();
        FApp::SetUnfocusedVolumeMultiplier(1.f);
        FApp::SetVolumeMultiplier(1.f);
        UAudioMixerBlueprintLibrary::StartRecordingOutput(&G,26.f);
        End();return;
    }
    if(Op=="mixend")
    {
        const FString Dir=FPaths::GetPath(Report),Name=A.IsValidIndex(1)?A[1]:TEXT("P1SContactMix");
        if(First)UAudioMixerBlueprintLibrary::StopRecordingOutput(&G,EAudioRecordingExportType::WavFile,Name,Dir);
        if(!First && IFileManager::Get().FileSize(*(Dir/(Name+TEXT(".wav"))))>44)
        {
            FApp::SetUnfocusedVolumeMultiplier(PreviousUnfocusedGain);
            FApp::SetVolumeMultiplier(PreviousMasterGain);
            End();
        }
        else if(Age>8)Fail(TEXT("Missing master mix recording"));
        return;
    }
    if(Op=="motionend")
    {
        if(MotionFile.IsEmpty() || !FFileHelper::SaveStringToFile(MotionRows,*MotionFile,FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM)){Fail(TEXT("Missing velocity trace"));return;}
        MotionFile.Empty();MotionRows.Empty();End();return;
    }
    if(Op=="shoton")
    {
        if(FParse::Param(FCommandLine::Get(),TEXT("RealmFlowCaptures")))
            ActionShots.Add({FName(*A[1]),A.IsValidIndex(4)?FName(*A[4]):NAME_None,A[2],M->EventSerial,float(Num(3)),-1.});
        End();return;
    }
    if(Op=="support" || Op=="stunned")
    {
        for(ARealmNode* N:G.Nodes) if(IsValid(N) && N->Key==FName(*A[1]) && N->Attack==EStrike::Stunned)
        {
            if(Op=="stunned" || (W->GetMovementBase() && W->GetMovementBase()->GetOwner()==N)){End();return;}
        }
        if(Age>.55)Fail(TEXT("Expected the countered route obstacle"));return;
    }
    if(Op=="untilmode")
    {
        if(W->Move()->TraversalMode()==int(Num(1)))End();else if(Age>1.9)Fail(TEXT("Traversal not acquired"));return;
    }
    if(Op=="flowshot")
    {
        if(FParse::Param(FCommandLine::Get(),TEXT("RealmFlowCaptures")))
        {
            const FString File=FPaths::GetPath(Report)/(A[1]+TEXT(".png"));
            FScreenshotRequest::RequestScreenshot(File,true,false);
        }
        End();return;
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
    auto KeyEvent=[&](FKey Key,bool Down)
    { PC->InputKey(FInputKeyEventArgs::CreateSimulated(Key,Down?IE_Pressed:IE_Released,Down?1.f:0.f)); };
    if(Op=="imecheck")
    {
        const bool Offscreen=FParse::Param(FCommandLine::Get(),TEXT("RenderOffscreen"));
        if(Offscreen){Record(TEXT("IME offscreen: native-window check runs separately"));End();return;}
        uint32 Layout=0;
        if(!G.IsGameplayImeDetached(Layout)){Fail(TEXT("Gameplay HWND still has an IME context"));return;}
        Record(FString::Printf(TEXT("IME native gameplay HWND: ImmGetContext=NULL HKL=0x%08X"),Layout));End();return;
    }
    if(Op=="pressatx")
    {
        const double HalfFrame=FMath::Max(0.,W->GetVelocity().X)*G.GetWorld()->GetDeltaSeconds()*.5;
        if(W->GetActorLocation().X+HalfFrame>=Num(1))
        {
            Record(FString::Printf(TEXT("INPUT_AT_X %s x=%.2f"),*A[2],W->GetActorLocation().X));
            KeyEvent(FKey(*A[2]),true);End();
        }
        else if(Age>12)Fail(TEXT("Did not reach input landmark"));
        return;
    }
    if(Op=="slidebrakestop")
    {
        static FVector Start;
        if(First)
        {
            if(!M->InSlide){Fail(TEXT("Brake must start in a slide"));return;}
            Start=W->GetActorLocation();KeyEvent(EKeys::W,false);
        }
        if(!First && W->GetVelocity().Size2D()<1)
        {
            const double Travel=FVector::Dist2D(Start,W->GetActorLocation());
            Record(FString::Printf(TEXT("SLIDE_BRAKE elapsed=%.5f travel_cm=%.2f x=%.2f"),Age,Travel,W->GetActorLocation().X));
            if(Age>.18001 || Travel>95.01 || !M->IsMovingOnGround())Fail(TEXT("Slide stop exceeded time, distance or support"));else End();
        }
        else if(Age>.18)Fail(TEXT("Slide did not stop in time"));
        return;
    }
    if(Op=="shiftatwall")
    {
        static bool Pressed=false;
        if(First)Pressed=false;
        ARealmNode* Wall=nullptr;
        for(ARealmNode* N:G.Nodes)if(IsValid(N) && N->Kind==ERealmKind::RunWall && N->Key==FName(*A[1])){Wall=N;break;}
        if(!Wall){Fail(TEXT("Wall not loaded"));return;}
        if(Pressed && Wall->IsActive())
        {
            KeyEvent(EKeys::LeftShift,false);
            if(M->Target!=Wall || M->CustomMovementMode!=WallRunning)Fail(TEXT("Late shift did not make contact"));else End();
            return;
        }
        const float Depth=W->GetCapsuleComponent()->GetScaledCapsuleRadius()-
            Wall->GetActorTransform().InverseTransformPosition(W->GetActorLocation()).Y*Wall->Destination.Y;
        if(!Pressed && Depth>=Num(2))
        {
            Record(FString::Printf(TEXT("LATE_SHIFT_KEY %s capsule_front_depth_cm=%.3f"),*A[1],Depth));
            KeyEvent(EKeys::LeftShift,true);Pressed=true;
        }
        if(Age>1.6){if(Pressed)KeyEvent(EKeys::LeftShift,false);Fail(TEXT("Missed late wall handoff"));}
        return;
    }
    if(Op=="untily")
    {
        if(W->GetActorLocation().Y>=Num(1))End();else if(Age>2)Fail(TEXT("Lateral waypoint not reached"));return;
    }
    if(Op=="clearance")
    {
        if(!ScanNorthBridgeClearance(G,FPaths::GetPath(Report)/TEXT("NorthBridgeClearance.json")))
            Fail(TEXT("Cooked mesh clearance scan failed; see NorthBridgeClearance.json"));
        else End();
        return;
    }
    if(Op=="noslide")
    {
        if(M->InSlide || W->GetVelocity().Size2D()>5.)Fail(TEXT("Slide launched from a standstill"));else End();return;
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
    if(Op=="brakecheck")
    {
        static FVector Start,Axis;
        const bool Reverse=A.IsValidIndex(1) && A[1]=="reverse";
        if(First)
        {
            if(!M->IsMovingOnGround() || !PC->IsInputKeyDown(EKeys::W)){Fail(TEXT("Brake setup needs forward input on level ground"));return;}
            Axis=W->GetActorForwardVector().GetSafeNormal2D();M->Velocity=Axis*1200.;M->StartCoast();
            Start=W->GetActorLocation();KeyEvent(EKeys::W,false);if(Reverse)KeyEvent(EKeys::S,true);
            return;
        }
        const double Speed=FVector::DotProduct(W->GetVelocity(),Axis),Distance=FVector::Dist2D(W->GetActorLocation(),Start);
        if(Speed<=.1)
        {
            if(Reverse)KeyEvent(EKeys::S,false);
            Record(FString::Printf(TEXT("BRAKE %s from=1200 seconds=%.5f cm=%.3f final=%.3f"),Reverse?TEXT("reverse"):TEXT("release"),Age,Distance,Speed));
            if(Age>.1801 || Distance>130.01 || FMath::Abs(Speed)>.1)Fail(TEXT("Stop limit exceeded"));else End();
        }
        else if(Age>.18)Fail(TEXT("Forward motion after stop deadline"));
        return;
    }
    if(Op=="railstopped")
    {
        if(M->CustomMovementMode!=Riding || !M->Target || !M->Target->Key.IsEqual("IntakeRail") ||
            !M->Velocity.IsNearlyZero(.1) || FVector::Distance(W->GetActorLocation(),M->Target->Home+M->Target->Destination)>4)
            Fail(TEXT("Did not hold at the rail break"));else End();
        return;
    }
    if(Op=="guardstop")
    {
        if(!W->Wounded || !W->HitSource.IsValid() || W->HitSource->Key!=FName(*A[1]) ||
           !M->IsMovingOnGround() || FMath::Abs(W->GetActorLocation().X-Num(2))>85)
            Fail(TEXT("Active field did not block and hurt a grounded runner"));else End();
        return;
    }
    if(Op=="gateblocked")
    {
        const double X=W->GetActorLocation().X;
        if(!M->IsMovingOnGround() || M->InSlide || X<Num(1)-110 || X>=Num(1)-25 || W->GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight()<87)
            Fail(TEXT("Standing capsule was not stopped by the lowered gate"));else End();
        return;
    }
    if(Op=="nohook")
    {
        W->UpdateAim();
        if(W->AimHook || M->CustomMovementMode==Magnetic || M->CustomMovementMode==Silk || M->CustomMovementMode==Riding)Fail(TEXT("Unavailable hook acquired"));
        else End();return;
    }
    if(Op=="lockedskills")
    {
        if(M->InSlide || M->SlideHeld || M->TraversalMode()!=0 || W->LastPulse>=0 || W->AimHook || W->NearCounter ||
            G.Has("SlideWall") || G.Has("Grapple") || G.Has("PulseReady"))Fail(TEXT("Early action or prompt"));
        else End();return;
    }
    if(Op=="heldarrest")
    {
        static int Seen;if(First)Seen=M->EventSerial;
        if(!PC->IsInputKeyDown(EKeys::W)){Fail(TEXT("Held arrival requires forward input"));return;}
        for(int I=FMath::Max(Seen+1,M->EventSerial-M->ActionHistorySize+1);I<=M->EventSerial;++I)
        {
            const auto& E=M->ActionHistory[I%M->ActionHistorySize];
            if(E.Name=="PullBlocked"){Fail(TEXT("Close catch hit its supporting pad early"));return;}
            if(E.Name!="ArrivalArrest")continue;
            if(E.Target!=FName(*A[1]) || E.Movement!=MOVE_Walking || !E.Velocity.IsNearlyZero(.01) || E.PullClock<.29999f)
                Fail(TEXT("Held arrival failed its clock, walking or velocity check"));
            else {Record(FString::Printf(TEXT("HELD_ARREST %s %.5f s; walking; speed=0"),*A[1],E.PullClock));End();}
            return;
        }
        Seen=M->EventSerial;if(Age>2)Fail(TEXT("Missing held-input arrival"));return;
    }
    if(Op=="arrival")
    {
        if(PC->IsInputKeyDown(EKeys::W) || PC->IsInputKeyDown(EKeys::A) || PC->IsInputKeyDown(EKeys::S) || PC->IsInputKeyDown(EKeys::D))
        {Fail(TEXT("Arrival must be hands-off"));return;}
        if(M->IsMovingOnGround() && M->Velocity.IsNearlyZero(.1))
        {
            const double Error=FVector::Dist2D(W->GetActorLocation(),Vec(1));
            Record(FString::Printf(TEXT("ARREST x=%.2f y=%.2f center_error_cm=%.3f speed=%.3f"),W->GetActorLocation().X,W->GetActorLocation().Y,Error,M->Velocity.Size()));
            if(Error>.05 || FMath::Abs(W->GetActorLocation().Z-Num(3))>4)Fail(TEXT("Outside platform centre"));else End();
        }
        else if(Age>5)Fail(TEXT("Did not settle on centre"));return;
    }
    if(Op=="air")
    {
        if(!M->IsFalling())Fail(TEXT("Expected airborne transfer"));else End();return;
    }
    if(Op=="rider")
    {
        if(!M->Target || M->Target->Key!=FName(*A[1]))Fail(TEXT("Missed the route surface"));else End();return;
    }
    if(Op=="groundcounter")
    {
        ARealmNode* N=nullptr;
        for(ARealmNode* Candidate:G.Nodes)if(IsValid(Candidate) && Candidate->Key==FName(*A[1])){N=Candidate;break;}
        if(!N || N->Attack!=EStrike::Stunned || !M->IsMovingOnGround() || FMath::Abs(M->Velocity.Z)>.1 || T-W->LastPulse>.4)
        {Fail(TEXT("Ground counter did not leave both feet planted"));return;}
        Record(FString::Printf(TEXT("GROUND_COUNTER %s vz=%.3f stun_remaining=%.4f"),*A[1],M->Velocity.Z,N->Clock));
        TimedStuns.Add(N,W->LastPulse);End();return;
    }
    if(Op=="deckprobe")
    {
        FHitResult Hit;
        FCollisionQueryParams Q(SCENE_QUERY_STAT(CourseProbe),false,W);
        const FVector From=Vec(2);
        const bool Ground=G.GetWorld()->LineTraceSingleByChannel(Hit,From+FVector(0,0,10),From-FVector(0,0,20),ProbeFor(Num(1)==0?ERealmSide::Iron:ERealmSide::Cloud),Q) && M->IsWalkable(Hit);
        if(Ground!=(Num(5)>0))Fail(TEXT("Realm floor mismatch"));else End();return;
    }
    if(Op=="bufferhook")
    {
        static double PressTime=-1;static bool Aimed=false;
        if(First)
        {
            W->UpdateAim();
            if(W->AimHook || M->IsPulling()){Fail(TEXT("Buffer must start without a target"));return;}
            Aimed=false;PressTime=-1;KeyEvent(EKeys::RightMouseButton,true);
        }
        if(PressTime<0 && W->HookBufferedUntil>=0)PressTime=W->HookBufferedUntil-.14;
        if(PressTime>=0 && !Aimed && T-PressTime>=.09)
        {
            for(ARealmNode* N:G.Nodes)if(IsValid(N) && N->Key==FName(*A[1]))
                {PC->SetControlRotation((N->Home-W->Camera->GetComponentLocation()).Rotation());Aimed=true;W->UpdateAim();break;}
        }
        if(M->IsPulling() && M->Target->Key==FName(*A[1]))
        {
            KeyEvent(EKeys::RightMouseButton,false);
            const double Gap=W->HookTime-PressTime;
            Record(FString::Printf(TEXT("BUFFER preinput=%.5f s target=%s"),Gap,*A[1]));
            if(!Aimed || Gap<.08999 || Gap>.14001)Fail(TEXT("Hook missed its buffered window"));else End();
        }
        else if(Age>.6){KeyEvent(EKeys::RightMouseButton,false);Fail(TEXT("Buffered button did not catch"));}return;
    }
    if(Op=="slopesafe")
    {
        const FVector Standing=W->GetActorLocation()+FVector::UpVector*(88.f-W->GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
        if(!M->InSlide || T-M->SlideStart<.55 || M->CurrentFloor.HitResult.ImpactNormal.Z>.94 ||
            !G.bHasSafe || FVector::Distance(Standing,G.SafeLocation)>35 || !W->SupportsStanding(G.SafeLocation,G.Active))
        {Fail(TEXT("Crouched slope did not cache a clear standing point"));return;}
        Record(FString::Printf(TEXT("SLOPE_SAFE held=%.4f half=%.2f normal_z=%.3f stand=%s cached=%s"),T-M->SlideStart,
            W->GetCapsuleComponent()->GetScaledCapsuleHalfHeight(),M->CurrentFloor.HitResult.ImpactNormal.Z,*Standing.ToString(),*G.SafeLocation.ToString()));
        End();return;
    }
    if(Op=="boundretry")
    {
        if(First)
        {
            const FVector At=A[1]=="killz" ? FVector(0,0,G.GetWorldSettings()->KillZ-500.) : FVector(HALF_WORLD_MAX+500.,0,0);
            W->SetActorLocation(At,false,nullptr,ETeleportType::TeleportPhysics);
            W->CheckStillInWorld();
            if(W->IsActorBeingDestroyed() || !W->GetActorEnableCollision() || !W->GetActorLocation().Equals(G.SafeLocation,1.) || G.RetryFlash<=T)
            {Fail(TEXT("World-bound recovery lost the pawn, collision or safe position"));return;}
        }
        if(Age>.45)
        {
            if(!G.InPlay() || !M->IsMovingOnGround() || G.RetryFlash>T)Fail(TEXT("World-bound recovery did not settle"));
            else {Record(TEXT("BOUNDS_RECOVER ")+A[1]+TEXT(" walking; collision=1; retry=0"));End();}
        }return;
    }
    if(Op=="blocksafe")
    {
        FHitResult Floor;FCollisionQueryParams Q(SCENE_QUERY_STAT(TestOccupiedRetry),false,W);
        const FVector From=G.SafeLocation;
        if(!G.bHasSafe || !G.GetWorld()->LineTraceSingleByChannel(Floor,From,From-FVector(0,0,140),ProbeFor(G.SafeSide),Q))
        {Fail(TEXT("No saved supporting floor to obstruct"));return;}
        G.SafeLocation=Floor.ImpactPoint-FVector(0,0,6);
        for(float Lift : {0.f,2.f,6.f})if(W->SupportsStanding(G.SafeLocation+FVector::UpVector*Lift,G.SafeSide))
        {Fail(TEXT("Test candidate unexpectedly clear"));return;}
        Record(TEXT("BLOCKED_SAFE ")+G.SafeLocation.ToString());End();return;
    }
    if(Op=="recover")
    {
        static int Serial;static bool Returned;static double RecoveredAt;static FVector Crossing;
        const bool Checkpoint=A[1]=="checkpoint";
        if(First){Serial=M->EventSerial;Returned=false;Crossing=FVector::ZeroVector;}
        for(int I=FMath::Max(Serial+1,M->EventSerial-M->ActionHistorySize+1);I<=M->EventSerial;++I)
        {
            const auto& E=M->ActionHistory[I%M->ActionHistorySize];
            if(E.Name=="FallThreshold")Crossing=E.Location;
            if(E.Name!="SafeRespawn" && E.Name!="CheckpointRespawn")continue;
            if(Returned || Crossing.IsZero() || Crossing.Z<-2500. || E.Location.Z-Crossing.Z<850. ||
                (E.Name=="CheckpointRespawn")!=Checkpoint){Fail(TEXT("Wrong or repeated fall recovery"));return;}
            if(Checkpoint)
            {
                ARealmNode* Entry=nullptr;
                for(ARealmNode* N:G.Nodes)if(IsValid(N) && N->Chapter==G.State->Chapter && N->Key==G.State->Checkpoint){Entry=N;break;}
                if(!Entry || !E.Location.Equals(Entry->Home+Entry->Destination,.1)){Fail(TEXT("Missed saved checkpoint"));return;}
            }
            RecoveredAt=T;Returned=true;KeyEvent(EKeys::W,false);KeyEvent(EKeys::C,false);
            Record(FString::Printf(TEXT("RECOVER %s threshold=%s same_tick_to=%s"),*A[1],*Crossing.ToString(),*E.Location.ToString()));
        }
        Serial=M->EventSerial;
        if(W->GetActorLocation().Z<-2500){Fail(TEXT("Walker crossed the hard lower bound"));return;}
        if(Returned && T-RecoveredAt>.45)
        {
            if(!G.InPlay() || G.RetryFlash>T || !M->IsMovingOnGround() || !W->SupportsStanding(W->GetActorLocation(),G.Active))
                Fail(TEXT("Retry did not settle with clear standing room and flash off"));
            else {Record(TEXT("RECOVER_STABLE walking; retry=0"));End();}
        }
        else if(Age>6)Fail(TEXT("No fall recovery"));return;
    }
    if(Op=="menuretry")
    {
        if(First)
        {
            if(!G.InPlay()){Fail(TEXT("Gameplay required for pause retry"));return;}
            G.PauseKey();if(G.Screen!=ERealmScreen::Pause){Fail(TEXT("Pause menu failed to open"));return;}
            G.Choose(1);
            if(G.RetryFlash<=T || !W->GetActorLocation().Equals(G.SafeLocation,.1)){Fail(TEXT("Menu retry did not relocate"));return;}
        }
        if(Age>.45)
        {
            if(!G.InPlay() || G.RetryFlash>T || !M->IsMovingOnGround())Fail(TEXT("Menu retry did not return control"));
            else {Record(TEXT("MENU_RETRY walking; retry=0"));End();}
        }return;
    }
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
        if(!A.IsValidIndex(1) || W->ImpulseSource!=FName(*A[1]) || !FMath::IsNearlyEqual(W->ImpulseVelocity.Size2D(),1150.,.1) || !FMath::IsNearlyEqual(W->ImpulseVelocity.Z,695.,.1) || T-W->LastBounce>.8)
            Fail(TEXT("Missing fresh pulse launch"));
        else
        {
            for(ARealmNode* N:G.Nodes)if(IsValid(N) && N->Key==W->ImpulseSource && N->Attack==EStrike::Stunned){TimedStuns.Add(N,W->LastBounce);break;}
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
        if (!SavedCameraOffset.IsSet()) SavedCameraOffset=W->Camera->GetRelativeLocation();
        PC->SetControlRotation(FRotator(Num(5),Num(4),0));
        W->Camera->SetWorldLocation(Vec(1));
        W->Camera->SetFieldOfView(Num(6,86));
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
