// Development-only, reproducible game capture. Each CSV row is
// course index, racer, grid offset in metres, skip frames, keep frames,
// mode, sunset, and optionally camera. Use fixed time and -NoCount.
//
// Modes:
//   0  a race without items
//   1  a race with items
//   2  the driver picker
//   3  the finish: a rival wins, the chosen racer comes second a moment later,
//      and skip and keep count from the moment the results table opens. Here the
//      grid offset is the run-up to the finish line in metres, 0 for the usual 45.
//
// Cameras, for the race itself (modes 0, 1 and the run-up of 3):
//   0  the player's own chase camera, also when the field is left out
//   1  ahead of the car and to one side, looking back at the driver's face
//   2  beside the car at the driver's height, the whole car in the picture
//
// Before the first row the game sits on that row's picker until the opening fade
// is over and the shaders and textures are built. Those frames are not counted.
// -RaceCabinet seats racers 16 to 21 as the rivals.
bool ARaceMode::Reel()
{
    static FString File;
    static const bool Enabled=FParse::Value(FCommandLine::Get(),TEXT("RaceReel="),File);
    if (!Enabled || !bAuto || !FParse::Param(FCommandLine::Get(),TEXT("NoCount"))) return false;
    if (!World3D->Whole() || Soon) return true;
    static TArray<FString> Rows;
    static int Index=-1, Skip=0, Frames=0, At=0, Mode=0, Warm=0, Settled=0, Hold=0;
    static float RunUp=45;
    static bool Placed=false;
    if (Index<0 && !Warm) FFileHelper::LoadFileToStringArray(Rows,*File);
    auto Read=[&](int Row,TArray<int32>& V) {
        TArray<FString> Fields;
        if (!Rows.IsValidIndex(Row)) return false;
        Rows[Row].ParseIntoArray(Fields,TEXT(","),false);
        for (const auto& Field:Fields) V.Add(FCString::Atoi(*Field));
        return (V.Num()==7 || (V.Num()==8 && V[7]>=0 && V[7]<=2)) && Courses.IsValidIndex(V[0]) && V[1]>=0 && V[1]<Racers().Num();
    };
    if (Index<0) {
        TArray<int32> V;
        if (!Warm++ && Read(0,V)) {
            FRaceSetup S=Setup; S.Course=V[0]; S.Racer=V[1]; S.bSunset=V[6]!=0; Preview(S);
        }
        const bool Ready=GetWorld()->GetTimeSeconds()>2.4f && Uman::Ready() && FAssetCompilingManager::Get().GetNumRemainingAssets()==0;
        Settled=Ready ? Settled+1 : 0;
        if (Settled<30 && Warm<5400) return true;
        UE_LOG(LogTemp,Display,TEXT("REEL warm after %d frames, settled=%d"),Warm,Settled);
    }
    if (At>=Skip+Frames) {
        if (FScreenshotRequest::IsScreenshotRequested()) return true;
        if (++Index>=Rows.Num()) { FPlatformMisc::RequestExit(false); return true; }
        TArray<int32> V;
        if (!Read(Index,V)) {
            UE_LOG(LogTemp,Error,TEXT("Invalid RaceReel line %d"),Index);
            FPlatformMisc::RequestExit(false); return true;
        }
        FRaceSetup S=Setup;
        S.Course=V[0]; S.Racer=V[1]; S.bSunset=V[6]!=0; S.bBalagan=V[5]==1;
        Mode=V[5]; Placed=false;
        ReelCamera=V.Num()==8 ? V[7] : 0;
        const float Line=Courses[S.Course].Length-26;
        RunUp=V[2]>0 ? FMath::Clamp(float(V[2]),20.f,200.f) : 45.f;
        ReelFrom=Mode==3 ? Line-RunUp-60 : FMath::Clamp(float(V[2]),0.f,Courses[S.Course].Length-50);
        At=Hold=0; Skip=FMath::Clamp(V[3],0,3600); Frames=FMath::Clamp(V[4],1,1800);
        if (Mode==2) Preview(S); else Begin(S);
        UE_LOG(LogTemp,Display,TEXT("REEL shot=%d racer=%d course=%d mode=%d camera=%d frames=%d"),Index,S.Racer,S.Course,Mode,ReelCamera,Frames);
        return true;
    }
    // A driver seen for the first time may still be building.
    if (Mode==2 && !At && FAssetCompilingManager::Get().GetNumRemainingAssets()>0 && ++Hold<900) return true;
    if (Mode!=2 && Phase!=EPhase::Race && Phase!=EPhase::Done) return true;
    if (Mode==3) {
        AKart& Me=*Player();
        AKart& First=*Karts[PlayerAt ? 0 : Karts.Num()-1];
        const FCourse& C=Course();
        if (!Placed) {
            // One rival just ahead of the chosen racer, everybody else well behind.
            Placed=true;
            RaceClock=(C.Length-RunUp)/19;   // as if they had driven it all
            int Behind=0;
            for (auto& KP:Karts) {
                AKart& K=*KP;
                const int Row=&K==&First ? -1 : &K==&Me ? 0 : ++Behind;
                const float S=C.Length-26-RunUp-Row*8.f, Side=Row<0 ? 1.1f : Row==0 ? -1.1f : Row&1 ? 1.3f : -1.3f;
                const FSpot X=C.At(S);
                K.Sim.Place(Ground(X.P+X.Right*Side),FMath::Atan2(X.Dir.Y,X.Dir.X));
                K.Sim.V=X.Dir*(Row<0 ? 18. : Row==0 ? 15. : 12.);
                K.Along=K.Best=K.Gained=S; K.Side=Side;
            }
            bCut=true;
        }
        // Whatever the two of them think of it, the rival crosses the line first.
        if (!First.bDone && Me.Along>First.Along-4) Me.Sim.V=Me.Sim.V.GetClampedToMaxSize(FMath::Max(4.,First.Sim.V.Size()*.9));
        if (Phase!=EPhase::Done || PhaseTime<=2.4f) return true;
        if (!bStaged) { Stage(); UE_LOG(LogTemp,Display,TEXT("REEL results rank=%d"),Me.Rank); return true; }
    }
    if (At>=Skip) FScreenshotRequest::RequestScreenshot(Folder/FString::Printf(TEXT("shot%02d_%04d.png"),Index,At-Skip),true,false);
    ++At;
    return true;
}

