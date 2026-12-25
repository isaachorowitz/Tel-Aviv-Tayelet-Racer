#include "RaceMode.h"
#include "RaceEnvironment.h"
#include "BoardType.h"
#include "JerusalemStone.h"
#include "ProceduralMeshComponent.h"
#include "GameFramework/PlayerController.h"
#include "Engine/World.h"

namespace
{
using namespace Race;
constexpr int Pixels=512;
FColor Ink(unsigned C) { return FColor(C>>16,(C>>8)&255,C&255); }

// A single mipmapped print shared by all boards carrying the same artwork.
// Fit text into a 480 by 184 design, with padding to prevent texture bleed.
UMaterialInterface* Print(UMaterialInterface* Base, UObject* Owner, const Series::FBooking* Ad)
{
    TArray<FColor> Data;
    Data.Init(Ink(0xfff5df),Pixels*Pixels);
    auto Rect=[&](double X,double Y,double W,double H,unsigned C) {
        const int L=FMath::Clamp(FMath::RoundToInt(X),0,480), R=FMath::Clamp(FMath::RoundToInt(X+W),0,480);
        const int Top=FMath::Max(0,FMath::RoundToInt(Y*2)), Bottom=FMath::Min(368,FMath::RoundToInt((Y+H)*2));
        for (int J=Top;J<Bottom;++J) for (int I=L;I<R;++I) Data[(74+J)*Pixels+16+I]=Ink(C);
    };
    auto Label=[&](const TCHAR* Text,int X,int Baseline,int Room,float Size,unsigned Color) {
        auto Glyph=[](int Code) { return Code>=32 && Code<127 ? Code-32 :
            Code>=0x5d0 && Code<=0x5ea ? 95+Code-0x5d0 : 31; };
        int Width=0;
        for (auto P=Text;*P;++P) Width+=BoardType::Letters[Glyph(*P)].Advance;
        if (!Width) return;
        const double Scale=FMath::Min(double(Room)/Width,double(Size)/46.);
        double Pen=X-Scale*Width*.5;
        for (auto P=Text;*P;++P) {
            const int I=Glyph(*P);
            const auto G=BoardType::Letters[I];
            for (int J=G.First; J<BoardType::Letters[I+1].First; ++J) {
                const auto Run=BoardType::Runs[J];
                Rect(Pen+Scale*(Run.X-3),Baseline+Scale*(Run.Y-47),Scale*Run.Width,Scale,Color);
            }
            Pen+=Scale*G.Advance;
        }
    };
    constexpr unsigned Paper=0xfff5df, Coffee=0x32190f, Orange=0xeb521c;
    if (Ad) {
        Rect(0,0,480,101,Ad->Color);
        Label(Ad->Partner,240,69,450,52,0x112335);
        Label(Ad->Contact,240,155,452,39,Coffee);
    } else {
        Rect(0,0,132,184,Orange);
        Rect(132,123,348,61,Coffee);
        auto Disk=[&](int X,int Y,int R,unsigned Color) {
            for (int J=-R;J<=R;++J) {
                const double DX=FMath::Sqrt(double(R*R-J*J));
                Rect(X-DX,Y+J,2*DX,1,Color);
            }
        };
        Disk(62,43,28,Paper); Disk(68,80,34,Paper);
        Rect(34,43,34,71,Paper);
        for (int J=0;J<10;++J) Rect(34,114+J,15-J*1.5,1,Paper);
        Disk(62,43,12,Orange); Rect(50,43,24,9,Orange);
        Disk(68,80,19,Orange); Rect(49,80,19,19,Orange);
        for (int J=-11;J<=11;++J) Rect(67+J,86-J*J*.045,2,4,Paper);
        Label(TEXT("baba"),66,165,115,44,Paper);
        Label(TEXT("Translate and"),306,49,322,46,Coffee);
        Label(TEXT("speak Hebrew"),306,101,322,46,Coffee);
        Label(TEXT("Download at itsbaba.com"),306,162,328,30,Paper);
    }
    auto* Mat=UMaterialInstanceDynamic::Create(Base,Owner);
    Mat->SetScalarParameterValue(TEXT("Tile"),1.f);
    Mat->SetScalarParameterValue(TEXT("Glow"),1400.f);
    Mat->SetTextureParameterValue(TEXT("Color"),JerusalemStone::Texture(Data,false,Pixels));
    return Mat;
}
}

