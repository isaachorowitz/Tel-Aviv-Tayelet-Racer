#include "Festival.h"
#include "ProceduralMeshComponent.h"
#include "RaceMode.h"
#include "Effects.h"
#include "Engine/World.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "GameFramework/PlayerController.h"
#include "Engine/StaticMeshActor.h"
#include "Components/StaticMeshComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Components/InstancedStaticMeshComponent.h"
using namespace Race;

void ARaceMode::ClearProps()
{
    for (auto Board : Boards) if (Board.IsValid()) Board->DestroyComponent();
    Boards.Reset(); Bypass={}; Pads[0]=Pads[1]=0;
    for (AActor* A : Props) if (A) A->Destroy();
    Props.Reset();
    for (auto& K:Commuters) if (K) K->Destroy();
    Commuters.Reset();
    if (PaceKart) PaceKart->Destroy();
    PaceKart=nullptr;
}
void ARaceMode::DrawProps()
{
    if (!IsRunningDedicatedServer() && FApp::CanEverRender()) BuildBoards();
    Bypass=Setup.bBalagan ? FBypass::For(Course()) : FBypass{};
    for (int32 I=0;I<2;++I) Pads[I]=Setup.bBalagan ? FRamp::Find(Course(),I) : 0;
    UE_LOG(LogTemp,Display,TEXT("RACE_RAMPS %s %.0f %.0f lane %.0f to %.0f"),*Course().Id,Pads[0],Pads[1],Bypass.Start,Bypass.End);
    if (!bTestCup && bRecordEligible && Passport.bGhost)
    {
        if (ClubCourse==Setup.Course && bClubItems==Setup.bBalagan && ClubLine.Num()>1)
        { Tourney.Target=ClubLine; Tourney.GhostRacer=ClubRacer; }
        else Tourney.LoadRun(Setup.Course,Setup.bBalagan,Course().Length);
        if (Tourney.Target.Num()>1)
        {
            PaceKart=GetWorld()->SpawnActor<AKart>();
            PaceKart->Dress(Tourney.GhostRacer,1);
            PaceKart->SetActorHiddenInGame(true);
        }
    }
    if (!Setup.bBalagan || IsRunningDedicatedServer() || !FApp::CanEverRender()) return;
    auto* Box=LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Cube.Cube"));
    if (!Box) return;
    auto* Mat=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Race/Materials/M_Prop.M_Prop"));
    auto Color=[Mat](UStaticMeshComponent* Component,FLinearColor Tint){
        if (!Mat) return;
        auto* M=UMaterialInstanceDynamic::Create(Mat,Component);
        M->SetVectorParameterValue(TEXT("Tint"),Tint);
        Component->SetMaterial(0,M);
    };
    for (int32 I=0;I<8;++I)
    {
        const float S=FFestival::Prop(Course(),I);
        if (Quiet(Course(),S)) { Props.Add(nullptr); continue; }
        const auto X=Course().At(S);
        auto* A=GetWorld()->SpawnActor<AStaticMeshActor>();
        Props.Add(A);
        auto* Mesh=A->GetStaticMeshComponent();
        Mesh->SetMobility(EComponentMobility::Movable);
        Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Mesh->SetStaticMesh(Box);
        Color(Mesh,FLinearColor(.95,.23,.03));
        const auto P=X.P+X.Right*FFestival::Lane(Course(),I)+FVector(0,0,.28);
        A->SetActorLocationAndRotation(P*100.,X.Dir.Rotation());
        A->SetActorScale3D(FVector(.55,.55,.56));
    }
    for (float Lip : Pads) DrawRamp(Lip);
    if (Bypass.Start>0) {
        // Identical height function for the road contacts and the rendered upper lane.
        auto* Support=GetWorld()->SpawnActor<AStaticMeshActor>();
        Props.Add(Support);
        Support->GetStaticMeshComponent()->SetMobility(EComponentMobility::Movable);
        for (int32 Accent=0;Accent<2;++Accent) {
            auto* Parts=NewObject<UInstancedStaticMeshComponent>(Support);
            Parts->SetMobility(EComponentMobility::Movable);
            Parts->SetStaticMesh(Box); Parts->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Color(Parts,Accent ? FLinearColor(.05f,.98f,.62f) : FLinearColor(.15f,.28f,.35f));
            Parts->RegisterComponent();
            auto Spot=[&](float S) {
                const auto X=Course().At(S);
                return X.P+X.Right*Bypass.Center+FVector(0,0,Bypass.Height(S)+.01f);
            };
            for (float S=Bypass.Start;S<Bypass.End;S+=2) {
                const auto A=Spot(S), Z=Spot(FMath::Min(S+2,Bypass.End)), V=Z-A;
                if (!Accent) Parts->AddInstance(FTransform(V.Rotation(),((A+Z)*.5-FVector(0,0,.10))*100,FVector(V.Size()+.07,Bypass.Wide*2+.06,.2)),true);
                else for (float Side:{-1.f,1.f}) {
                    const FVector Edge=Course().At(S+1).Right*(Side*(Bypass.Wide-.1f));
                    Parts->AddInstance(FTransform(V.Rotation(),((A+Z)*.5+Edge+FVector(0,0,.025))*100,FVector(V.Size()+.07,.16,.05)),true);
                }
            }
        }
    }
    if (Setup.Course==9 || Setup.Course==6) for (int32 I=0;I<2;++I) {
        auto* Taxi=GetWorld()->SpawnActor<AKart>(); Taxi->Dress(14,1); Taxi->SetActorHiddenInGame(true);
        Commuters.Add(Taxi);
    }
}
void ARaceMode::DrawRamp(float Lip)
{
    if (Lip<=0) return;
    auto* A=GetWorld()->SpawnActor<AActor>(); Props.Add(A);
    auto* Mesh=NewObject<UProceduralMeshComponent>(A); A->SetRootComponent(Mesh); Mesh->RegisterComponent(); Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    auto* Mat=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Race/Materials/M_Prop.M_Prop"));
    struct FPart { TArray<FVector> P, N; TArray<int32> I; } Parts[3];
    auto Quad=[&](FPart& Q,const FVector& A0,const FVector& B0,const FVector& C0,const FVector& D0,FVector Face)
    {
        FVector N=FVector::CrossProduct(B0-A0,D0-A0).GetSafeNormal(); if (FVector::DotProduct(N,Face)<0) N=-N;
        const int32 At=Q.P.Num(); for (const FVector& V : {A0,B0,C0,D0}) { Q.P.Add(V*100.); Q.N.Add(N); }
        for (int32 K : {0,1,2,0,2,3,0,2,1,0,3,2}) Q.I.Add(At+K);
    };
    // The road under each corner, then the same height the wheels climb.
    auto Spot=[&](float S,float U,float Over) { const FSpot X=Course().At(S); return Ground(X.P+X.Right*(X.Half*U))+FVector(0,0,FRamp::Height(FMath::Min(S-Lip,0.f))*(Over<0 ? 0 : 1)+Over); };
    const FSpot End=Course().At(Lip); const FVector Up=FVector::UpVector;
    constexpr int32 Rows=9, Lanes=8; const float First=Lip-FRamp::Long;
    for (int32 R=0;R<Rows;++R)
    {
        const float S=First+FRamp::Long*R/Rows, T=First+FRamp::Long*(R+1)/Rows;
        for (int32 L=0;L<Lanes;++L) { const float U=-.99f+1.98f*L/Lanes, W=-.99f+1.98f*(L+1)/Lanes; Quad(Parts[0],Spot(S,U,.012f),Spot(T,U,.012f),Spot(T,W,.012f),Spot(S,W,.012f),Up); }
        for (float U : {-.99f,.99f}) Quad(Parts[2],Spot(S,U,-.05f),Spot(T,U,-.05f),Spot(T,U,.012f),Spot(S,U,.012f),End.Right*U);
    }
    for (int32 L=0;L<Lanes;++L) { const float U=-.99f+1.98f*L/Lanes, W=-.99f+1.98f*(L+1)/Lanes; Quad(Parts[2],Spot(Lip,U,-.05f),Spot(Lip,U,.012f),Spot(Lip,W,.012f),Spot(Lip,W,-.05f),End.Dir); }
    // Arrows that point the way it throws you, and a pale lip that shows its edge from far away.
    const int32 Arrows=FMath::Max(2,FMath::RoundToInt(End.Half/1.5f)); const float Span=.94f/Arrows;
    for (int32 N=0;N<Arrows;++N) for (float From : {.55f,1.75f,2.95f}) for (float Side : {-1.f,1.f}) for (int32 K=0;K<3;++K)
    {
        const float Mid=-.94f+Span*(2*N+1), U=Mid+Side*Span*.72f*K/3, W=Mid+Side*Span*.72f*(K+1)/3, S=First+From+.75f*(1-K/3.f), T=First+From+.75f*(1-(K+1)/3.f);
        Quad(Parts[1],Spot(S,U,.03f),Spot(S+.42f,U,.03f),Spot(T+.42f,W,.03f),Spot(T,W,.03f),Up);
    }
    for (int32 L=0;L<Lanes;++L) { const float U=-.99f+1.98f*L/Lanes, W=-.99f+1.98f*(L+1)/Lanes; Quad(Parts[1],Spot(Lip-.16f,U,.03f),Spot(Lip,U,.03f),Spot(Lip,W,.03f),Spot(Lip-.16f,W,.03f),Up); }
    const FLinearColor Tint[]={FLinearColor(1,.42f,.03f),FLinearColor(1,.93f,.74f),FLinearColor(.42f,.13f,.02f)};
    for (int32 I=0;I<3;++I)
    {
        Mesh->CreateMeshSection(I,Parts[I].P,Parts[I].I,Parts[I].N,{},{},{},false);
        if (Mat) { auto* M=UMaterialInstanceDynamic::Create(Mat,Mesh); M->SetVectorParameterValue(TEXT("Tint"),Tint[I]); Mesh->SetMaterial(I,M); }
    }
}
void ARaceMode::BeginCup()
{
    Tourney.Round=0;
    for (int32& P : Tourney.Points) P=0;
    for (int32 I=0;I<4;++I) Tourney.Tracks[I]=(Setup.Course+I*3)%Courses.Num();
    FRaceSetup S=Setup; S.Field=8; Begin(S);
}
void ARaceMode::AdvanceCup()
{
    if (Tourney.Round<0 || Tourney.Round>=3) { Tourney.Round=-1; ToMenu(); return; }
    FRaceSetup S=Setup; S.Course=Tourney.Tracks[++Tourney.Round]; Begin(S);
}

