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
    Boards.Reset();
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
    for (int32 I=0;I<10;++I)
    {
        const bool Pad=I>=8;
        const float S=Pad? FFestival::Pad(Course(),I-8) : FFestival::Prop(Course(),I);
        if (Quiet(Course(),S)) { Props.Add(nullptr); continue; }
        const auto X=Course().At(S);
        auto* A=GetWorld()->SpawnActor<AStaticMeshActor>();
        Props.Add(A);
        auto* Mesh=A->GetStaticMeshComponent();
        Mesh->SetMobility(EComponentMobility::Movable);
        Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Mesh->SetStaticMesh(Box);
        Color(Mesh,Pad ? FLinearColor(1,.59,.04) : FLinearColor(.95,.23,.03));
        const float Lane=Pad ? 0 : FFestival::Lane(Course(),I);
        const auto P=X.P+X.Right*Lane+FVector(0,0,Pad?.03:.28);
        auto Q=X.Dir.Rotation(); if (Pad) Q.Pitch+=7;
        A->SetActorLocationAndRotation(P*100.,Q);
        A->SetActorScale3D(Pad ? FVector(2.5,X.Half*1.65,.09) : FVector(.55,.55,.56));
    }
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
                return X.P+X.Right*Bypass.Center+FVector(0,0,Bypass.Height(S)+.035f);
            };
            for (float S=Bypass.Start;S<Bypass.End;S+=2) {
                const auto A=Spot(S), Z=Spot(FMath::Min(S+2,Bypass.End)), V=Z-A;
                if (!Accent) Parts->AddInstance(FTransform(V.Rotation(),((A+Z)*.5-FVector(0,0,.10))*100,FVector(V.Size()+.07,3.12,.2)),true);
                else for (float Side:{-1.f,1.f}) {
                    const FVector Edge=Course().At(S+1).Right*(Side*1.43);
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

static void TraceKart(AKart& K,const FCourse& C,const TArray<FTracePoint>& Line,float Time,float Dt)
{
    int32 I=1;
    while (I+1<Line.Num() && Line[I].Time<Time) ++I;
    const auto& A=Line[I-1]; const auto& B=Line[I];
    const float T=FMath::Clamp((Time-A.Time)/FMath::Max(.001f,B.Time-A.Time),0.f,1.f);
    K.Along=FMath::Lerp(A.Along,B.Along,T); K.Side=FMath::Lerp(A.Side,B.Side,T);
    const auto X=C.At(K.Along);
    K.Sim.Place(X.P+X.Right*K.Side,FMath::Atan2(X.Dir.Y,X.Dir.X));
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
            TraceKart(*PaceKart,C,F.Target,RaceClock,Dt);
            PaceKart->SetActorHiddenInGame(RaceClock>=F.Target.Last().Time || FMath::Abs(PaceKart->Along-Player()->Along)<3);
        }
    }
    if (!Setup.bBalagan) return;
    float Cars[2]{}, Offsets[2]{};
    const bool TrafficOn=Setup.Course==9 || Setup.Course==6;
    if (TrafficOn) for (int32 I=0; I<2; ++I) {
        Cars[I]=C.Length*(I?.44f:.17f)+RaceClock*8.f;
        const auto X=C.At(Cars[I]); Offsets[I]=(I?-1:1)*X.Half*.62f;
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
            const bool Inside=Bypass.Inside(K.Along,K.Side);
            if (!Inside) { B.bLane=false; B.LineTime=0; }
            else if (K.Along<Bypass.Start+5 && V>8) B.bLane=true;
            if (B.bLane) {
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
        for (int32 J=0;J<2;++J)
        {
            const float At=FFestival::Pad(C,J);
            if (Prev>0 && Prev<At && K.Along>=At && V>10 && FMath::Abs(K.Side)<C.At(At).Half*.85f && !B.bJump)
            {
                S.V.Z=FMath::Max(S.V.Z,C.Id==TEXT("jerusalem") && !J ? 4.8 : 2.7);
                B.bJump=true; B.Air=0; B.bTrick=false;
            }
        }
        if (B.bJump)
        {
            B.Air+=Dt;
            B.bTrick|=B.Air>.09f && S.Airborne() && (K.Input.Hand || !K.bPlayer || bAuto);
            if (B.bTrick && B.Air<.65f) K.SetActorRotation(K.GetActorRotation()+FRotator(0,0,18.f*FMath::Sin(B.Air*5.f)));
            if ((B.Air>.15f && !S.Airborne()) || B.Air>2.f)
            {
                if (B.bTrick && !S.Airborne() && S.Pose.Q.GetUpVector().Z>.75) Reward(.8f,TEXT("Clean landing"),8);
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
    AKart& K=*Player(); TraceKart(K,Course(),Tourney.Line,T,Dt);
    const auto X=Course().At(K.Along);
    const FVector P=K.Sim.Pose.P+FVector(0,0,.6);
    const FVector From=P-X.Dir*5.+X.Right*(2.6*FMath::Sin(T*.5))+FVector(0,0,1.5);
    Camera->SetActorLocationAndRotation(From*100.,(P-From).Rotation());
}
