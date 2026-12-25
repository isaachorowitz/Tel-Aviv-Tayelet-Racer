#pragma once
#include "BoardType.h"
#include "JerusalemStone.h"
#include "Kart.h"
#include "ProceduralMeshComponent.h"

namespace Race::Rides
{
    // The driver's name, printed once per racer and shared by every car that carries it.
    inline UMaterialInterface* NamePrint(int32 Racer)
    {
        static TMap<int32,TWeakObjectPtr<UMaterialInterface>> Made;
        if (auto* Old=Made.FindRef(Racer).Get()) return Old;
        auto* Base=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Race/Materials/M_Building.M_Building"));
        if (!Base) return nullptr;
        constexpr int Pixels=512, Tall=112, Top=(Pixels-Tall)/2;
        const FColor Paper(255,245,223), Ink(10,24,36);
        TArray<FColor> Data;
        Data.Init(Paper,Pixels*Pixels);
        const FString Name=FString(Racers()[Racer].Name).ToUpper();
        int Width=0;
        for (TCHAR C:Name) Width+=BoardType::Letters[FMath::Clamp(int(C)-32,0,94)].Advance;
        // Capitals fill rows 14 to 46 of the typeface's cell.
        const double Scale=FMath::Min(470./FMath::Max(1,Width),84./33.);
        double Pen=(Pixels-Scale*Width)*.5;
        const double Rise=Top+Tall*.5-30.5*Scale;
        for (TCHAR C:Name) {
            const int I=FMath::Clamp(int(C)-32,0,94);
            const auto G=BoardType::Letters[I];
            for (int J=G.First;J<BoardType::Letters[I+1].First;++J) {
                const auto Run=BoardType::Runs[J];
                const int L=FMath::Max(0,FMath::RoundToInt(Pen+Scale*(Run.X-3))), R=FMath::Min(Pixels,FMath::RoundToInt(Pen+Scale*(Run.X-3+Run.Width)));
                const int A=FMath::Max(0,FMath::RoundToInt(Rise+Scale*Run.Y)), B=FMath::Min(Pixels,FMath::RoundToInt(Rise+Scale*(Run.Y+1)));
                for (int Y=A;Y<B;++Y) for (int X=L;X<R;++X) Data[Y*Pixels+X]=Ink;
            }
            Pen+=Scale*G.Advance;
        }
        auto* M=UMaterialInstanceDynamic::Create(Base,GetTransientPackage());
        M->SetScalarParameterValue(TEXT("Tile"),1.f);
        M->SetScalarParameterValue(TEXT("Glow"),900.f);
        M->SetTextureParameterValue(TEXT("Color"),JerusalemStone::Texture(Data,false,Pixels));
        Made.Add(Racer,M);
        return M;
    }

    /** On the tail and on both sides, in one small mesh. Back is the tail's x, Side the half width. */
    inline void NamePlates(AKart& K,double Back,double Side,double Middle,double Z)
    {
        auto* Print=NamePrint(K.Racer);
        if (!Print) return;
        auto* C=NewObject<UProceduralMeshComponent>(&K);
        C->ComponentTags.Add(TEXT("RidePart"));
        C->SetupAttachment(K.Body.Get());
        C->SetMobility(EComponentMobility::Movable);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        C->SetCanEverAffectNavigation(false);
        C->SetCastShadow(false);
        TArray<FVector> P,N; TArray<int32> T; TArray<FVector2D> UV; TArray<FColor> Colors; TArray<FProcMeshTangent> Tan;
        // Corners as a reader sees them: top left, top right, bottom right, bottom left.
        auto Quad=[&](FVector Center,FVector Right,double Wide) {
            const FVector U=Right*Wide*.5, V(0,0,Wide*112./512.*.5);
            const int32 B=P.Num();
            P.Append({Center-U+V,Center+U+V,Center+U-V,Center-U-V});
            const FVector Out=FVector::CrossProduct(Right,FVector(0,0,-1));
            for (int J=0;J<4;++J) { N.Add(Out); Colors.Add(FColor::White); Tan.Add(FProcMeshTangent(Right,false)); }
            constexpr double A=.5-56./512., Z1=.5+56./512.;
            UV.Append({FVector2D(0,A),FVector2D(1,A),FVector2D(1,Z1),FVector2D(0,Z1)});
            T.Append({B,B+2,B+1,B,B+3,B+2});
        };
        Quad({Back,0,Z},{0,1,0},100);
        Quad({Middle,-Side,Z+1},{-1,0,0},80);
        Quad({Middle,Side,Z+1},{1,0,0},80);
        C->CreateMeshSection(0,P,T,N,UV,Colors,Tan,false);
        C->SetMaterial(0,Print);
        C->RegisterComponent();
    }
}
