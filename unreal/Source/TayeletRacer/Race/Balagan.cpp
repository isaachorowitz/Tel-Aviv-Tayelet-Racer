#include "Balagan.h"
#include "Components/StaticMeshComponent.h"
#include "Effects.h"
#include "Engine/StaticMesh.h"
#include "Kart.h"
#include "RaceMode.h"

namespace Race
{
    const FItemText& ItemText(int32 I)
    {
        static const FItemText T[] = {
            {TEXT("Hummus"), TEXT("חומוס"), TEXT("Drop it behind you")}, {TEXT("Falafel"), TEXT("פלאפל"), TEXT("Fires three, straight ahead")},
            {TEXT("Matkot ball"), TEXT("מטקות"), TEXT("Chases the kart in front")}, {TEXT("Limonana"), TEXT("לימונענע"), TEXT("Turbo")},
            {TEXT("Krembo"), TEXT("קרמבו"), TEXT("Takes one hit for you")}, {TEXT("Savta's slipper"), TEXT("הכפכף"), TEXT("Finds the leader")}};
        return T[FMath::Clamp(I, 0, 5)];
    }
}
using namespace Race;
ABalagan::ABalagan() { PrimaryActorTick.bCanEverTick = false; RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root")); }
UStaticMeshComponent* ABalagan::Take(EItem Kind)
{
    UStaticMeshComponent* C = nullptr;
    for (auto& X : Pool) if (!X->IsVisible()) { C = X; break; }
    if (!C) { C = NewObject<UStaticMeshComponent>(this); C->SetupAttachment(RootComponent); C->SetMobility(EComponentMobility::Movable); C->SetCollisionEnabled(ECollisionEnabled::NoCollision); C->RegisterComponent(); Pool.Add(C); }
    C->SetStaticMesh(Meshes[int32(Kind)]); C->SetVisibility(true); C->SetRelativeScale3D(FVector::OneVector); return C;
}
void ABalagan::Give(UStaticMeshComponent*& C) { if (C) C->SetVisibility(false); C = nullptr; }
void ABalagan::Set(ARaceMode* InMode, bool b)
{
    Mode = InMode; bOn = b; Clock = 0;
    if (!Meshes.Num())
    {
        auto L = [](const TCHAR* N) { auto* M = LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Race/Items/%s.%s"), N, N), nullptr, LOAD_NoWarn | LOAD_Quiet); return M ? M : LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere.Sphere")); };
        for (const TCHAR* N : {TEXT("Item_Hummus"), TEXT("Item_Falafel"), TEXT("Item_Matkot"), TEXT("Item_Limonana"), TEXT("Item_Krembo"), TEXT("Item_Kafkaf")}) Meshes.Add(L(N)); Cooler = L(TEXT("Item_Cooler"));
    }
    for (auto& S : Slicks) Give(S.C); for (auto& S : Shots) Give(S.C); for (auto& P : Pool) P->SetVisibility(false); Slicks.Reset(); Shots.Reset(); Boxes.Reset();
    for (auto& C : Coolers) C->SetVisibility(false); for (auto& C : Bubbles) C->SetVisibility(false);
    if (!bOn) return;
    const FCourse& C = Mode->Course(); int32 N = 0;
    for (float A = 130; A < C.Length - 90; A += 165) for (float U : {-.62f, 0.f, .62f})
    {
        const FSpot X = C.At(A + FMath::Abs(U) * 3); FBox B; B.Along = A; B.Side = U * (X.Half - .2f); B.P = X.P + X.Right * B.Side + FVector(0, 0, .75);
        if (!Coolers.IsValidIndex(N)) { auto* M = NewObject<UStaticMeshComponent>(this); M->SetupAttachment(RootComponent); M->SetMobility(EComponentMobility::Movable); M->SetCollisionEnabled(ECollisionEnabled::NoCollision); M->SetStaticMesh(Cooler); M->RegisterComponent(); M->SetCullDistance(16000); Coolers.Add(M); }
        B.C = Coolers[N++]; B.C->SetVisibility(true); Boxes.Add(B);
    }
}
int32 ABalagan::Index(const AKart& K) const { return Mode->Karts.IndexOfByPredicate([&](const TObjectPtr<AKart>& O) { return O.Get() == &K; }); }
EItem ABalagan::Roll(const AKart& K)
{
    // Leaders get things to drop, the back of the pack gets things to throw.
    const float Back = Mode->Karts.Num() > 1 ? float(K.Rank - 1) / (Mode->Karts.Num() - 1) : 0;
    const float W[6] = {FMath::Lerp(.44f, .10f, Back), FMath::Lerp(.20f, .24f, Back), FMath::Lerp(.03f, .24f, Back), FMath::Lerp(.10f, .28f, Back), FMath::Lerp(.23f, .06f, Back), K.Rank > 2 ? FMath::Lerp(0.f, .13f, Back) : 0.f};
    float Sum = 0; for (float X : W) Sum += X; float R = Dice.FRand() * Sum; for (int32 I = 0; I < 6; ++I) { if (R < W[I]) return EItem(I); R -= W[I]; } return EItem::Limonana;
}
void ABalagan::Use(AKart& K)
{
    if (!bOn || K.Item < 0 || K.ItemRoll > 0 || K.bDone || K.Sim.SpinOut > 0) return;
    const EItem I = EItem(K.Item); const int32 Me = Index(K); const FCourse& C = Mode->Course(); const FVector P = K.Sim.Pose.P; K.Item = -1;
    if (I == EItem::Limonana) { K.Sim.Boost = 1.9f; Mode->Effects->Bits(EBit::Leaf, P - K.Sim.Pose.Q.GetForwardVector() * .9, K.Sim.V * .5, 26, 3.f); }
    else if (I == EItem::Krembo) { K.Shield = 10.f; }
    else if (I == EItem::Hummus)
    {
        const float A = K.Along - 2.1f; const FSpot X = C.At(A); const float Side = FMath::Clamp(K.Side, -X.Half + .9f, X.Half - .9f);
        FSlick S{A, Side, X.P + X.Right * Side, 75.f, Me}; S.C = Take(I); const FVector Up = FVector::CrossProduct(X.Dir, X.Right).GetSafeNormal();
        S.C->SetWorldLocationAndRotation((S.P + FVector(0, 0, .004)) * 100., FRotationMatrix::MakeFromXZ(X.Dir, Up.Z < 0 ? -Up : Up).ToQuat() * FQuat(FVector::UpVector, Dice.FRand() * 6.28f)); S.C->SetWorldScale3D(FVector(.05));
        if (Slicks.Num() > 22) { Give(Slicks[0].C); Slicks.RemoveAt(0); } Slicks.Add(S); Mode->Effects->Bits(EBit::Hummus, S.P + FVector(0, 0, .2), K.Sim.V * .3, 18, 2.4f);
    }
    else
    {
        const int32 N = I == EItem::Falafel ? 3 : 1; int32 Target = -1;
        if (I == EItem::Matkot) { for (int32 J = 0; J < Mode->Order.Num(); ++J) if (Mode->Order[J] == Me && J > 0) Target = Mode->Order[J - 1]; }
        if (I == EItem::Kafkaf) { for (int32 O : Mode->Order) if (O != Me && !Mode->Karts[O]->bDone) { Target = O; break; } }
        for (int32 J = 0; J < N; ++J)
        {
            FShot S{I, Me, Target, K.Along + 1.6f, K.Side + (N > 1 ? (J - 1) * .35f : 0.f), FMath::Max(K.Sim.Forward(), 6.f) + (I == EItem::Falafel ? 21.f : I == EItem::Matkot ? 15.f : 30.f), (N > 1 ? (J - 1) * .9f : 0.f), I == EItem::Falafel ? 2.6f : 12.f, .45f}; S.P = P; S.C = Take(I); Shots.Add(S);
        }
        if (I == EItem::Kafkaf) Mode->Say(TEXT("הכפכף!"), FString::Printf(TEXT("%s threw the slipper"), Racers()[K.Racer].Name), 1.8f, FLinearColor(1.f, .55f, .7f));
    }
    Mode->Sound(FName(I == EItem::Limonana ? TEXT("Boost") : I == EItem::Krembo ? TEXT("Shield") : I == EItem::Hummus ? TEXT("Splat") : TEXT("Throw")), P, K.bPlayer ? 1.f : .7f);
}
void ABalagan::Hit(AKart& K, int32 By, EItem What, const FVector& At)
{
    if (K.Ghost > 0 || K.Sim.SpinOut > 0) return;
    const EBit Mess = What == EItem::Hummus ? EBit::Hummus : What == EItem::Falafel ? EBit::Crumb : EBit::Plastic; const bool Food = What == EItem::Hummus || What == EItem::Falafel;
    Mode->Effects->Bits(Mess, At, K.Sim.V * .45, Food ? 46 : 14, 4.6f, 1.25f); if (What == EItem::Falafel) Mode->Effects->Bits(EBit::Leaf, At, K.Sim.V * .4, 14, 3.5f);
    AKart* From = Mode->Karts.IsValidIndex(By) ? Mode->Karts[By].Get() : nullptr;
    if (K.Shield > 0) { K.Shield = 0; Mode->Effects->Bits(EBit::Plastic, K.Sim.Pose.P + FVector(0, 0, .7), K.Sim.V, 16, 4.f); Mode->Sound(TEXT("ShieldPop"), At, 1); return; }
    auto& S = K.Sim; const float Sign = Dice.FRand() < .5f ? -1.f : 1.f;
    S.SpinOut = What == EItem::Hummus ? 1.25f : 1.05f; S.V *= What == EItem::Hummus ? .72 : .50; S.V.Z += What == EItem::Hummus ? .6 : 3.1; S.Boost = 0;
    const FSpot Way = Mode->Course().At(K.Along + 9); const FVector Nose = S.Pose.Q.GetForwardVector();
    S.SpinLeft = Sign * 2.f * PI + FMath::FindDeltaAngleRadians(FMath::Atan2(float(Nose.Y), float(Nose.X)), FMath::Atan2(float(Way.Dir.Y), float(Way.Dir.X)));
    if (What == EItem::Kafkaf) { S.V.Z -= 1.6; K.Squash = 1.f; } if (Food) K.Dirty = 14.f;
    if (K.bPlayer) { if (Food) K.Splat = 1.f; Mode->Shake = 1.f; }
    ++K.Taken; if (From && From != &K) { From->Laugh = 2.2f; ++From->Landed; }
    if (K.bPlayer || (From && From->bPlayer && From != &K)) Mode->Drama(K.bPlayer ? .45f : .6f, Index(K));
    static const TCHAR* Shout[] = {TEXT("חומוסססס!"), TEXT("טעים?"), TEXT("פלוק!"), TEXT(""), TEXT(""), TEXT("אמרתי לך!")};
    if (From && From->bPlayer && From != &K) Mode->Say(Shout[int32(What)], FString::Printf(TEXT("%s got %s"), Racers()[K.Racer].Name, What == EItem::Hummus ? TEXT("hummused") : What == EItem::Falafel ? TEXT("falafeled") : What == EItem::Matkot ? TEXT("a matkot ball") : TEXT("the slipper")), 1.7f, FLinearColor(1.f, .84f, .3f));
    else if (K.bPlayer) Mode->Say(What == EItem::Kafkaf ? TEXT("סבתא!!!") : TEXT("אויש!"), From && From != &K ? FString::Printf(TEXT("%s got you"), Racers()[From->Racer].Name) : FString(TEXT("Your own hummus. Classic.")), 1.7f, FLinearColor(1.f, .5f, .35f));
    Mode->Sound(Food ? TEXT("Splat") : TEXT("Bonk"), At, 1.f); if (From && From != &K) Mode->Voice(*From, TEXT("Hit")); Mode->Voice(K, TEXT("Ouch"));
}
bool ABalagan::SlickAhead(const AKart& K, float Reach, float& Side) const
{
    float Best = Reach; bool Any = false;
    for (const auto& S : Slicks) { const float G = S.Along - K.Along; if (G > .5f && G < Best) { Best = G; Side = S.Side; Any = true; } } return Any;
}
void ABalagan::Step(float Dt)
{
    if (!bOn) return; Clock += Dt; const FCourse& C = Mode->Course();
    for (int32 I = 0; I < Boxes.Num(); ++I)
    {
        auto& B = Boxes[I]; if (B.Back > 0) { B.Back -= Dt; if (B.Back <= 0) B.C->SetVisibility(true); continue; }
        const float T = Clock * 1.7f + I; B.C->SetWorldLocationAndRotation((B.P + FVector(0, 0, .08 * FMath::Sin(T * 1.6f))) * 100., FRotator(8.f * FMath::Sin(T * 1.1f), FMath::Fmod(T * 57.f, 360.f), 6.f * FMath::Cos(T))); B.C->SetWorldScale3D(FVector(1.3));
        for (auto& KP : Mode->Karts)
        {
            AKart& K = *KP; if (K.bDone || FMath::Abs(K.Along - B.Along) > 6 || FVector::DistSquared2D(K.Sim.Pose.P, B.P) > FMath::Square(1.12)) continue;
            B.Back = 3.5f; B.C->SetVisibility(false); Mode->Effects->Bits(EBit::Water, B.P, K.Sim.V * .6, 22, 3.5f); Mode->Effects->Bits(EBit::Plastic, B.P, K.Sim.V * .7, 8, 3.f);
            if (K.Item < 0) { K.Item = int32(Roll(K)); K.ItemRoll = K.bPlayer ? .9f : .3f; K.UseIn = Dice.FRandRange(.8f, 4.5f); } if (K.bPlayer) Mode->Sound(TEXT("Pickup"), B.P, 1); break;
        }
    }
    for (int32 I = Slicks.Num() - 1; I >= 0; --I)
    {
        auto& S = Slicks[I]; S.Age += Dt; if (S.Age < .5f) S.C->SetWorldScale3D(FVector(FMath::InterpEaseOut(.05f, 1.f, S.Age / .5f, 2.f)) * FVector(1, 1, 1)); bool Gone = (S.Life -= Dt) <= 0;
        for (auto& KP : Mode->Karts)
        {
            AKart& K = *KP; if (Gone || (Index(K) == S.Owner && S.Age < 1.2f) || FMath::Abs(K.Along - S.Along) > 4 || K.Sim.Airborne() || FVector::DistSquared2D(K.Sim.Pose.P, S.P) > FMath::Square(1.28)) continue;
            Hit(K, S.Owner, EItem::Hummus, S.P + FVector(0, 0, .25)); Gone = true;
        }
        if (Gone) { Give(S.C); Slicks.RemoveAt(I); }
    }
    for (int32 I = Shots.Num() - 1; I >= 0; --I)
    {
        auto& S = Shots[I]; S.Age += Dt; bool Gone = (S.Life -= Dt) <= 0; const bool Hunting = Mode->Karts.IsValidIndex(S.Target);
        S.Along += S.Speed * Dt; S.Side += S.Drift * Dt; const FSpot X = C.At(S.Along); float Up = .42f;
        if (FMath::Abs(S.Side) > X.Half - .2f) { S.Side = FMath::Clamp(S.Side, -X.Half + .2f, X.Half - .2f); S.Drift *= -1; }
        if (Hunting)
        {
            const AKart& T = *Mode->Karts[S.Target]; const float Gap = T.Along - S.Along; S.Side += FMath::Clamp(T.Side - S.Side, -5.5f * Dt, 5.5f * Dt); S.Speed = FMath::Max(S.Speed, T.Sim.Forward() + 9.f);
            if (S.Kind == EItem::Kafkaf) { Up = FMath::Clamp(.7f + Gap * .16f, .7f, 5.2f); S.Speed = FMath::Max(S.Speed, T.Sim.Forward() + 17.f); } else Up = .45f + .5f * FMath::Abs(FMath::Sin(S.Age * 5.5f));
            if (Gap < -3 || T.bDone) Gone = true;
        }
        else if (S.Kind == EItem::Falafel) Up = .30f + .28f * FMath::Abs(FMath::Sin(S.Age * 7.f));
        if (S.Along >= C.Length - 20) Gone = true;
        S.Up = FMath::Lerp(S.Up, Up, FMath::Min(1.f, Dt * 9)); const FVector Last = S.P; S.P = X.P + X.Right * S.Side + FVector(0, 0, S.Up);
        const float R = S.Age * 14.f; S.C->SetWorldLocationAndRotation(S.P * 100., X.Dir.ToOrientationQuat() * FQuat(S.Kind == EItem::Kafkaf ? FVector(0, 1, 0) : FVector(.3, 1, .1).GetSafeNormal(), R)); S.C->SetWorldScale3D(FVector(S.Kind == EItem::Kafkaf ? 4.4 : S.Kind == EItem::Falafel ? 1.7 : 1.35));
        if (S.Kind == EItem::Falafel && int32(S.Age * 30) % 2 == 0) Mode->Effects->Bits(EBit::Crumb, S.P, X.Dir * S.Speed * .4, 1, .6f, .5f);
        for (int32 J = 0; J < Mode->Karts.Num() && !Gone; ++J)
        {
            AKart& K = *Mode->Karts[J]; if (J == S.Owner || (S.Kind == EItem::Kafkaf && J != S.Target)) continue; const float Pass = FMath::Max(1.05f, float((S.P - Last).Size()) * .5f + .7f);
            if (FVector::DistSquared(K.Sim.Pose.P + FVector(0, 0, .2), S.P) < FMath::Square(Pass)) { Hit(K, S.Owner, S.Kind, S.P); Gone = true; }
        }
        if (Gone) { Give(S.C); Shots.RemoveAt(I); }
    }
    // The krembo sits on the driver's head like a very large hat.
    for (int32 I = 0; I < Mode->Karts.Num(); ++I)
    {
        while (Bubbles.Num() <= I) { auto* M = NewObject<UStaticMeshComponent>(this); M->SetupAttachment(RootComponent); M->SetMobility(EComponentMobility::Movable); M->SetCollisionEnabled(ECollisionEnabled::NoCollision); M->SetStaticMesh(Meshes[int32(EItem::Krembo)]); M->RegisterComponent(); M->SetVisibility(false); Bubbles.Add(M); }
        AKart& K = *Mode->Karts[I]; K.Shield = FMath::Max(0.f, K.Shield - Dt); K.ItemRoll = FMath::Max(0.f, K.ItemRoll - Dt); K.Laugh = FMath::Max(0.f, K.Laugh - Dt); auto* B = Bubbles[I].Get(); B->SetVisibility(K.Shield > 0 && !K.bHeadless);
        if (K.Shield > 0) { const bool Blink = K.Shield < 2 && FMath::Fmod(K.Shield, .3f) < .15f; const float Big = Blink ? .74f : .92f; B->SetWorldLocationAndRotation(K.Crown() + K.GetActorUpVector() * (30.f * Big - 9.f), K.GetActorQuat() * FRotator(4 * FMath::Sin(Clock * 6), 0, 5 * FMath::Cos(Clock * 7)).Quaternion()); B->SetWorldScale3D(FVector(Big)); }
    }
}
