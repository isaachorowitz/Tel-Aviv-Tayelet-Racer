#include "Effects.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"

static const FTransform Hidden(FQuat::Identity, FVector(0, 0, -50000), FVector(.0001));

// Nobody can make out a crumb from further away than this.
static constexpr double Far = 90;

// These land and stay where they fall.
static bool Wet(EBit K) { return K == EBit::Hummus || K == EBit::Melon || K == EBit::Schug; }

ARaceEffects::ARaceEffects()
{
    PrimaryActorTick.bCanEverTick = false; RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
    auto Make = [&](const TCHAR* N) {
        auto* C = CreateDefaultSubobject<UInstancedStaticMeshComponent>(N); C->SetupAttachment(RootComponent); C->SetMobility(EComponentMobility::Movable);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision); C->SetCastShadow(false); C->bAffectDistanceFieldLighting = false; C->SetVisibleInRayTracing(false); C->bAffectDynamicIndirectLighting = false; return C; };
    Smoke = Make(TEXT("Smoke")); Rubber = Make(TEXT("Rubber"));
    for (int32 I = 0; I < int32(EBit::Count); ++I) Chunks.Add(Make(*FString::Printf(TEXT("Bits%d"), I)));
}
void ARaceEffects::BeginPlay()
{
    Super::BeginPlay();
    auto Mesh = [](const TCHAR* P) { return LoadObject<UStaticMesh>(nullptr, P); }; auto Mat = [](const TCHAR* P) { return LoadObject<UMaterialInterface>(nullptr, P, nullptr, LOAD_NoWarn | LOAD_Quiet); };
    auto* Plane = Mesh(TEXT("/Engine/BasicShapes/Plane.Plane")); auto* Ball = Mesh(TEXT("/Engine/BasicShapes/Sphere.Sphere")); auto* Cube = Mesh(TEXT("/Engine/BasicShapes/Cube.Cube"));
    Smoke->SetStaticMesh(Plane); if (auto* M = Mat(TEXT("/Game/Race/Materials/M_Puff.M_Puff"))) Smoke->SetMaterial(0, M); else Smoke->SetVisibility(false);
    Smoke->SetNumCustomDataFloats(5); Smoke->SetTranslucentSortPriority(2);
    Rubber->SetStaticMesh(Plane); if (auto* M = Mat(TEXT("/Game/Race/Materials/M_Skid.M_Skid"))) Rubber->SetMaterial(0, M); else Rubber->SetVisibility(false);
    Rubber->SetNumCustomDataFloats(1); Rubber->SetCullDistances(9000, 14000);
    TArray<FTransform> Zero; Zero.Init(Hidden, MaxPuffs); Smoke->AddInstances(Zero, false); Zero.Init(Hidden, MaxSkids); Rubber->AddInstances(Zero, false);
    static const FLinearColor Tone[] = {{.70f, .52f, .27f}, {.24f, .10f, .03f}, {.06f, .26f, .03f}, {.80f, .82f, .85f}, {.55f, .75f, .85f}, {1.f, .45f, .10f}, {.9f, .1f, .3f}, {.80f, .56f, .25f}, {.80f, .045f, .05f}, {.10f, .27f, .02f}};
    auto* Pea = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Race/Items/Item_Chickpea.Item_Chickpea"), nullptr, LOAD_NoWarn | LOAD_Quiet);
    auto* Prop = Mat(TEXT("/Game/Race/Materials/M_Prop.M_Prop"));
    for (int32 I = 0; I < Chunks.Num(); ++I)
    {
        const EBit K = EBit(I); Chunks[I]->SetStaticMesh(K == EBit::Leaf || K == EBit::Plastic || K == EBit::Confetti ? Cube : K == EBit::Chickpea && Pea ? Pea : Ball);
        if (Prop && !(K == EBit::Chickpea && Pea)) { auto* D = UMaterialInstanceDynamic::Create(Prop, this); D->SetVectorParameterValue(TEXT("Tint"), Tone[I]); D->SetScalarParameterValue(TEXT("RoughScale"), Wet(K) ? .32f : K == EBit::Water ? .08f : .7f); if (K == EBit::Spark) D->SetScalarParameterValue(TEXT("Glow"), 60000.f); Chunks[I]->SetMaterial(0, D); }
        Zero.Init(Hidden, MaxBits); Chunks[I]->AddInstances(Zero, false);
    }
}
void ARaceEffects::Clear()
{
    Puffs.Reset(); for (auto& F : Flying) F.Reset(); NextSkid = 0;
    TArray<FTransform> Zero; Zero.Init(Hidden, MaxSkids); if (Rubber->GetInstanceCount() == MaxSkids) Rubber->BatchUpdateInstancesTransforms(0, Zero, true, true, true);
}
void ARaceEffects::Puff(const FVector& P, const FVector& V, float Size, float Life, const FLinearColor& Tone, float Strength, float Drag)
{
    if (FVector::DistSquared(P, Seen) > Far * Far) return;
    if (Puffs.Num() >= MaxPuffs) Puffs.RemoveAtSwap(0, EAllowShrinking::No);
    Puffs.Add({P + Dice.GetUnitVector() * Size * .15, V + Dice.GetUnitVector() * .25, Size * Dice.FRandRange(.8f, 1.25f), 0, Life * Dice.FRandRange(.75f, 1.2f), Strength, Dice.FRandRange(0, 6.28f), Tone, Drag});
}
void ARaceEffects::Bits(EBit Kind, const FVector& P, const FVector& V, int32 Count, float Spread, float Size, float Floor, const FVector& Slope)
{
    if (FVector::DistSquared(P, Seen) > Far * Far) return;
    auto& F = Flying[int32(Kind)];
    for (int32 I = 0; I < Count; ++I)
    {
        if (F.Num() >= MaxBits) F.RemoveAt(0, 1, EAllowShrinking::No);
        FVector D = Dice.GetUnitVector(); D.Z = FMath::Abs(D.Z) * 1.3; const float Base = Kind == EBit::Hummus ? .075f : Kind == EBit::Spark ? .018f : Kind == EBit::Confetti ? .05f : Kind == EBit::Chickpea ? .068f : Kind == EBit::Melon ? .10f : .045f;
        F.Add({P, V + D * Spread * Dice.FRandRange(.35f, 1.f), FQuat(Dice.GetUnitVector(), Dice.FRandRange(0, 6)), Dice.GetUnitVector() * Dice.FRandRange(4, 18), Base * Size * (Kind == EBit::Chickpea ? Dice.FRandRange(.85f, 1.2f) : Dice.FRandRange(.5f, 1.5f)), 0, Dice.FRandRange(1.3f, 2.6f), Floor < -1e8f ? float(P.Z) - .3f : Floor, Slope});
    }
}
void ARaceEffects::Skid(const FVector& A, const FVector& B, const FVector& Up, float Width, float Strength)
{
    if (Rubber->GetInstanceCount() != MaxSkids) return; const FVector D = B - A; const double L = D.Size(); if (L < .02 || L > 4.) return;
    const FTransform X(FRotationMatrix::MakeFromXZ(D, Up).ToQuat(), ((A + B) * .5 + Up * .007) * 100., FVector(L * 1.04, Width, 1));
    Rubber->UpdateInstanceTransform(NextSkid, X, true, false, true); Rubber->SetCustomDataValue(NextSkid, 0, Strength, false); NextSkid = (NextSkid + 1) % MaxSkids;
}
void ARaceEffects::Step(float Dt, const FVector& Eye)
{
    Seen = Eye; if (Smoke->GetInstanceCount() != MaxPuffs) return;
    TArray<FTransform> X; X.Init(Hidden, MaxPuffs); const bool Any = Puffs.Num() > 0;
    for (int32 I = Puffs.Num() - 1; I >= 0; --I) { auto& P = Puffs[I]; if ((P.Age += Dt) > P.Life) { Puffs.RemoveAtSwap(I, 1, EAllowShrinking::No); continue; } P.V *= FMath::Exp(-Dt * P.Drag); P.V.Z += Dt * .35f; P.P += P.V * Dt; P.Turn += Dt * .3f; }
    for (int32 I = 0; I < Puffs.Num(); ++I)
    {
        const auto& P = Puffs[I]; const float U = P.Age / P.Life, S = P.Size * (1 + 2.6f * FMath::Sqrt(U)); const FVector To = (Eye - P.P).GetSafeNormal();
        X[I] = FTransform(FRotationMatrix::MakeFromZX(To, FVector::UpVector).ToQuat() * FQuat(FVector::UpVector, P.Turn), P.P * 100., FVector(S, S, 1));
        const float Near = FMath::Clamp((FVector::Dist(Eye, P.P) - .7) / 1.6, 0., 1.);
        Smoke->SetCustomData(I, {P.Tone.R, P.Tone.G, P.Tone.B, P.Strength * FMath::Min(U * 9.f, 1.f) * FMath::Square(1 - U) * Near, P.Turn}, false);
    }
    if (Any) Smoke->BatchUpdateInstancesTransforms(0, X, true, true, true);   // once more after the last one is gone, then not at all
    for (int32 K = 0; K < Chunks.Num(); ++K)
    {
        auto& F = Flying[K]; auto* C = Chunks[K].Get(); if (!F.Num() && !C->IsVisible()) continue;
        C->SetVisibility(F.Num() > 0); X.Init(Hidden, MaxBits); const EBit Kind = EBit(K); const bool Light = Kind == EBit::Confetti || Kind == EBit::Leaf;
        for (int32 I = F.Num() - 1; I >= 0; --I)
        {
            auto& B = F[I]; if ((B.Age += Dt) > B.Life * (Light ? 2.2f : 1.f)) { F.RemoveAt(I, 1, EAllowShrinking::No); continue; }
            B.V.Z -= 9.81 * Dt * (Light ? .35 : 1.); if (Light) B.V *= FMath::Exp(-Dt * 1.8f); B.P += B.V * Dt; B.Q = FQuat(B.Spin.GetSafeNormal(), B.Spin.Size() * Dt) * B.Q;
            B.Floor += float(FVector::DotProduct(B.V, B.Slope)) * Dt;
            if (B.P.Z < B.Floor + B.Size * .4) { B.P.Z = B.Floor + B.Size * .4; if (Kind == EBit::Chickpea) { const bool Rolls = B.V.Z > -.7; B.V *= FVector(Rolls ? 1 - Dt * .9 : .82, Rolls ? 1 - Dt * .9 : .82, Rolls ? 0 : -.52); B.Spin = FVector(-B.V.Y, B.V.X, 0) / FMath::Max(B.Size * .5, .02); } else if (Wet(Kind)) { B.V = FVector::ZeroVector; B.Spin *= 0; } else { B.V *= FVector(.5, .5, -.32); B.Spin *= .5; } }
        }
        for (int32 I = 0; I < F.Num(); ++I)
        {
            const auto& B = F[I]; FVector S(B.Size); if (Kind == EBit::Leaf || Kind == EBit::Confetti) S = FVector(B.Size, B.Size * .6, B.Size * .06); else if (Kind == EBit::Plastic) S = FVector(B.Size * 1.4, B.Size * .8, B.Size * .15);
            else if (Kind == EBit::Spark) S = FVector(B.Size * 5, B.Size, B.Size); else if (Wet(Kind) && B.V.IsNearlyZero()) S = FVector(B.Size * 1.9, B.Size * 1.9, B.Size * .4); else if (Kind == EBit::Melon) S = FVector(B.Size * 1.7, B.Size * .95, B.Size * .5);
            const FQuat Q = Kind == EBit::Spark ? FRotationMatrix::MakeFromX(B.V.GetSafeNormal()).ToQuat() : Wet(Kind) && B.V.IsNearlyZero() ? FQuat::Identity : B.Q; X[I] = FTransform(Q, B.P * 100., S * FMath::Clamp((B.Life * (Light ? 2.2f : 1.f) - B.Age) * 4.f, 0.f, 1.f));
        }
        C->BatchUpdateInstancesTransforms(0, X, true, true, true);
    }
}