static void TraceKart(AKart& K,const FCourse& C,const TArray<FTracePoint>& Line,float Time,float Dt,TFunctionRef<float(float,float)> Rise)
{
    int32 I=1;
    while (I+1<Line.Num() && Line[I].Time<Time) ++I;
    const auto& A=Line[I-1]; const auto& B=Line[I];
    const float T=FMath::Clamp((Time-A.Time)/FMath::Max(.001f,B.Time-A.Time),0.f,1.f);
    K.Along=FMath::Lerp(A.Along,B.Along,T); K.Side=FMath::Lerp(A.Side,B.Side,T);
    const auto X=C.At(K.Along); const float Lift=Rise(K.Along,K.Side);
    K.Sim.Place(X.P+X.Right*K.Side+FVector(0,0,Lift),FMath::Atan2(X.Dir.Y,X.Dir.X));
    K.Sim.V=X.Dir*((B.Along-A.Along)/FMath::Max(.01f,B.Time-A.Time));
    K.Show(1,Dt);
}
void ARaceMode::FestivalStep(float Dt)
{
    UpdateBoards();
    auto& F=Tourney; const auto& C=Course();
    if (bRecordEligible && Player())
    {
        if (F.bSign) F.Visible+=Dt;
        F.bSign=false;
        // Keep the final six seconds dense and decimate older samples for long runs.
        if (F.Line.Num()>=510) {
            for (int32 I=1;I<=235;++I) F.Line[I]=F.Line[I*2];
            F.Line.RemoveAt(236,235,EAllowShrinking::No);
        }
        if (!F.Line.Num() || RaceClock>=F.Line.Last().Time+.24f)
            F.Line.Add({RaceClock,Player()->Along,Player()->Side});
        if (PaceKart && F.Target.Num()>1)
        {
            TraceKart(*PaceKart,C,F.Target,RaceClock,Dt,[this](float A,float Side) { return Rise(A,Side); });
            PaceKart->SetActorHiddenInGame(RaceClock>=F.Target.Last().Time || FMath::Abs(PaceKart->Along-Player()->Along)<3);
        }
    }
    if (!Setup.bBalagan) return;
    float Cars[2]{}, Offsets[2]{};
    const bool TrafficOn=Setup.Course==9 || Setup.Course==6;
    if (TrafficOn) for (int32 I=0; I<2; ++I) {
        Cars[I]=C.Length*(I?.44f:.17f)+RaceClock*8.f;
        const auto X=C.At(Cars[I]); Offsets[I]=(I?-1:1)*X.Half*.62f;
        // A taxi goes round the raised lane, between it and the barrier.
        if (Bypass.Start>0 && Offsets[I]*Bypass.Center>0) {
            const float Edge=FMath::Abs(Bypass.Center)+Bypass.Wide, Near=FMath::Max(Bypass.Start-Cars[I],Cars[I]-Bypass.End);
            Offsets[I]=FMath::Lerp(FMath::Sign(Bypass.Center)*(Edge+X.Half)*.5f,Offsets[I],FMath::SmoothStep(4.f,40.f,Near));
        }
        if (!Commuters.IsValidIndex(I)) continue;
        auto& K=*Commuters[I];
        K.SetActorHiddenInGame(Cars[I]>C.Length-45);
        K.Along=Cars[I]; K.Side=Offsets[I];
        K.Sim.Place(X.P+X.Right*K.Side,FMath::Atan2(X.Dir.Y,X.Dir.X)); K.Sim.V=X.Dir*8; K.Show(1,Dt);
    }
    for (int32 I=0;I<Karts.Num();++I)
    {
        auto& K=*Karts[I]; auto& B=F.Drivers[I]; auto& S=K.Sim;
        const float Prev=B.LastAlong; B.LastAlong=K.Along;
        if (K.bRemote || K.bDone || K.Ghost>0 || Quiet(C,K.Along)) continue;
        const float V=S.Forward();
        auto Reward=[&](float Seconds,const TCHAR* Caption,int32 Bit)
        {
            S.Boost=FMath::Max(S.Boost,Seconds);
            if (K.bPlayer) { F.Feats|=Bit; Say(Caption,TEXT(""),.85f,FLinearColor(.1f,1.f,.76f)); Sound(TEXT("Boost"),S.Pose.P,.55f); }
        };
        if (Bypass.Start>0) {
            if (!B.bLane) B.LineTime=0;
            else {
                B.LineTime+=Dt;
                if (B.LineTime>.3f && V>12) S.Boost=FMath::Max(S.Boost,.14f);
                if (K.Along>Bypass.End-6 && !(B.Passed&256)) { Reward(.66f,TEXT("Shortcut"),64); B.Passed|=256; }
            }
        }
        if (TrafficOn) for(int32 J=0;J<2;++J) {
            if (Cars[J]>C.Length-45 || Prev<=0 || Prev>=Cars[J]-8*Dt || K.Along<Cars[J] || (B.Traffic&(1<<J))) continue;
            B.Traffic|=1<<J;
            const float Gap=FMath::Abs(K.Side-Offsets[J]);
            if (Gap<1.50f && !B.bLane) { S.V*=.74; Sound(TEXT("Horn"),S.Pose.P,.6f); }
            else if (Gap<2.5f && V>16) Reward(.62f,TEXT("Threaded traffic"),128);
        }
        B.Cooldown=FMath::Max(0.f,B.Cooldown-Dt);
        bool Tow=false;
        for (int32 J=0;J<Karts.Num();++J) if (I!=J && !Karts[J]->bDone)
        {
            const float Gap=Karts[J]->Along-K.Along, Side=FMath::Abs(Karts[J]->Side-K.Side);
            if (V>11 && Gap>3 && Gap<13 && Side<1.15f) Tow=true;
            if (V>15 && B.Gaps[J]>0 && Gap<=0 && Side>1.52f && Side<2.3f && K.LastBump<.4f && !B.Cooldown)
            { Reward(.38f,TEXT("Close pass"),4); B.Cooldown=2; }
            B.Gaps[J]=Gap;
        }
        B.Draft=FMath::Clamp(B.Draft+Dt*(Tow && B.Cooldown<=0 ? 1.f : -2.f),0.f,1.f);
        if (B.Draft>=1) { Reward(.55f,TEXT("Slipstream"),2); B.Draft=0; B.Cooldown=2; }
        if (B.bJump)
        {
            B.Air+=Dt; B.High=FMath::Max(B.High,float(S.Pose.P.Z-C.At(K.Along).P.Z-S.T.Centre));
            B.bTrick|=B.Air>.09f && S.Airborne() && (K.Input.Hand || !K.bPlayer || bAuto);
            if (B.bTrick && B.Air<.65f) K.SetActorRotation(K.GetActorRotation()+FRotator(0,0,18.f*FMath::Sin(B.Air*5.f)));
            if ((B.Air>.15f && !S.Airborne()) || B.Air>2.f)
            {
                if (B.bTrick && !S.Airborne() && S.Pose.Q.GetUpVector().Z>.75) Reward(.8f,TEXT("Clean landing"),8);
                UE_LOG(LogTemp,Display,TEXT("RACE_JUMP %s to=%.0f v=%.1f air=%.2f high=%.2f up=%.2f"),Racers()[K.Racer].Id,K.Along,V,B.Air,B.High,S.Pose.Q.GetUpVector().Z);
                B.bJump=false;
            }
        }
        for (int32 J=0;J<8;++J)
        {
            const float At=FFestival::Prop(C,J);
            if (B.bLane || Prev<=0 || Prev>=At || K.Along<At || FMath::Abs(K.Side-FFestival::Lane(C,J))>1 || B.Passed&(1u<<J) || Quiet(C,At)) continue;
            B.Passed|=1u<<J;
            if (K.bPlayer && Props.IsValidIndex(J) && Props[J]) Props[J]->SetActorHiddenInGame(true);
            Effects->Bits(EBit::Plastic,S.Pose.P,S.V*.5,12,3.f);
            Sound(TEXT("Rattle"),S.Pose.P,.65f);
            if (K.bPlayer) F.Feats|=16;
        }
    }
}
void ARaceMode::FestivalFinish(AKart& K)
{
    if (PaceKart) PaceKart->SetActorHiddenInGame(true);
    if (!Tourney.Line.Num() || Tourney.Line.Last().Time<K.Finish) Tourney.Line.Add({K.Finish,K.Along,K.Side});
    if (Tourney.Round>=0)
    {
        static constexpr int32 Score[]={15,12,10,8,6,4,2,1};
        for (const auto& O:Karts) Tourney.Points[O->Racer]+=Score[FMath::Clamp(O->Rank-1,0,7)];
        if (Tourney.Round==3) Tourney.Feats|=32;
    }
    Passport.Finish(Setup.Course,Setup.bBalagan,FMath::RoundToInt(K.Finish*1000),K.Rank,FPassport::Day(),Tourney.Feats,FPassport::Event());
    if (!bTestCup && Passport.bImproved) FFestival::SaveRun(Tourney.Line,Setup.Course,Setup.bBalagan,K.Racer);
}
void ARaceMode::Replay()
{
    if (Net->Online() || !Player() || Tourney.Line.Num()<2) return;
    Tourney.ReplayTime=FMath::Max(Tourney.Line.Last().Time-6.f,0.f);
    for (auto& K:Karts) K->SetActorHiddenInGame(!K->bPlayer);
    bStaged=false;
}
void ARaceMode::WatchReplay(float Dt)
{
    auto& T=Tourney.ReplayTime; T+=Dt*.8f;
    auto* PC=GetWorld()->GetFirstPlayerController();
    if (T>=Tourney.Line.Last().Time || (PC && PC->WasInputKeyJustPressed(EKeys::Escape)))
    {
        T=-1; for (auto& K:Karts) K->SetActorHiddenInGame(false);
        Stage(); return;
    }
    AKart& K=*Player(); TraceKart(K,Course(),Tourney.Line,T,Dt,[this](float A,float Side) { return Rise(A,Side); });
    const auto X=Course().At(K.Along);
    const FVector P=K.Sim.Pose.P+FVector(0,0,.6);
    const FVector From=P-X.Dir*5.+X.Right*(2.6*FMath::Sin(T*.5))+FVector(0,0,1.5);
    Camera->SetActorLocationAndRotation(From*100.,(P-From).Rotation());
}
