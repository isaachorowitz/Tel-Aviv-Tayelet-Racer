#pragma once
#include "Kart.h"
#include "RaceSeries.h"
#include "RideModels.h"
#include "CabinetCars.h"
#include "Components/PoseableMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"

namespace Race::Lime
{
    // Chassis coordinates in cm. The deck and steering assembly bank around
    // the contact line together, so the hands and feet stay on their targets.
    inline const FVector Stance(-6, 0, 100), Bar(39, 0, 119);
    inline FQuat Bank(const FVector& Lean) { return FRotator(0, 0, Lean.Y).Quaternion(); }

    inline void SetRental(AKart& Kart, bool Riding)
    {
        Kart.Scoot->SetVisibility(Riding);
        Kart.Body->SetVisibility(!Riding, true);
        Kart.Helm->SetVisibility(!Riding, true);
        Kart.Bumper->SetVisibility(!Riding && Kart.Bumper->GetStaticMesh());
        Kart.Topper->SetVisibility(!Riding && Kart.Topper->GetStaticMesh());
        for (int32 I = 0; I < 4; ++I)
            Kart.Tire[I]->SetVisibility(!Riding && (Kart.Racer >= 10 ? Rides::Layout(Kart.Racer).Wheel(I) : !Kart.IsLime() || !(I & 1)));
    }

    inline void Clear(AKart& Kart)
    {
        for (auto& Root : Kart.Accessories)
        {
            TArray<USceneComponent*> Children;
            Root->GetChildrenComponents(false,Children);
            for (auto* Child : Children) Child->DestroyComponent();
            Root->DestroyComponent();
        }
        Kart.Accessories.Reset();
        USceneComponent* Parents[] = {Kart.Body.Get(), Kart.Helm.Get(), Kart.Driver.Get()};
        for (auto* Parent : Parents)
        {
            TArray<USceneComponent*> Parts;
            Parent->GetChildrenComponents(false, Parts);
            for (auto* C : Parts) if (C->ComponentHasTag(TEXT("RidePart"))) C->DestroyComponent();
        }
    }

}