void ARaceMode::BuildBoards()
{
    using namespace Race;
    auto* Base=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Race/Materials/M_Building.M_Building"));
    if (!Base) return;
    Boards.SetNum(6);
    const auto& Route=Course();
    const bool OldCity=Route.Id==TEXT("jerusalem");
    UMaterialInterface* Baba=nullptr;
    for (int Slot=0;Slot<6;++Slot) {
        const float At=Route.Length*Series::Station(Slot);
        if (!Series::Allowed(OldCity,At)) continue;
        const auto F=Route.At(At);
        const int Side=Series::Verge(Setup.Course,Slot);
        const auto* Partner=Series::Find(Setup.Course,FPassport::Day(),Slot);
        const auto Face=Series::Face(Slot,Partner!=nullptr);
        auto* Mesh=NewObject<UProceduralMeshComponent>(World3D);
        Boards[Slot]=Mesh;
        Mesh->SetupAttachment(World3D->GetRootComponent());
        Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Mesh->SetCanEverAffectNavigation(false);
        Mesh->SetCastShadow(false);
        const FVector Center=F.P+F.Right*(Side*(Series::Edge(F.Half)+Series::Width*.5));
        Mesh->SetRelativeLocation(Center*100. - FVector(0,0,OldCity && Slot==3 ? 65. : 0.));
        Mesh->SetRelativeRotation(F.Right.Rotation()-FRotator(0,90,0));
        FProcMeshSection Part;
        auto Quad=[&](FVector A,FVector B,FVector C,FVector D,FColor Color) {
            const uint32 Begin=Part.ProcVertexBuffer.Num();
            const FVector Normal=FVector::CrossProduct(B-A,D-A).GetSafeNormal();
            auto Add=[&](FVector Point, double U,double V) {
                auto& Vertex=Part.ProcVertexBuffer.AddDefaulted_GetRef();
                Vertex.Position=Point*100.; Vertex.Color=Color; Vertex.Normal=Normal;
                Vertex.Tangent=FProcMeshTangent((B-A).GetSafeNormal(),false);
                Vertex.UV0=FVector2D((16+480*U)/Pixels,(74+368*V)/Pixels);
                Part.SectionLocalBox+=Vertex.Position;
            };
            Add(A,0,0); Add(B,1,0); Add(C,1,1); Add(D,0,1);
            Part.ProcIndexBuffer.Append({Begin,Begin+2,Begin+1,Begin,Begin+3,Begin+2});
        };
        auto Box=[&](double X,double Y,double Z,double Depth,double Width,double Height,FColor Color) {
            const FVector A(X-Depth*.5,Y-Width*.5,Z), B=A+FVector(Depth,0,0);
            const FVector C=B+FVector(0,Width,0), D=A+FVector(0,Width,0), Up(0,0,Height);
            Quad(A,A+Up,D+Up,D,Color);
            Quad(B,C,C+Up,B+Up,Color);
            Quad(A,B,B+Up,A+Up,Color); Quad(D,D+Up,C+Up,C,Color);
            Quad(A+Up,B+Up,C+Up,D+Up,Color); Quad(A,D,C,B,Color);
        };
        const FColor Metal(12,22,26);
        // A single cantilever keeps the footing on the narrow verge.
        const double Mast=-Side*(Series::Width*.5-.49);
        Box(.15,Mast,-1.3,.32,.36,5.9,Metal);
        Box(.15,Mast,-.55,.68,.7,1.86,FColor(107,104,93));
        Box(.15,0,2.84,.28,6.25,.23,Metal);
        Box(0,0,2.91,.22,Series::Width,2.49,Metal);
        Mesh->SetProcMeshSection(0,Part); Mesh->SetMaterial(0,Base); Part.Reset();
        const bool Blank=Face==Series::FFace::Blank;
        Quad({-.12,-3.12,5.35},{-.12,3.12,5.35},{-.12,3.12,2.96},{-.12,-3.12,2.96},
            Blank ? FColor(204,197,175) : FColor::White);
        Mesh->SetProcMeshSection(1,Part);
        if (Blank) Mesh->SetMaterial(1,Base);
        else {
            if (!Partner && !Baba) Baba=Print(Base,World3D,nullptr);
            Mesh->SetMaterial(1,Partner ? Print(Base,World3D,Partner) : Baba);
            Mesh->ComponentTags.Add(TEXT("Campaign"));
        }
        Mesh->SetVisibility(false);
        Mesh->RegisterComponent();
    }
}

void ARaceMode::UpdateBoards()
{
    using namespace Race;
    const auto* Driver=Player();
    if (!Driver) return;
    const auto& Route=Course();
    const bool Allowed=Series::Allowed(Route.Id==TEXT("jerusalem"),Driver->Along);
    auto* PC=GetWorld()->GetFirstPlayerController();
    for (int Slot=0;Slot<Boards.Num();++Slot) if (auto* Mesh=Boards[Slot].Get()) {
        const float Distance=Route.Length*Series::Station(Slot)-Driver->Along;
        const bool Show=Allowed && Distance>-16 && Distance<130;
        if (Mesh->IsVisible()!=Show) Mesh->SetVisibility(Show);
        if (!Show || !bRecordEligible || !PC || Distance<14 || Distance>82 ||
            !Mesh->ComponentHasTag(TEXT("Campaign")) || !Mesh->WasRecentlyRendered(.12f) ||
            Watching>=0 || View==EView::Orbit || Tourney.ReplayTime>=0) continue;
        int32 W=0,H=0;
        PC->GetViewportSize(W,H);
        FVector2D A,B;
        const auto& Transform=Mesh->GetComponentTransform();
        if (PC->ProjectWorldLocationToScreen(Transform.TransformPosition(FVector(-12,-312,535)),A) &&
            PC->ProjectWorldLocationToScreen(Transform.TransformPosition(FVector(-12,312,296)),B) &&
            A.X>=0 && A.Y>=0 && B.X<W && B.Y<H && B.X-A.X>W*.05) Tourney.bSign=true;
    }
}
