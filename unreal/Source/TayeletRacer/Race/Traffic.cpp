#include "Traffic.h"
#include "RaceEnvironment.h"
#include "RaceMode.h"
#include "Algo/BinarySearch.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/StaticMesh.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

ARaceTraffic::ARaceTraffic() { PrimaryActorTick.bCanEverTick = true; RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root")); }
void ARaceTraffic::Load() { bWaiting = true; }
void ARaceTraffic::Fill()
{
    FString Text; TSharedPtr<FJsonObject> O;
    if (!FFileHelper::LoadFileToString(Text, *(FPaths::ProjectContentDir() / TEXT("Survey/traffic.json"))) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), O)) return;
    for (const auto& V : O->GetArrayField(TEXT("path"))) { const auto& A = V->AsArray(); Path.Add(FVector(A[0]->AsNumber(), A[1]->AsNumber(), A[2]->AsNumber()) * 100.); Along.Add(Along.Num() ? Along.Last() + float(FVector::Dist(Path.Last(), Path.Last(1))) : 0.f); }
    if (Path.Num() < 3) return;
    TMap<FString, int32> Known;
    for (const auto& V : O->GetArrayField(TEXT("cars")))
    {
        const auto& A = V->AsArray(); const FString Name = A[0]->AsString(); int32* K = Known.Find(Name);
        if (!K)
        {
            auto* Mesh = LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Race/%s/%s.%s"), Name.StartsWith(TEXT("P_")) ? TEXT("Beach") : TEXT("Street"), *Name, *Name), nullptr, LOAD_NoWarn | LOAD_Quiet); if (!Mesh) continue;
            auto* C = NewObject<UInstancedStaticMeshComponent>(this); C->SetupAttachment(RootComponent); C->SetMobility(EComponentMobility::Movable); C->SetStaticMesh(Mesh);
            C->SetCollisionEnabled(ECollisionEnabled::NoCollision); C->SetCullDistances(80000, 90000); C->bAffectDistanceFieldLighting = false; C->SetHasPerInstancePrevTransforms(true); C->RegisterComponent();
            K = &Known.Add(Name, Kinds.Add(C)); Moves.AddDefaulted();
        }
        const float At = float(A[1]->AsNumber()) * 100.f; const FTransform T = Spot(At); Cars.Add({*K, Kinds[*K]->AddInstance(T, true), At}); Moves[*K].Add(T);
    }
    UE_LOG(LogTemp, Display, TEXT("RACE_TRAFFIC %d cars of %d kinds"), Cars.Num(), Kinds.Num());
}
FTransform ARaceTraffic::Spot(float At) const
{
    auto P = [&](float A) { const int32 I = FMath::Clamp(Algo::UpperBound(Along, A) - 1, 0, Along.Num() - 2); return FMath::Lerp(Path[I], Path[I + 1], double((A - Along[I]) / FMath::Max(Along[I + 1] - Along[I], 1.f))); };
    const FVector F = P(FMath::Min(At + 140.f, Along.Last())), B = P(FMath::Max(At - 140.f, 0.f)); return FTransform((F - B).Rotation(), P(At));
}
void ARaceTraffic::Show(bool b) { SetActorHiddenInGame(!b); SetActorTickEnabled(b); }
void ARaceTraffic::Tick(float Dt)
{
    // In the browser the cars are part of the second download, so the lane fills when that is in.
    Super::Tick(Dt); if (bWaiting) { const auto* Mode = GetWorld()->GetAuthGameMode<ARaceMode>(); if (!Mode || !Mode->World3D || !Mode->World3D->Whole()) return; bWaiting = false; Fill(); }
    if (!Cars.Num()) return;
    // One pace for the whole lane, breathing a little, so nobody runs into the car ahead.
    Was = Moves; Clock += Dt; const float Step = (980.f + 260.f * FMath::Sin(Clock * .21f)) * Dt, Whole = Along.Last();
    for (FCar& C : Cars) { C.At += Step; const bool Back = C.At > Whole; if (Back) C.At -= Whole; Moves[C.Kind][C.Slot] = Spot(C.At); if (Back) Was[C.Kind][C.Slot] = Moves[C.Kind][C.Slot]; }
    for (int32 I = 0; I < Kinds.Num(); ++I) Kinds[I]->BatchUpdateInstancesTransforms(0, Moves[I], Was[I], true, true, false);   // last frame's places too, or the moving cars smear
}