void ARaceMode::FilmReel(AKart& K,float Dt)
{
    // The camera rides with the car. Only its bearing is eased, so the car sits still in the picture and the town goes by.
    static FVector Nose=FVector::ForwardVector;
    static double Flank=1, Reach=1;
    static const AKart* Was=nullptr;
    const FTransform T=K.GetActorTransform();
    const FVector P=T.GetLocation()/100., Forward=T.GetRotation().GetForwardVector().GetSafeNormal2D();
    const bool Fresh=bCut || Was!=&K;
    if (Fresh) { Nose=Forward; Flank=K.Side>0 ? -1 : 1; Reach=1; Was=&K; }   // the side with more road
    else Nose=(Nose+(Forward-Nose)*(1-FMath::Exp(-Dt*5.))).GetSafeNormal();
    const FVector Right(-Nose.Y,Nose.X,0);
    const bool Big=K.Racer>=9, Front=ReelCamera==1;
    const FVector Look=P+Nose*(Front ? .15 : 0.)+FVector(0,0,Front ? (Big ? 1.08 : .72) : (Big ? .88 : .60));
    FVector Offset=Front ? Nose*3.5+Right*Flank*1.7+FVector(0,0,Big ? .62 : .5) : Right*Flank*4.2+FVector(0,0,Big ? .35 : .4);
    // A wall or a stall in the way: come closer, climb a little, and open the lens to keep the same frame.
    FHitResult Hit; FCollisionQueryParams Q(TEXT("Cam"),false);
    double Free=1;
    if (GetWorld()->SweepSingleByObjectType(Hit,Look*100.,(Look+Offset)*100.,FQuat::Identity,FCollisionObjectQueryParams(ECC_WorldStatic),FCollisionShape::MakeSphere(22),Q) && !Hit.bStartPenetrating)
        Free=FMath::Max(.45,double(Hit.Time));
    Reach=Fresh || Free<Reach ? Free : Reach+(Free-Reach)*(1-FMath::Exp(-Dt*2.));
    Offset*=Reach; Offset.Z+=(1-Reach)*.9;
    CamAt=Look+Offset; CamTo=(Look-CamAt).Rotation();
    const double Half=Front ? 1.65 : 1.95;
    CamFov=FMath::RadiansToDegrees(2*FMath::Atan(Half/FMath::Max(1.,Offset.Size())));
    Camera->SetActorLocationAndRotation(CamAt*100.,CamTo);
    Camera->GetCameraComponent()->SetFieldOfView(CamFov);
    K.Behead(false);
    // Nobody stands between the camera and the driver.
    for (auto& O:Karts) if (O!=&K) {
        const FVector Body=O->Sim.Pose.P+FVector(0,0,.6);
        const double Gone=FMath::PointDistToSegment(Body,CamAt,Look);
        // Whoever is already past the front camera is out of the picture, but what flies off their car is not.
        const bool Past=Front && FVector::DotProduct(Body-CamAt,Nose)>0;
        O->SetActorHiddenInGame(Past || (Gone<1.25 && FVector::Dist(Body,CamAt)<FVector::Dist(Look,CamAt)));
    }
    bCut=false; World3D->Pulse(K.Sim.Forward(),0);
}