namespace Race::Rides
{
    inline void Build(AKart& Kart, FLinearColor Primary, FLinearColor Accent, int32 Outfit, int32 Plate, int32 PaintId)
    {
        const bool Winged=Series::Wing(Kart.Racer,PaintId);
        if (Kart.Racer < 9 && !Outfit && !Plate && !Winged) return;
        auto* Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
        auto* Prop = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Race/Materials/M_Prop.M_Prop"));
        if (!Cube || !Prop) return;
        const FLinearColor Scarves[] = {{}, {1.f,.54f,.008f}, {.02f,1.f,.58f}, {.92f,.012f,.24f}};
        const FLinearColor Palette[] = {Primary, Accent, {.012f,.023f,.035f}, {.44f,.57f,.65f},
            {1.f,.94f,.77f}, {1.f,.018f,.007f}, {.055f,.24f,.34f}, Scarves[Outfit],
            {.02f,.16f,1.f}, {1.f,.03f,.015f}, {1.f,.36f,.01f}};
        UMaterialInstanceDynamic* Materials[FinishCount] = {};
        auto Finish = [&](EFinish Color) {
            auto*& M = Materials[Color];
            if (!M)
            {
                M = UMaterialInstanceDynamic::Create(Prop, &Kart);
                M->SetVectorParameterValue(TEXT("Tint"), Palette[Color]);
                M->SetScalarParameterValue(TEXT("RoughScale"), Color == Lens ? .15f : Color == Cloth ? .95f : .48f);
                if (Color == Tail || Color == Milk) M->SetScalarParameterValue(TEXT("Glow"), .16f);
                if (Color == Beam || Color == Flare) M->SetScalarParameterValue(TEXT("Glow"), .6f);
            }
            return M;
        };
        // Attach only to permanent components, so no generated mesh survives
        // Dress or a cosmetic change. Sharing a material also shares a draw.
        TArray<UInstancedStaticMeshComponent*> Groups;
        auto Part = [&](USceneComponent* Parent, UMaterialInterface* Material, FVector At, FVector Size, double Pitch = 0.) {
            const FTransform Local(FRotator(Pitch, 0, 0), At, Size / 100.);
            for (auto* Group : Groups)
                if (Group->GetAttachParent() == Parent && Group->GetMaterial(0) == Material)
                {
                    Group->AddInstance(Local);
                    return;
                }
            auto* C = NewObject<UInstancedStaticMeshComponent>(&Kart);
            C->ComponentTags.Add(TEXT("RidePart"));
            C->SetupAttachment(Parent);
            C->SetMobility(EComponentMobility::Movable);
            C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            C->SetGenerateOverlapEvents(false);
            C->SetCanEverAffectNavigation(false);
            C->SetReceivesDecals(false);
            C->SetStaticMesh(Cube);
            if (Material) C->SetMaterial(0, Material);
            C->AddInstance(Local);
            Groups.Add(C);
        };
        if (Kart.IsLime())
        {
            auto* Green = Finish(Paint);
            auto* Rubber = Finish(Trim);
            auto* Metal = Finish(Alloy);
            auto* Red = Finish(Tail);
            auto* Deck = Kart.Body.Get();
            Part(Deck, Green, {1, 0, 13}, {63, 24, 6});
            Part(Deck, Rubber, {1, 0, 16.5}, {60, 21, 1.5});
            Part(Deck, Rubber, {1, 0, 9}, {54, 18, 3});
            for (int Side : {-1, 1})
            {
                Part(Deck, Green, {-37, Side * 6., 15}, {21, 3, 5});
                Part(Deck, Rubber, {57, Side * 6., 24}, {26, 3, 5}, -74);
            }
            Part(Deck, Rubber, {-45, 0, 32}, {27, 13, 3});
            Part(Deck, Green, {-32, 0, 25}, {19, 12, 4}, -56);
            Part(Deck, Red, {-58, 0, 31}, {3, 11, 5});
            Part(Deck, Green, {41, 0, 25}, {35, 9, 8}, 38);
            Part(Deck, Rubber, {54, 0, 36}, {9, 16, 12}, 10);
            Part(Deck, Green, {46.5, 0, 78}, {86, 6, 6}, -80);
            Part(Deck, Metal, {41, 0, 108}, {9, 7, 7}, -80);
            auto* Bars = Kart.Helm.Get();
            Part(Bars, Rubber, {0, 0, 0}, {4, 60, 4});
            Part(Bars, Rubber, {0, 0, 1}, {10, 13, 9});
            Part(Bars, Metal, {5, 0, 1}, {2, 10, 5});
            for (int Side : {-1, 1})
            {
                Part(Bars, Green, {0, Side * 24., 0}, {5, 14, 5});
                Part(Bars, Rubber, {0, Side * 31., 0}, {6, 2, 6});
            }
        }
        else if (Cabinet::Has(Kart.Racer)) CabinetCar(Kart,Part,Finish);
        else if (Kart.Racer >= 10)
        {
            Model(Kart.Racer, [&](EAssembly On, EFinish Color, FVector P, FVector Size, double Pitch) {
                Part(On == Steering ? Kart.Helm.Get() : Kart.Body.Get(), Finish(Color), P, Size, Pitch);
            });
        }
        if (Winged)
        {
            // Violet GT body kit. Rendering only. It never changes mass, grip or contacts.
            auto* Chassis=Kart.Body.Get();
            for (int32 Side : {-1,1}) {
                Part(Chassis,Finish(Black),{-44.,Side*20.,32.},{4.,3.,27.},-13.);
                Part(Chassis,Finish(Trim),{-48.,Side*37.,46.},{19.,2.,10.},-7.);
            }
            Part(Chassis,Finish(Paint),{-48.,0.,45.},{17.,74.,4.},-7.);
            Part(Chassis,Finish(Trim),{-56.,0.,46.},{2.,74.,3.});
        }
        if (Plate)
        {
            const FVector Tag = Kart.Racer >= 10 ? Layout(Kart.Racer).Plate :
                Kart.IsLime() ? FVector(-60,0,23) : FVector(-50,0,19);
            const double Scale = Kart.IsLime() ? .65 : 1.;
            auto Mark = [&](EFinish Color, double X, double Y, double Z, double W, double H) {
                Part(Kart.Body.Get(), Finish(Color), Tag + FVector(X,Y,Z)*Scale, FVector(1.5,W,H)*Scale);
            };
            // Rear view looks along +X. Each numeral reads left to right along +Y.
            if (Kart.Racer < 9) Part(Kart.Body.Get(),Finish(Black),{-47,0,18},{8,18,6});
            Mark(Black,0,0,0,29,18); Mark(Milk,-1,0,0,26,15);
            const int32 Numbers[] = {0,7,18,99};
            const int32 Masks[] = {63,6,91,79,102,109,125,7,127,111};
            for (int32 D : {-1,1})
            {
                const int32 Bits = Masks[D < 0 ? Numbers[Plate]/10 : Numbers[Plate]%10];
                const double Y = D*5.5;
                if (Bits & 1) Mark(Black,-2,Y,5,8,2);
                if (Bits & 2) Mark(Black,-2,Y+3,2.5,2,5);
                if (Bits & 4) Mark(Black,-2,Y+3,-2.5,2,5);
                if (Bits & 8) Mark(Black,-2,Y,-5,8,2);
                if (Bits & 16) Mark(Black,-2,Y-3,-2.5,2,5);
                if (Bits & 32) Mark(Black,-2,Y-3,2.5,2,5);
                if (Bits & 64) Mark(Black,-2,Y,0,8,2);
            }
        }
        if (Outfit && Kart.Driver->IsVisible())
        {
            // The driver mesh faces +Y locally. The neck is already posed by Seat.
            auto* D = Kart.Driver.Get();
            const FVector N = D->GetBoneLocationByName(TEXT("neck_01"), EBoneSpaces::ComponentSpace);
            Part(D,Finish(Cloth),N + FVector(0,0,-2),{28,24,9});
            Part(D,Finish(Cloth),N + FVector(0,0,-6),{34,21,6});
            Part(D,Finish(Milk),N + FVector(0,0,-4),{30,26,2});
            Part(D,Finish(Cloth),N + FVector(-8,-13,-5),{12,10,12});
            Part(D,Finish(Cloth),N + FVector(-11,-17,-16),{10,5,23},-12);
            Part(D,Finish(Cloth),N + FVector(-2,-17,-12),{8,5,16},17);
            Part(D,Finish(Milk),N + FVector(-10,-17,-24),{10.5,5.5,2},-12);
        }
        for (auto* Group : Groups) Group->RegisterComponent();
    }
}
