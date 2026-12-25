#include "Balagan.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Effects.h"
#include "Festival.h"
#include "Engine/StaticMesh.h"
#include "Kart.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "RaceMode.h"
#include "RaceSound.h"
#include "UnrealClient.h"

namespace Race
{
    const FItemText& ItemText(int32 I)
    {
        static const FItemText T[] = {
            {TEXT("Hummus"), TEXT("חומוס"), TEXT("Drop it behind you"), TEXT("Item_Hummus")}, {TEXT("Falafel"), TEXT("פלאפל"), TEXT("Fires three, straight ahead"), TEXT("Item_Falafel")},
            {TEXT("Matkot ball"), TEXT("מטקות"), TEXT("Chases the kart in front"), TEXT("Item_Matkot")}, {TEXT("Limonana"), TEXT("לימונענע"), TEXT("Turbo"), TEXT("Item_Limonana")},
            {TEXT("Krembo"), TEXT("קרמבו"), TEXT("Takes one hit for you"), TEXT("Item_Krembo")}, {TEXT("Savta's Slipper"), TEXT("הכפכף"), TEXT("Finds the leader"), TEXT("Item_Kafkaf")},
            {TEXT("Schug"), TEXT("סחוג"), TEXT("Burns the eyes of everyone ahead"), TEXT("Item_Schug")}, {TEXT("Chickpeas"), TEXT("גרגירי חומוס"), TEXT("Spill out of your exhaust"), TEXT("Item_Chickpeas")},
            {TEXT("Watermelon"), TEXT("אבטיח"), TEXT("Rolls up the road"), TEXT("Item_Watermelon")}, {TEXT("Parking ticket"), TEXT("דו״ח חניה"), TEXT("Slows the leader down"), TEXT("Item_Ticket")},
            {TEXT("Scooter"), TEXT("קורקינט"), TEXT("Drives itself past everyone"), TEXT("Item_Scooter")},
            {TEXT("Hookah"), TEXT("נרגילה"), TEXT("Puff smoke at the closest chaser"), TEXT("Item_Hookah")},
            {TEXT("Smokescreen"), TEXT("מסך עשן"), TEXT("Hide from incoming hits for 2 seconds"), TEXT("Item_Smoke")},
            {TEXT("Shoko Basakit"), TEXT("שוקו בשקית"), TEXT("Squeeze for a boost and clear your eyes"), TEXT("Item_Shoko")},
            {TEXT("Arak"), TEXT("ערק"), TEXT("Give the next driver double vision"), TEXT("Item_Arak")},
            {TEXT("Bamba"), TEXT("במבה"), TEXT("Get three short boosts"), TEXT("Item_Bamba")},
            {TEXT("Flying bourekas"), TEXT("בורקס מעופף"), TEXT("Fire a pastry down your lane"), TEXT("Item_Bourekas")},
            {TEXT("Amba oil slick"), TEXT("כתם שמן עמבה"), TEXT("Drop a slick behind you"), TEXT("Item_Amba")},
            {TEXT("Parking inspector"), TEXT("פקח חניה"), TEXT("Block the next rival's boost"), TEXT("Item_Inspector")},
            {TEXT("Burst water pipe"), TEXT("צינור מים שהתפוצץ"), TEXT("Launch a chaser into the air"), TEXT("Item_Pipe")},
            {TEXT("Pigeons"), TEXT("יונים"), TEXT("Splatter up to two rivals ahead"), TEXT("Item_Pigeons")},
            {TEXT("Honking taxi"), TEXT("מונית צופרת"), TEXT("Boost and slow a nearby rival"), TEXT("Item_Taxi")}};
        static_assert(UE_ARRAY_COUNT(T) == int32(EItem::Count));
        return T[FMath::Clamp(I, 0, int32(EItem::Count) - 1)];
    }
}
using namespace Race;
static constexpr float BoxRest = .55f, BeanRest = 4.f;   // a cooler is back before the whole pack has gone by, or the last ones would never find anything
static constexpr uint16 Shower = 0xFFFF;   // a Grab with this number is a wash
static constexpr float RowGap = 165.f, RowStep = 20.f, Berth = 2.3f;   // metres from one pair of rows of coolers to the next, between the two rows, and between two coolers in it: a kart just fits through
static constexpr int32 MaxLoose = 72, MaxGolden = 16;
static const FTransform Nowhere(FQuat::Identity, FVector(0, 0, -50000), FVector(.0001));
#if UE_BUILD_SHIPPING
static constexpr bool Food() { return false; }
#else
// Deals every item in turn and photographs what happens. Asked on first use: in the browser there are no arguments yet while the program loads.
static bool Food() { static const bool b = FParse::Param(FCommandLine::Get(), TEXT("RaceFood")); return b; }
#endif
static bool Throws(EItem I) { return I == EItem::Bourekas || I == EItem::Falafel || I == EItem::Matkot || I == EItem::Kafkaf || I == EItem::Watermelon; }
static bool Lies(EItem I) { return I == EItem::Hummus || I == EItem::Chickpeas || I == EItem::Amba || I == EItem::Pipe; }

ABalagan::ABalagan() { PrimaryActorTick.bCanEverTick = false; RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root")); }
const TArray<TObjectPtr<AKart>>& ABalagan::All() const { return bEcho ? Doubles : Mode->Karts; }
bool ABalagan::Own(const AKart& K) const { return !bEcho && Mode->Mine(K); }
int32 ABalagan::Index(const AKart& K) const { return All().IndexOfByPredicate([&](const TObjectPtr<AKart>& O) { return O.Get() == &K; }); }
uint16 ABalagan::NewId() { return uint16((FMath::Max(Mode->PlayerAt, 0) << 12) | (++Made & 4095)); }
int32 ABalagan::Leader(int32 Not) const { for (int32 O : Mode->Order) if (O != Not && All().IsValidIndex(O) && !All()[O]->bDone) return O; return -1; }
UStaticMeshComponent* ABalagan::Part(UStaticMesh* M)
{
    auto* C = NewObject<UStaticMeshComponent>(this); C->SetupAttachment(RootComponent); C->SetMobility(EComponentMobility::Movable); C->SetCollisionEnabled(ECollisionEnabled::NoCollision); C->SetStaticMesh(M); C->RegisterComponent(); return C;
}
UStaticMeshComponent* ABalagan::Take(EItem Kind)
{
    if (bEcho) return nullptr;
    UStaticMeshComponent* C = nullptr;
    for (auto& X : Pool) if (!X->IsVisible()) { C = X; break; }
    if (!C) { C = Part(nullptr); Pool.Add(C); }
    C->SetStaticMesh(Meshes[int32(Kind)]); C->SetVisibility(true); C->SetRelativeScale3D(FVector::OneVector); return C;
}
void ABalagan::Give(UStaticMeshComponent*& C) { if (C) C->SetVisibility(false); C = nullptr; }
void ABalagan::Set(ARaceMode* InMode, bool b)
{
    if (bOn && !bTold && !bEcho && Clock > 5) Report();
    Mode = InMode; bOn = b; bTold = false; Clock = 0;
    if (!Meshes.Num() && b && !bEcho)   // not from the menu, where the item models may still be on their way
    {
        auto L = [](const TCHAR* N) { auto* M = LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Race/Items/%s.%s"), N, N), nullptr, LOAD_NoWarn | LOAD_Quiet); return M ? M : LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere.Sphere")); };
        for (const TCHAR* N : {TEXT("Item_Hummus"), TEXT("Item_Falafel"), TEXT("Item_Matkot"), TEXT("Item_Limonana"), TEXT("Item_Krembo"), TEXT("Item_Kafkaf"), TEXT("Item_Schug"), TEXT("Item_Spill"), TEXT("Item_Watermelon"), TEXT("Item_Ticket"), TEXT("Item_Scooter")}) Meshes.Add(L(N));
        // Slate draws the icons. In the race, scale the existing cooked meshes and add trails.
        while (Meshes.Num() < int32(EItem::Count)) Meshes.Add(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere.Sphere")));
        Meshes[int32(EItem::Bourekas)] = Meshes[int32(EItem::Falafel)];
        Meshes[int32(EItem::Amba)] = L(TEXT("Item_ChickpeaGold"));
        Meshes[int32(EItem::Inspector)] = Meshes[int32(EItem::Ticket)];
        Cooler = L(TEXT("Item_Cooler")); Pole = L(TEXT("Item_Shower"));
        auto Many = [&](const TCHAR* N, int32 Max) { auto* C = NewObject<UInstancedStaticMeshComponent>(this); C->SetupAttachment(RootComponent); C->SetMobility(EComponentMobility::Movable); C->SetCollisionEnabled(ECollisionEnabled::NoCollision); C->SetStaticMesh(L(N)); C->SetVisibleInRayTracing(false); C->RegisterComponent(); TArray<FTransform> X; X.Init(Nowhere, Max); C->AddInstances(X, false); return C; };
        Loose = Many(TEXT("Item_Chickpea"), MaxLoose); Golden = Many(TEXT("Item_ChickpeaGold"), MaxGolden);
    }
    for (auto& S : Slicks) Give(S.C); for (auto& S : Shots) Give(S.C); for (auto& P : Pool) P->SetVisibility(false); Slicks.Reset(); Shots.Reset(); Lobs.Reset(); Boxes.Reset(); Hands.Reset(); Spent.Reset(); SpentAt = 0; Post.Reset(); Odd.Reset(); SentAt.Reset(); Mine.Reset();
    QuietSteps = QuietEvents = 0;
    for (auto& T : Tally) T = FTally(); Opened = Kept = Eaten = Turbos = Washed = Sent = SentPeak = Heards = Wrong = 0; FarShot = FarTime = StateAt = 0;
    for (auto& C : Coolers) C->SetVisibility(false); for (auto& C : Poles) C->SetVisibility(false); for (auto& C : Bubbles) C->SetVisibility(false); if (Loose) { Loose->SetVisibility(bOn); Golden->SetVisibility(bOn); }
    if (Echo) { Echo->Destroy(); Echo = nullptr; }
    if (!bOn) return;
    // A test asks for its races by number: the first has the seed it gave, the next race the one after.
    static int32 Before = 0; if (int32 From; !bEcho && !Mode->Net->Online() && FParse::Value(FCommandLine::Get(), TEXT("RaceSeed="), From)) Seed = From + Before++;
    Dice.Initialize(Seed * 16 + Mode->PlayerAt);   // everyone in a room has the same seed and should still draw different things
    const FCourse& C = Mode->Course(); int32 N = 0; Field.Lay(C, Seed);
    for (auto& B : Field.Beans) B.P.Z += Mode->Rise(B.Along, B.Side);   // on the ramp or the raised lane, never inside it
    Field.Showers.RemoveAll([&](const FShower& S) { return Quiet(C, S.Along); });
    Hands.SetNum(Mode->Karts.Num());
    // As many across as the road has room for, from as near one fence as a driver goes to as near the other, and one fewer in the gaps of a second row for whoever comes too late for the first.
    // The small extra keeps two machines from rounding a full row differently.
    for (float First = 130; First < C.Length - 90; First += RowGap) for (int32 Row = 0; Row < 2; ++Row) for (int32 J = 0, Num = 1 - Row + FMath::Max(1, int32((2 * (C.At(First).Half - .85f) + .05f) / Berth)); J < Num; ++J)
    {
        const float A = First + Row * RowStep; if (Quiet(C, A)) continue; const FSpot X = C.At(A); FBox B; B.Along = A; B.Side = (J - (Num - 1) * .5f) * Berth; B.P = X.P + X.Right * B.Side + FVector(0, 0, .75 + Mode->Rise(A, B.Side));
        if (!bEcho) { if (!Coolers.IsValidIndex(N)) { Coolers.Add(Part(Cooler)); Coolers.Last()->SetCullDistance(16000); } B.C = Coolers[N++]; B.C->SetVisibility(true); B.C->SetWorldLocation(B.P * 100.); B.C->SetWorldScale3D(FVector(1.3)); } Boxes.Add(B);
    }
    if (bEcho) { for (int32 I = 0; I < Mode->Karts.Num(); ++I) { auto* K = GetWorld()->SpawnActor<AKart>(); K->SetActorHiddenInGame(true); Doubles.Add(K); } return; }
    for (int32 I = 0; I < Field.Showers.Num(); ++I)
    {
        const auto& S = Field.Showers[I]; const FSpot X = C.At(S.Along); if (!Poles.IsValidIndex(I)) { Poles.Add(Part(Pole)); Poles.Last()->SetCullDistance(18000); }
        Poles[I]->SetVisibility(true); Poles[I]->SetWorldLocationAndRotation(S.P * 100., FRotationMatrix::MakeFromXZ(FVector(X.Right.X, X.Right.Y, 0) * -S.Sign, FVector::UpVector).ToQuat());   // the arm of the mesh reaches along X, over the road
    }
    for (auto& K : Mode->Karts) K->Keen = K->Skill;
    if (FParse::Param(FCommandLine::Get(), TEXT("RaceEcho"))) { Echo = GetWorld()->SpawnActor<ABalagan>(); Echo->bEcho = true; Echo->Seed = Seed; Echo->Set(Mode, true); }
}
void ABalagan::Destroyed() { for (auto& K : Doubles) if (K) K->Destroy(); Doubles.Reset(); Super::Destroyed(); }
EItem ABalagan::Roll(const AKart& K)
{
    if (Food()) { static int32 Next = 5; return EItem(++Next % int32(EItem::Count)); }
#if !UE_BUILD_SHIPPING
    // -RaceDeal=6,7,8 gives the player these items, one after another, for filming.
    static TArray<int32> Deal; static int32 Dealt = -1; if (Dealt < 0) { Dealt = 0; FString S; TArray<FString> P; FParse::Value(FCommandLine::Get(), TEXT("RaceDeal="), S, false); S.ParseIntoArray(P, TEXT(",")); for (auto& X : P) Deal.Add(FCString::Atoi(*X) % int32(EItem::Count)); }
    if (Deal.Num() && &K == Mode->Player()) return EItem(Deal[Dealt++ % Deal.Num()]);
#endif
    // Leaders get things to drop, the back of the pack gets comebacks. What goes for the leader is for third place and below, and the scooter only for the last two when they are really behind.
    const int32 N = Mode->Karts.Num(), First = Leader(-1); const float Back = N > 1 ? float(K.Rank - 1) / (N - 1) : 0; auto W2 = [Back](float A, float B) { return FMath::Lerp(A, B, Back); };
    const float Far = Mode->Karts.IsValidIndex(First) ? Mode->Karts[First]->Along - K.Along : 0; const bool Third = K.Rank > 2;
    const float W[int32(EItem::Count)] = {W2(.33f, .03f), W2(.15f, .13f), W2(.02f, .14f), W2(.08f, .16f), W2(.16f, .05f), Third ? W2(.02f, .13f) : 0, K.Rank > 1 ? W2(.02f, .12f) : 0, W2(.17f, .03f), K.Rank > 1 ? W2(.06f, .14f) : 0, Third ? W2(.03f, .14f) : 0, N > 3 && K.Rank >= N - 1 && Far > 25 ? .26f : 0.f,
        K.Rank < N ? W2(.14f, .04f) : 0.f, W2(.09f, .04f), W2(.04f, .16f), K.Rank > 1 ? .10f : 0.f,
        W2(.05f, .13f), K.Rank > 1 ? .11f : 0.f, K.Rank < N ? W2(.14f, .035f) : 0.f,
        K.Rank > 1 ? .09f : 0.f, K.Rank < N ? W2(.12f, .03f) : 0.f,
        K.Rank > 1 ? W2(.04f, .11f) : 0.f, W2(.035f, .12f)};
    float Sum = 0; for (float X : W) Sum += X; float R = Dice.FRand() * Sum; for (int32 I = 0; I < int32(EItem::Count); ++I) { if (R < W[I]) return EItem(I); R -= W[I]; } return EItem::Limonana;
}
bool ABalagan::Wants(const AKart& K) const
{
    if (K.Item < 0 || Quiet(Mode->Course(), K.Along)) return false; const int32 Me = Index(K); float Ahead = 999, Behind = 999, Side = 9; int32 Near = 0;
    for (const auto& O : All()) if (O != &K && !O->bDone && !Quiet(Mode->Course(), O->Along)) { const float G = O->Along - K.Along; if (G > 0 && G < Ahead) { Ahead = G; Side = FMath::Abs(O->Side - K.Side); } if (G < 0) Behind = FMath::Min(Behind, -G); Near += G > 2 && G < 60; }
    const int32 L = Leader(Me); const AKart* First = L >= 0 ? All()[L].Get() : nullptr; const FCourse& C = Mode->Course();
    switch (EItem(K.Item))
    {
    case EItem::Bamba: return K.Sim.Boost <= 0 && K.Slowed <= 0 && C.At(K.Along + 25).Speed > 23;
    case EItem::Bourekas: return Ahead < 48 && Side < 1.35f;
    case EItem::Amba: return Behind < 24 && C.At(K.Along).Speed < 30;
    case EItem::Inspector: return Ahead < 52 && C.At(K.Along + Ahead).Speed > 21;
    case EItem::Pipe: return Behind < 18;
    case EItem::Pigeons: return Near >= 2 || (Near && K.UseIn < -3);
    case EItem::Taxi: return Ahead < 17 && K.Sim.Boost <= 0;
    case EItem::Hookah: return Behind < 21;
    case EItem::Smoke: return Behind < 15 || Lobs.ContainsByPredicate([Me](const FLob& X) { return X.Target == Me; });
    case EItem::Shoko: return K.Sim.Boost <= 0 && (K.Schug > 0 || K.Arak > 0 || C.At(K.Along + 20).Speed > 21);
    case EItem::Arak: return Ahead < 42;
    case EItem::Hummus: return Behind < 16;
    case EItem::Falafel: return Ahead < 30 && Side < 1.1f;
    case EItem::Matkot: return Ahead < 70;
    case EItem::Limonana: return C.At(FMath::Min(K.Along + 40, C.Length - 1)).Speed > 26;
    case EItem::Krembo: return Behind < 25;
    case EItem::Schug: return Near > 1 || (Near > 0 && K.UseIn < -4);
    case EItem::Chickpeas: return Behind < 22;
    case EItem::Watermelon: return Ahead < 45;
    // Nobody piles on a leader who has only just been hit.
    case EItem::Kafkaf: case EItem::Ticket: return First && K.Rank > 1 && First->Slowed <= 0 && First->Mercy <= 0 && !Lobs.ContainsByPredicate([&](const FLob& X) { return X.Target == L; });
    case EItem::Scooter: return K.Rank > 2;
    default: return true;
    }
}

// ---- Telling and hearing ----

void ABalagan::Send(const FEvent& E)
{
    // A batched Grab can legitimately flush on entry. Count the pickup at its source.
    if (Echo && E.Kind != FEvent::Grab && Quiet(Mode->Course(), All()[E.Kart]->Along)) ++QuietEvents;
    Mode->Tell(E); ++Sent; SentAt.RemoveAll([&](float T) { return T < Clock - 1; }); SentAt.Add(Clock); SentPeak = FMath::Max(SentPeak, SentAt.Num());
    // The echo gets it after a delay like a real one, and always in the order it was sent.
    if (Echo) { const float Due = Clock + FMath::FRandRange(.05f, .28f); Echo->Post.Add({E, Clock, Echo->Post.Num() ? FMath::Max(Due, Echo->Post.Last().Due) : Due}); }
}
void ABalagan::Heard(const FEvent& E, float Late)
{
    if (!Mode || !All().IsValidIndex(E.Kart) || E.Item >= int32(EItem::Count) || Own(*All()[E.Kart])) return;
    for (float X : {E.A, E.B, E.C, E.D, E.E, Late}) if (!FMath::IsFinite(X)) return;
    Late = FMath::Max(Late, 0.f); if (E.Kind == FEvent::Horn) { if (Late < 1 && !bEcho) Mode->Sound(TEXT("Horn"), All()[E.Kart]->Sim.Pose.P, .8f); return; }
    if (!bOn || !Hands.IsValidIndex(E.Kart)) return;
    if (E.Kind == FEvent::Hit)
    {
        const EItem Item = EItem(E.Item);
        if (Item == EItem::Bamba || Item == EItem::Smoke || Item == EItem::Shoko ||
            Item == EItem::Limonana || Item == EItem::Krembo || Item == EItem::Scooter) return;
    }
    switch (E.Kind) { case FEvent::Use: Spawn(E, Late); break; case FEvent::Hit: Land(E, Late); break; case FEvent::Box: Open(E, Late); break; case FEvent::Grab: Gather(E, Late); break; default: break; }
}
void ABalagan::Retire(uint16 Id, uint8 P)
{
    // Used up, here and for good: it may not come back if the news of it is still on its way.
    if (Spent.Num() < 512) Spent.Add(Key(Id, P)); else { Spent[SpentAt] = Key(Id, P); SpentAt = (SpentAt + 1) % 512; }
    for (int32 I = Slicks.Num() - 1; I >= 0; --I) if (Slicks[I].Id == Id) { Give(Slicks[I].C); Slicks.RemoveAt(I); }
    for (int32 I = Shots.Num() - 1; I >= 0; --I) if (Shots[I].Id == Id && Shots[I].Part == P) { Give(Shots[I].C); Shots.RemoveAt(I); }
    for (int32 I = Lobs.Num() - 1; I >= 0; --I) if (Lobs[I].Id == Id && Lobs[I].Target == P) { Give(Lobs[I].C); Lobs.RemoveAt(I); }
}

// ---- Using things ----

void ABalagan::Use(AKart& K)
{
    if (!bOn || !Own(K) || Quiet(Mode->Course(), K.Along) || K.Item < 0 || K.Item >= int32(EItem::Count) || K.ItemRoll > 0 || K.bDone || K.Sim.SpinOut > 0 || K.Ride > 0) return;
    const EItem I = EItem(K.Item); const int32 Me = Index(K); FEvent E; E.Kind = FEvent::Use; E.Kart = uint8(Me); E.Item = uint8(I); E.A = K.Along; E.B = K.Side; E.C = K.Sim.Forward(); E.D = float(Dice.RandHelper(1 << 20));
    if (Hands[Me].Clamp > 0 && (I == EItem::Bamba || I == EItem::Shoko || I == EItem::Limonana || I == EItem::Taxi))
    {
        if (K.bPlayer) Mode->Say(TEXT("הטורבו חסום"), TEXT("Boost blocked"), .8f);
        return;
    }
    if (I == EItem::Pigeons)
    {
        // Two birds, one per rival. Encode their seats as a mask, just like Schug.
        int32 Mask = 0;
        for (int32 Bird = 0; Bird < 2; ++Bird)
        {
            int32 Next = -1; float Reach = 60.f;
            for (int32 J = 0; J < All().Num(); ++J)
            {
                const AKart& O = *All()[J]; const float Gap = O.Along - K.Along;
                if (!(Mask & (1 << J)) && !O.bDone && Gap > 0 && Gap < Reach && !Quiet(Mode->Course(), O.Along)) { Next = J; Reach = Gap; }
            }
            if (Next < 0) break;
            Mask |= 1 << Next;
        }
        if (!Mask && K.bPlayer) { Mode->Say(TEXT("אין יריב בטווח"), TEXT("No rival ahead within 60 m"), 1.f); return; }
        E.E = float(Mask);
    }
    if (I == EItem::Hookah || I == EItem::Arak || I == EItem::Inspector || I == EItem::Taxi)
    {
        float BestGap = I == EItem::Hookah ? 32.f : I == EItem::Taxi ? 18.f : 60.f;
        for (int32 J = 0; J < All().Num(); ++J)
        {
            const AKart& O = *All()[J];
            const float Gap = (O.Along - K.Along) * (I == EItem::Hookah ? -1.f : 1.f);
            if (J != Me && !O.bDone && Gap >= 0 && Gap < BestGap && !Quiet(Mode->Course(), O.Along)) { E.Target = int8(J); BestGap = Gap; }
        }
        if (E.Target < 0 && K.bPlayer && I != EItem::Taxi)
        {
            Mode->Say(TEXT("רגע"), I == EItem::Hookah ? TEXT("No chaser within 32 m") : TEXT("No rival ahead within 60 m"), 1.f);
            return;
        }
        E.E = (I == EItem::Inspector ? .95f : .28f) + BestGap * .012f;
    }
    if (I == EItem::Matkot) { for (int32 J = 1; J < Mode->Order.Num(); ++J) if (Mode->Order[J] == Me) E.Target = int8(Mode->Order[J - 1]); }
    if (I == EItem::Kafkaf || I == EItem::Ticket) E.Target = int8(Leader(Me));
    if (I == EItem::Schug)
    {
        // Everyone ahead within reach gets a jar. From the front of the race it goes over the shoulder instead.
        int32 For = 0; for (bool bAhead : {true, false}) if (!For) for (int32 J = 0; J < Mode->Karts.Num(); ++J) { const AKart& O = *Mode->Karts[J]; const float G = O.Along - K.Along; if (J != Me && !O.bDone && !Quiet(Mode->Course(), O.Along) && (bAhead ? G > 0 && G < 65 : G <= 0 && G > -28)) For |= 1 << J; }
        E.E = float(For); if (!For) { if (K.bPlayer) Mode->Audio->Flat(TEXT("Click"), .8f, .7f); return; }
    }
    if (I == EItem::Ticket && E.Target < 0) return;
    if (I == EItem::Chickpeas) { K.Item = -1; Hands[Me].Spill = 7; Hands[Me].NextSpill = 0; Mode->Sound(TEXT("Rattle"), K.Sim.Pose.P, K.bPlayer ? 1.f : .7f); return; }
    if (E.Target >= 0 && Quiet(Mode->Course(), All()[E.Target]->Along)) return;
    if (Lies(I)) { E.A -= 2.1f; if (Quiet(Mode->Course(), E.A)) return; }
    // Thrown from the lead, the slipper turns around in the air for whoever is second.
    if (I == EItem::Kafkaf && E.Target >= 0 && Mode->Karts[E.Target]->Along < K.Along) E.E = .7f + FMath::Min(K.Along - Mode->Karts[E.Target]->Along, 100.f) * .02f;
    if (I == EItem::Ticket) E.E = 1.f + FMath::Clamp(Mode->Karts[E.Target]->Along - K.Along, 0.f, 200.f) * .006f;
    E.Id = NewId(); K.Item = -1; if (K.bPlayer && (Throws(I) || I == EItem::Pigeons || I == EItem::Inspector || (I == EItem::Taxi && E.Target >= 0) || I == EItem::Schug || I == EItem::Ticket || I == EItem::Hookah || I == EItem::Arak)) Mine.Add(E.Id, 0); Send(E); Spawn(E, 0);
}
void ABalagan::Spill(AKart& K, int32 I)
{
    if (Quiet(Mode->Course(), K.Along) || Quiet(Mode->Course(), K.Along - 1.7f)) { Hands[I].Spill = 0; return; }
    // One heap at a time out of the exhaust, each where the kart really was.
    FEvent E; E.Kind = FEvent::Use; E.Kart = uint8(I); E.Item = uint8(EItem::Chickpeas); E.Id = NewId(); E.Extra = uint8(--Hands[I].Spill); E.A = K.Along - 1.7f; E.B = K.Side + Dice.FRandRange(-.35f, .35f); E.C = K.Sim.Forward(); E.D = float(Dice.RandHelper(1 << 20));
    Send(E); Spawn(E, 0);
}
void ABalagan::Spawn(const FEvent& E, float Late)
{
    AKart& K = *All()[E.Kart]; const EItem I = EItem(E.Item); const FCourse& C = Mode->Course(); const FVector P = K.Sim.Pose.P; FRandomStream R(int32(E.D)); const bool Seen = !bEcho && Late < 1.f;
    if (Quiet(C, E.A)) return;
    if (I == EItem::Pigeons)
    {
        // Ignore an invalid flock rather than letting a sender add extra targets.
        if (E.E < 0 || E.E > 255 || E.E != int32(E.E)) return;
        const int32 Mask = int32(E.E), Rest = Mask & (Mask - 1);
        if ((Mask & (1 << E.Kart)) || (Rest & (Rest - 1))) return;
    }
    if (I != EItem::Chickpeas || E.Extra == 6) ++Tally[E.Item].Uses;
    if (Food() && (I == EItem::Chickpeas || I == EItem::Watermelon || I == EItem::Scooter || I == EItem::Ticket || I == EItem::Schug)) Film(*(TEXT("use_") + FString(ItemText(E.Item).Icon)), K, I == EItem::Scooter ? FVector(330, 190, 110) : FVector(-430, 170, 135));
    if (I == EItem::Bamba)
    {
        // A single event starts all three crunches. Late listeners skip past pulses.
        Hands[E.Kart].Crunch = FMath::Max(0.f, 2.4f - Late);
        if (Seen && K.bPlayer) Mode->Say(TEXT("במבה!"), TEXT("Three boosts"), 1.2f);
        return;
    }
    if (I == EItem::Taxi)
    {
        if (Own(K)) K.Sim.Boost = FMath::Max(K.Sim.Boost, .85f - Late);
        if (Seen)
        {
            Mode->Sound(TEXT("Horn"), P, .95f);
            Mode->Effects->Bits(EBit::Spark, P, K.Sim.V * .4, 12, 2.f);
            if (K.bPlayer) Mode->Say(TEXT("מונית!"), E.Target < 0 ? TEXT("Taxi boost") : TEXT("Make way!"), 1.f);
        }
        if (E.Target < 0) return;
    }
    if (I == EItem::Smoke || I == EItem::Shoko)
    {
        const bool Milk = I == EItem::Shoko;
        if (Milk)
        {
            K.Schug = K.Arak = K.Smoke = K.Splat = Hands[E.Kart].Flock = 0;
            if (Own(K)) K.Sim.Boost = FMath::Max(K.Sim.Boost, 1.45f - Late);
        }
        else K.Mercy = FMath::Max(K.Mercy, 2.f - Late);
        if (Seen)
        {
            Mode->Sound(Milk ? TEXT("Full") : TEXT("Sizzle"), P, .85f);
            Mode->Sound(Milk ? TEXT("Boost") : TEXT("Shield"), P, .55f);
            for (int32 J = -3; J <= 3; ++J)
                Mode->Effects->Puff(P - K.Sim.Pose.Q.GetForwardVector() + K.Sim.Pose.Q.GetRightVector() * (.34 * J),
                    K.Sim.V * .18, Milk ? .24f : .64f, Milk ? .45f : 1.1f,
                    Milk ? FLinearColor(.58f,.25f,.08f) : FLinearColor(.45f,.65f,.78f), .48f);
            if (K.bPlayer) Mode->Say(Milk ? TEXT("שוקו!") : TEXT("מסך עשן"), Milk ? TEXT("Clear eyes and a boost") : TEXT("Hidden for 2 seconds"), 1.15f);
        }
        return;
    }
    if (I == EItem::Limonana) { if (Own(K)) K.Sim.Boost = 1.9f; if (Seen) Mode->Effects->Bits(EBit::Leaf, P - K.Sim.Pose.Q.GetForwardVector() * .9, K.Sim.V * .5, 26, 3.f); }
    else if (I == EItem::Krembo) K.Shield = FMath::Max(K.Shield, 10.f - Late);
    else if (I == EItem::Scooter) { K.Ride = FMath::Max(0.f, 5.5f - Late); K.Schug = K.Slowed = K.Skate = 0; if (K.bPlayer) Mode->Say(TEXT("קורקינט!"), TEXT("Hold on"), 1.6f, FLinearColor(.55f, 1.f, .35f)); }
    else if (Lies(I))
    {
        FSlick S{I, E.Id, E.Kart, E.A, 0, (I == EItem::Hummus ? 75.f : I == EItem::Amba ? 14.f : I == EItem::Pipe ? 7.f : 9.f) - Late, R.FRand() * 6.28f}; if (S.Life <= 0 || Spent.Contains(Key(E.Id, 0))) return;
        const FSpot X = C.At(S.Along); S.Side = FMath::Clamp(E.B, -X.Half + .9f, X.Half - .9f); S.P = X.P + X.Right * S.Side + FVector(0, 0, Mode->Rise(S.Along, S.Side)); S.Age = Late; S.C = Take(I); const FVector Up = FVector::CrossProduct(X.Dir, X.Right).GetSafeNormal();
        if (S.C) { S.C->SetWorldLocationAndRotation((S.P + FVector(0, 0, .004)) * 100., FRotationMatrix::MakeFromXZ(X.Dir, Up.Z < 0 ? -Up : Up).ToQuat() * FQuat(FVector::UpVector, S.Turn)); S.C->SetWorldScale3D(FVector(.05)); }
        // Too much on the road at once: the oldest of its kind goes.
        int32 Same = 0, Oldest = -1; for (int32 J = 0; J < Slicks.Num(); ++J) if (Slicks[J].Kind == I) { ++Same; if (Oldest < 0) Oldest = J; } if (Same > (I == EItem::Hummus ? 22 : 34)) { Give(Slicks[Oldest].C); Slicks.RemoveAt(Oldest); } Slicks.Add(S);
        if (I == EItem::Amba || I == EItem::Pipe)
        {
            if (Seen)
            {
                Mode->Sound(I == EItem::Pipe ? TEXT("Shower") : TEXT("Splat"), S.P, .8f);
                if (K.bPlayer) Mode->Say(ItemText(E.Item).Hebrew, I == EItem::Pipe ? TEXT("Water jet behind you") : TEXT("Oil slick behind you"), 1.f);
            }
            return;
        }
        if (Seen && I == EItem::Hummus) Mode->Effects->Bits(EBit::Hummus, S.P + FVector(0, 0, .2), K.Sim.V * .3, 18, 2.4f);
        if (Seen && I == EItem::Chickpeas) { Mode->Effects->Bits(EBit::Chickpea, S.P + FVector(0, 0, .28), K.Sim.V * .35, 12, 2.6f, 1.2f, float(S.P.Z)); if (E.Extra == 6 && !Own(K)) Mode->Sound(TEXT("Rattle"), P, .7f); return; }
        if (I == EItem::Chickpeas) return;
    }
    else if (Throws(I) && !(I == EItem::Kafkaf && E.E > 0))
    {
        const int32 N = I == EItem::Falafel ? 3 : 1; const float Fast = I == EItem::Falafel ? 21.f : I == EItem::Matkot ? 15.f : I == EItem::Watermelon ? 12.f : 30.f, Roam = (R.FRand() < .5f ? -1 : 1) * R.FRandRange(2.2f, 4.f);
        for (int32 J = 0; J < N; ++J)
        {
            if (Spent.Contains(Key(E.Id, uint8(J)))) continue;
            FShot S{I, E.Id, uint8(J), E.Kart, E.Target, E.A + 1.6f, E.B + (N > 1 ? (J - 1) * .35f : 0.f), FMath::Max(E.C, 6.f) + Fast, N > 1 ? (J - 1) * .9f : I == EItem::Watermelon ? Roam : 0.f, I == EItem::Falafel ? 2.6f : I == EItem::Watermelon ? 8.f : 12.f}; { const FSpot X = C.At(S.Along); S.P = X.P + X.Right * S.Side + FVector(0, 0, S.Up); }
            if (I == EItem::Bourekas)
            {
                S.Life = 2.1f;
                if (Late >= S.Life) continue;
                S.Target = -1; S.P.Z += .68f - S.Up; S.Up = .68f;
            }
            S.C = Take(I); Shots.Add(S);
            // Where it is by now: flown in the same small steps it would have taken. It may hit somebody on the way.
            for (float T = FMath::Min(Late, S.Life); T > 0; T -= 1 / 60.f) { FShot* X = Shots.FindByPredicate([&](const FShot& O) { return O.Id == E.Id && O.Part == J; }); if (!X) break; if (Fly(*X, FMath::Min(T, 1 / 60.f))) { X = Shots.FindByPredicate([&](const FShot& O) { return O.Id == E.Id && O.Part == J; }); if (X) { Give(X->C); Shots.RemoveAt(int32(X - Shots.GetData())); } break; } }
        }
        if (I == EItem::Kafkaf && !bEcho) Mode->Say(TEXT("הכפכף!"), FString::Printf(TEXT("%s threw the slipper"), *K.Called()), 1.8f, FLinearColor(1.f, .55f, .7f));
    }
    else
    {
        const bool Multi = I == EItem::Schug || I == EItem::Pigeons;
        const int32 Mask = Multi ? int32(FMath::Clamp(E.E, 0.f, 255.f)) : 0;
        for (int32 J = 0; J < All().Num(); ++J)
        {
            if (!(Multi ? (Mask >> J & 1) != 0 : J == E.Target) || Spent.Contains(Key(E.Id, uint8(J)))) continue;
            const float Gap = FMath::Abs(All()[J]->Along - E.A); FLob L{I, E.Id, E.Kart, J, I == EItem::Schug ? .55f + Gap * .011f : 1.f + FMath::Min(Gap, 200.f) * .006f}; L.From = P + FVector(0, 0, .7);
            if (I == EItem::Pigeons) L.Time = .6f + FMath::Min(Gap, 60.f) * .009f;
            else if (I != EItem::Schug && E.E > 0) L.Time = FMath::Clamp(E.E, .3f, 3.f);
            L.Age = Late; L.C = Take(I); Lobs.Add(L);
            if (Seen && All()[J]->bPlayer && L.Time > Late && !Quiet(C, All()[J]->Along))
            {
                if (I == EItem::Inspector) Mode->Say(TEXT("פקח חניה!"), TEXT("Brake to avoid the inspector"), L.Time - Late);
                if (I == EItem::Pigeons) Mode->Say(TEXT("יונים!"), TEXT("Pigeons incoming"), L.Time - Late);
            }
        }
        if (I == EItem::Kafkaf && !bEcho) Mode->Say(TEXT("הכפכף!"), FString::Printf(TEXT("%s threw the slipper"), *K.Called()), 1.8f, FLinearColor(1.f, .55f, .7f));
        if (I == EItem::Ticket && Seen && K.bPlayer) Mode->Say(TEXT("פקח!"), TEXT("The parking inspector is on the way"), 1.4f, FLinearColor(1.f, .84f, .3f));
    }
    if (I == EItem::Taxi) return;
    if (Seen) Mode->Sound(FName(I == EItem::Inspector ? TEXT("Whistle") : I == EItem::Pigeons ? TEXT("Rattle") : I == EItem::Limonana ? TEXT("Boost") : I == EItem::Krembo ? TEXT("Shield") : I == EItem::Hummus ? TEXT("Splat") : I == EItem::Scooter ? TEXT("Bell") : TEXT("Throw")), P, K.bPlayer ? 1.f : .7f);
}

// ---- Being hit ----

void ABalagan::Contact(AKart& K, int32 By, EItem What, uint16 Id, uint8 P)
{
    // Only ever called for a kart of our own. This is the one place that decides.
    if (!Own(K) || K.bDone || Quiet(Mode->Course(), K.Along)) return;
    const bool Braked = What == EItem::Inspector && K.Input.Brake > .25f;
    const bool Safe = Braked || K.Ghost > 0 || K.Sim.SpinOut > 0 || K.Ride > 0 || K.Mercy > 0; if (What == EItem::Chickpeas && (Safe || K.Sure > 0)) return;
    FEvent E; E.Kind = FEvent::Hit; E.Kart = uint8(Index(K)); E.By = uint8(By); E.Item = uint8(What); E.Id = Id; E.Extra = P; E.C = Safe ? Shrugged : K.Shield > 0 ? Popped : Full; E.B = Dice.FRand() < .5f ? -1.f : 1.f;
    E.A = What == EItem::Arak ? 2.4f : What == EItem::Hookah ? 1.65f : What == EItem::Hummus ? 1.25f : What == EItem::Schug ? 3.2f : What == EItem::Chickpeas ? 1.15f : What == EItem::Ticket ? 2.6f : 1.05f;
    switch (What)
    {
    case EItem::Bourekas: E.A = 1.15f; break;
    case EItem::Amba: E.A = 1.7f; break;
    case EItem::Inspector: E.A = 2.2f; break;
    case EItem::Pipe: E.A = .65f; break;
    case EItem::Pigeons: E.A = 1.45f; break;
    case EItem::Taxi: E.A = .7f; break;
    default: break;
    }
    if (Braked && K.bPlayer) Mode->Say(TEXT("ניצלת!"), TEXT("Dodged the inspector"), 1.f);
    if (What == EItem::Chickpeas) K.Sure = 5.f; Send(E); Land(E, 0);
}
void ABalagan::Land(const FEvent& E, float Late)
{
    struct FLine { const TCHAR *Shout, *Got, *Cry; };
    static const FLine Lines[int32(EItem::Count)] = {{TEXT("חומוסססס!"), TEXT("got hummused"), TEXT("אויש!")}, {TEXT("טעים?"), TEXT("got falafeled"), TEXT("אויש!")}, {TEXT("פלוק!"), TEXT("got a matkot ball"), TEXT("אויש!")}, {}, {}, {TEXT("אמרתי לך!"), TEXT("got the slipper"), TEXT("סבתא!!!")},
        {TEXT("חריף?"), TEXT("got schug in the eyes"), TEXT("העיניים!!!")}, {TEXT("בתיאבון!"), TEXT("is skating on chickpeas"), TEXT("מחליק!")}, {TEXT("אבטיח!!"), TEXT("got watermeloned"), TEXT("אבטיח?!")}, {TEXT("דו״ח!"), TEXT("got a parking ticket"), TEXT("דו״ח חניה!")}, {},
        {TEXT("עשן!"), TEXT("drove into your smoke"), TEXT("עשן!")}, {}, {},
        {TEXT("לחיים!"), TEXT("is seeing double"), TEXT("ערק!")}, {},
        {TEXT("בתיאבון!"), TEXT("caught a flying bourekas"), TEXT("בורקס מעופף!")},
        {TEXT("עמבה!"), TEXT("slipped on amba"), TEXT("כתם עמבה!")},
        {TEXT("נתפס!"), TEXT("lost turbo privileges"), TEXT("פקח חניה!")},
        {TEXT("איזה שפריץ!"), TEXT("hit the water jet"), TEXT("צינור התפוצץ!")},
        {TEXT("יונים!"), TEXT("got splattered"), TEXT("יונים!")},
        {TEXT("זוזו!"), TEXT("made way for a taxi"), TEXT("מונית!")}};
    AKart& K = *All()[E.Kart]; AKart* From = All().IsValidIndex(E.By) ? All()[E.By].Get() : nullptr; const EItem What = EItem(E.Item); const EOutcome Came = E.C > 1.5f ? Shrugged : E.C > .5f ? Popped : Full;
    // A delayed report belongs to the victim's owner. Keep its score and retire
    // the object even if the remote kart has since entered the quiet zone.
    const bool Known = What != EItem::Chickpeas && Spent.Contains(Key(E.Id, E.Extra)); if (What != EItem::Chickpeas) Retire(E.Id, E.Extra);
    auto& T = Tally[E.Item]; Came == Full ? ++T.Hits : Came == Popped ? ++T.Popped : ++T.Shrugged;
    // It reached them while nothing could touch them. The thrower should know it was not a miss.
    if (Came == Shrugged) { if (!bEcho && From && From->bPlayer && From != &K && Mine.Remove(E.Id)) Mode->Say(TEXT("כמעט!"), FString::Printf(TEXT("%s shrugged it off"), *K.Called()), 1.1f, FLinearColor(.72f, .76f, .82f)); return; }
    if (Food()) Film(*(TEXT("hit_") + FString(ItemText(E.Item).Icon)), K, FVector(330, 150, 125));
    const bool Seen = !bEcho && Late < 1.5f && !Quiet(Mode->Course(), K.Along); const FVector At = K.Sim.Pose.P + FVector(0, 0, What == EItem::Hummus ? .05 : .45); const float Floor = float(K.Sim.Pose.P.Z) - K.Sim.T.Centre;
    if (Seen)
    {
        const EBit Mess = What == EItem::Bourekas ? EBit::Crumb : What == EItem::Pipe ? EBit::Water :
            What == EItem::Amba ? EBit::Chickpea : What == EItem::Pigeons ? EBit::Confetti : What == EItem::Taxi ? EBit::Spark :
            What == EItem::Hummus ? EBit::Hummus : What == EItem::Falafel ? EBit::Crumb : What == EItem::Schug ? EBit::Schug : What == EItem::Chickpeas ? EBit::Chickpea : What == EItem::Watermelon ? EBit::Melon : EBit::Plastic; const bool Wet = What == EItem::Hummus || What == EItem::Falafel || What == EItem::Watermelon;
        Mode->Effects->Bits(Mess, At, K.Sim.V * .45, Wet ? 46 : What == EItem::Schug ? 34 : 14, 4.6f, 1.25f, Floor); if (What == EItem::Falafel) Mode->Effects->Bits(EBit::Leaf, At, K.Sim.V * .4, 14, 3.5f);
        if (What == EItem::Watermelon) { Mode->Effects->Bits(EBit::Leaf, At, K.Sim.V * .4, 16, 4.f, 2.4f, Floor); for (int32 I = 0; I < 6; ++I) Mode->Effects->Puff(At, K.Sim.V * .3, .5f, .7f, FLinearColor(.95f, .12f, .14f), .5f); }
        if (What == EItem::Schug) { Mode->Effects->Bits(EBit::Spark, K.Mouth(), K.Sim.V, 14, 3.f); for (int32 I = 0; I < 4; ++I) Mode->Effects->Puff(K.Mouth(), K.Sim.V * .8, .22f, .5f, FLinearColor(1.f, .34f, .05f), .8f); }
    }
    const bool Ours = Seen && From && From->bPlayer && From != &K; if (Ours) { Mine.Remove(E.Id); Mode->Audio->Flat(TEXT("Gold"), .8f, Came == Popped ? .7f : 1.f); }
    if (Came == Popped && Ours) Mode->Say(TEXT("קרמבו!"), FString::Printf(TEXT("%s had a krembo on"), *K.Called()), 1.5f, FLinearColor(.8f, .85f, .9f));
    if (Came == Popped) { K.Shield = 0; if (Own(K)) K.Mercy = .8f; if (Seen) { Mode->Effects->Bits(EBit::Plastic, K.Sim.Pose.P + FVector(0, 0, .7), K.Sim.V, 16, 4.f); Mode->Sound(TEXT("ShieldPop"), At, 1); } return; }
    const bool Food = What == EItem::Hummus || What == EItem::Falafel || What == EItem::Watermelon, Spins = Food || What == EItem::Matkot || What == EItem::Kafkaf; auto& S = K.Sim;
    auto& Hand = Hands[E.Kart];
    const float Left = FMath::Max(0.f, E.A - Late);
    switch (What)
    {
    case EItem::Bourekas:
    case EItem::Taxi:
        Hand.Drag = FMath::Max(Hand.Drag, Left);
        break;
    case EItem::Amba:
        K.Skate = FMath::Max(K.Skate, Left);
        break;
    case EItem::Inspector:
        Hand.Clamp = FMath::Max(Hand.Clamp, Left);
        break;
    case EItem::Pipe:
        if (Own(K)) { S.V.Z += 3.2; S.V.X *= .84; S.V.Y *= .84; S.Boost = 0; }
        K.Squash = FMath::Max(K.Squash, Left);
        break;
    case EItem::Pigeons:
        Hand.Flock = FMath::Max(Hand.Flock, Left);
        if (K.bPlayer) K.Splat = FMath::Max(K.Splat, Left * .62f);
        break;
    default: break;
    }
    if (What == EItem::Hookah || What == EItem::Arak)
    {
        const bool Fog = What == EItem::Hookah;
        (Fog ? K.Smoke : K.Arak) = FMath::Max(0.f, (Fog ? 1.65f : 2.4f) - Late);
        if (Seen)
        {
            Mode->Sound(Fog ? TEXT("Cough") : TEXT("Bell"), At, .8f);
            if (!Fog) Mode->Effects->Bits(EBit::Water, At, S.V * .3, 20, 3.f);
        }
    }
    if (What == EItem::Schug) K.Schug = FMath::Max(0.f, E.A - Late); if (What == EItem::Ticket) K.Slowed = FMath::Max(0.f, E.A - Late); if (What == EItem::Chickpeas) K.Skate = FMath::Max(0.f, E.A - Late);
    if (Own(K))
    {
        if (Spins)
        {
            S.SpinOut = E.A; S.V *= What == EItem::Hummus ? .76 : .60; S.V.Z += What == EItem::Hummus ? .6 : What == EItem::Watermelon ? 1.6 : 3.1; S.Boost = 0;
            const FSpot Way = Mode->Course().At(K.Along + 9); const FVector Nose = S.Pose.Q.GetForwardVector();
            S.SpinLeft = E.B * 2.f * PI + FMath::FindDeltaAngleRadians(FMath::Atan2(float(Nose.Y), float(Nose.X)), FMath::Atan2(float(Way.Dir.Y), float(Way.Dir.X))); if (What == EItem::Kafkaf) S.V.Z -= 1.6;
        }
        // With this many coolers about, whoever was hit gets a moment to drive.
        if (What == EItem::Chickpeas) S.W += S.Pose.Q.GetUpVector() * E.B * .9; else K.Mercy = E.A + 2.6f;
        if (K.bPlayer && What != EItem::Arak && What != EItem::Hookah) { if (Food) K.Splat = 1.f; Mode->Shake = FMath::Max(Mode->Shake, Spins ? 1.f : .55f); }
    }
    if (What == EItem::Kafkaf || What == EItem::Watermelon) K.Squash = FMath::Max(0.f, 1.f - Late); if (What == EItem::Hummus || What == EItem::Falafel) K.Dirty = FMath::Max(0.f, 14.f - Late);
    // The same falafel cannot score twice, even when two people saw it hit them.
    ++K.Taken; if (From && From != &K && !Known) { From->Laugh = 2.2f; ++From->Landed; }
    if (!Seen) return; const FLine& L = Lines[E.Item];
    if (Spins && (K.bPlayer || (From && From->bPlayer && From != &K))) Mode->Drama(K.bPlayer ? .45f : .6f, E.Kart);
    if (From && From->bPlayer && From != &K) Mode->Say(L.Shout, FString::Printf(TEXT("%s %s"), *K.Called(), L.Got), 1.7f, FLinearColor(1.f, .84f, .3f));
    else if (K.bPlayer && What >= EItem::Bourekas)
    {
        const TCHAR* Outcome = What == EItem::Bourekas ? TEXT("Pastry slowdown") : What == EItem::Amba ? TEXT("Slipping on amba") :
            What == EItem::Inspector ? TEXT("Boost blocked") : What == EItem::Pipe ? TEXT("Water jet!") :
            What == EItem::Pigeons ? TEXT("Pigeon splatter!") : TEXT("Taxi slowdown");
        Mode->Say(L.Cry, Outcome, 1.3f, FLinearColor(1.f, .5f, .35f));
    }
    else if (K.bPlayer) Mode->Say(L.Cry, From && From != &K ? From->Called() + (What == EItem::Ticket ? TEXT(" called the inspector") : TEXT(" got you")) : FString::Printf(TEXT("Your own %s. Classic."), What == EItem::Hummus ? TEXT("hummus") : TEXT("chickpeas")), 1.7f, FLinearColor(1.f, .5f, .35f));
    Mode->Sound(What == EItem::Bourekas ? TEXT("Splat") : What == EItem::Amba ? TEXT("Sizzle") :
        What == EItem::Inspector ? TEXT("Slap") : What == EItem::Pipe ? TEXT("Shower") :
        What == EItem::Pigeons ? TEXT("Rattle") : What == EItem::Taxi ? TEXT("Horn") : What == EItem::Schug ? TEXT("Sizzle") : What == EItem::Chickpeas ? TEXT("Rattle") : What == EItem::Ticket ? TEXT("Slap") : What == EItem::Watermelon ? TEXT("Squash") : Food ? TEXT("Splat") : TEXT("Bonk"), At, 1.f); if (From && From != &K) Mode->Voice(*From, TEXT("Hit"));
    if (What == EItem::Schug) Mode->Sound(TEXT("Cough"), At, K.bPlayer ? 1.f : .8f); else if (What != EItem::Chickpeas) Mode->Voice(K, TEXT("Ouch"));
}

// ---- Picking things up ----

void ABalagan::Open(const FEvent& E, float Late)
{
    if (!Boxes.IsValidIndex(E.Id)) return; auto& B = Boxes[E.Id]; AKart& K = *All()[E.Kart]; ++Opened;
    if (BoxRest - Late > B.Back) { B.Back = BoxRest - Late; if (B.C) B.C->SetVisibility(false); } if (bEcho || Late > 1) return;
    Mode->Effects->Bits(EBit::Water, B.P, K.Sim.V * .6, 22, 3.5f); Mode->Effects->Bits(EBit::Plastic, B.P, K.Sim.V * .7, 8, 3.f); if (K.bPlayer) Mode->Sound(TEXT("Pickup"), B.P, 1);
}
void ABalagan::Flush(int32 I)
{
    auto& H = Hands[I]; if (!H.Mask) return; FEvent E; E.Kind = FEvent::Grab; E.Kart = uint8(I); E.Id = uint16(H.Run); E.Extra = H.Mask; E.A = float(Mode->Karts[I]->Beans); E.B = H.bTurbo; E.C = H.Since; H.Mask = 0; H.bTurbo = false; Send(E);
}
void ABalagan::Wash(AKart& K, float Late)
{
    Hands[Index(K)].Flock = 0;
    const bool Bad = K.Smoke > 0 || K.Arak > 0 || K.Schug > .4f || K.Dirty > .5f || K.Splat > .2f; K.Smoke = K.Arak = 0; K.Dirty = FMath::Min(K.Dirty, .3f); if (bEcho) return; ++Washed; if (Own(K)) K.Schug = K.Splat = 0; if (Late > .6f) return;
    if (Food()) Film(TEXT("shower"), K, FVector(520, 60, 150)); Mode->Effects->Bits(EBit::Water, K.Sim.Pose.P + FVector(0, 0, .8), K.Sim.V * .7, 40, 4.f, 1.1f, float(K.Sim.Pose.P.Z) - .27f); Mode->Sound(TEXT("Shower"), K.Sim.Pose.P, K.bPlayer ? 1.f : .6f);
    if (K.bPlayer && Bad) Mode->Say(TEXT("אחחח..."), TEXT("All clean"), 1.2f, FLinearColor(.55f, .85f, 1.f));
}
void ABalagan::Gather(const FEvent& E, float Late)
{
    if (E.Id == Shower) { Wash(*All()[E.Kart], Late); return; }
    if (!Field.Runs.IsValidIndex(E.Id)) return; const auto& R = Field.Runs[E.Id]; AKart& K = *All()[E.Kart]; K.Beans = FMath::Clamp(int32(E.A), 0, 10); if (E.B > 0) ++Turbos;
    for (int32 J = 0; J < R.Num; ++J) if (E.Extra >> J & 1) { auto& B = Field.Beans[R.First + J]; ++Eaten; B.Back = FMath::Max(B.Back, BeanRest - Late - E.C * .5f); if (!bEcho && Late < .6f) Mode->Effects->Bits(EBit::Chickpea, B.P, K.Sim.V * .6, 3, 2.f, .7f, float(B.P.Z) - .4f); }
}
void ABalagan::Pick(AKart& K, int32 I, float Dt)
{
    // The whole way since the last picture counts, or a slow computer would jump over things. A kart put back on the road has not driven there.
    const FVector To(K.Sim.Pose.P.X, K.Sim.Pose.P.Y, 0); FVector From = Hands[I].bFrom ? Hands[I].From : To; if (FVector::DistSquared(From, To) > 64) From = To; Hands[I].From = To; Hands[I].bFrom = true;
    auto Touches = [&](const FVector& P, double Reach) { return FMath::PointDistToSegmentSquared(FVector(P.X, P.Y, 0), From, To) <= Reach * Reach; };
    if (K.bDone || Quiet(Mode->Course(), K.Along)) { Flush(I); return; }
    auto& H = Hands[I]; if (H.Mask && (H.Since += Dt) > .3f) Flush(I); H.Combo = FMath::Max(0.f, H.Combo - Dt); if (H.Combo <= 0) H.Streak = 0;
    for (int32 J = 0; J < Boxes.Num(); ++J)
    {
        auto& B = Boxes[J]; if (B.Back > 0 || FMath::Abs(K.Along - B.Along) > 10 || !Touches(B.P, K.bPlayer ? 1.3 : 1.12)) continue;   // for a person, wherever the kart and the cooler are seen to touch
        if (K.Item >= 0 && !K.bPlayer) continue;   // a computer driver with full hands leaves it for the others
        if (K.Item >= 0 && K.ItemRoll <= 0) { ++Kept; Mode->Say(TEXT("ידיים מלאות"), TEXT("Use your item first"), 1.f, FLinearColor(.72f, .76f, .82f)); }   // it still bursts: driving through one always does something
        if (K.Item < 0) { K.Item = int32(Roll(K)); K.ItemRoll = K.bPlayer ? .58f : .3f; K.UseIn = Dice.FRandRange(3.f, 7.f); }
        FEvent E; E.Kind = FEvent::Box; E.Kart = uint8(I); E.Id = uint16(J); Send(E); Open(E, 0);
    }
    for (int32 J = 0; J < Field.Runs.Num(); ++J)
    {
        const auto& R = Field.Runs[J]; if (K.Along < R.From - 2 || K.Along > R.To + 10) continue;
        for (int32 N = 0; N < R.Num; ++N)
        {
            auto& B = Field.Beans[R.First + N]; if (B.Back > 0 || Quiet(Mode->Course(), B.Along) || !Touches(B.P, 1)) continue;
            if (H.Mask && H.Run != J) Flush(I); if (!H.Mask) { H.Run = J; H.Since = 0; } H.Mask |= 1 << N; B.Back = BeanRest; ++Eaten; K.Beans = FMath::Min(10, K.Beans + (B.bGold ? 3 : 1)); H.Combo = 1.6f; ++H.Streak;
            Mode->Effects->Bits(EBit::Chickpea, B.P, K.Sim.V * .8, B.bGold ? 9 : 4, 2.6f, .7f, float(B.P.Z) - .4f); if (B.bGold) Mode->Effects->Bits(EBit::Spark, B.P, K.Sim.V * .8, 10, 3.f); else Mode->Effects->Puff(B.P, K.Sim.V * .8, .16f, .3f, FLinearColor(1.f, .80f, .42f), .5f);
            // Each one in a row sounds a step higher up a major scale.
            if (K.bPlayer) { static const float Step[] = {0, 2, 4, 5, 7, 9, 11, 12, 14, 16}; Mode->Audio->Flat(B.bGold ? TEXT("Gold") : TEXT("Bean"), B.bGold ? .8f : .6f, FMath::Pow(2.f, Step[FMath::Min(H.Streak - 1, 9)] / 12.f)); }
        }
    }
    // Ten make a turbo. A person gets it at once; a rival saves it for a straight.
    if (K.Beans >= 10 && H.Clamp <= 0 && K.Sim.SpinOut <= 0 && K.Slowed <= 0 && (K.bPlayer || Mode->Course().At(FMath::Min(K.Along + 40, Mode->Course().Length - 1)).Speed > 26))
    {
        if (Food()) Film(TEXT("beanturbo"), K, FVector(-330, 190, 70)); K.Beans = 0; K.Sim.Boost = FMath::Max(K.Sim.Boost, 1.35f); ++Turbos; if (!H.Mask) { H.Run = FMath::Max(H.Run, 0); H.Since = 0; }
        FEvent E; E.Kind = FEvent::Grab; E.Kart = uint8(I); E.Id = uint16(H.Run); E.Extra = H.Mask; E.A = 0; E.B = 1; E.C = H.Since; H.Mask = 0; Send(E);
        if (K.bPlayer) { Mode->Audio->Flat(TEXT("Full"), .9f); Mode->Say(TEXT("גרגירים!"), TEXT("Chickpea turbo"), 1.1f, FLinearColor(1.f, .84f, .3f)); }
    }
}

// ---- Every frame ----

void ABalagan::Bear(AKart& K, int32 I, float Dt)
{
    // What everyone carries around with them. All of it runs out by itself in every game.
    for (float* X : {&K.Smoke, &K.Arak, &K.Shield, &K.ItemRoll, &K.Laugh, &K.Schug, &K.Slowed, &K.Ride, &K.Skate, &K.Mercy, &K.Sure}) *X = FMath::Max(0.f, *X - Dt);
    auto& H = Hands[I];
    const float Before = H.Crunch;
    for (float* X : {&H.Wet, &H.Crunch, &H.Clamp, &H.Drag, &H.Flock}) *X = FMath::Max(0.f, *X - Dt);
    if (Before > 0 && !K.bDone && !Quiet(Mode->Course(), K.Along))
    {
        for (float Pulse : {2.4f, 1.5f, .6f}) if (Before >= Pulse && H.Crunch < Pulse)
        {
            if (Own(K) && H.Clamp <= 0 && K.Slowed <= 0) K.Sim.Boost = FMath::Max(K.Sim.Boost, .56f);
            if (!bEcho)
            {
                Mode->Sound(TEXT("Bean"), K.Sim.Pose.P, .85f);
                Mode->Effects->Bits(EBit::Crumb, K.Sim.Pose.P, K.Sim.V * .4, 14, 2.2f);
            }
        }
    }
    // Out of a spin with a short push, so that being hit costs a place and not the race.
    const bool Spun = K.Sim.SpinOut > 0; if (H.bSpun && !Spun && K.Mercy > 0 && Own(K) && !K.bDone) K.Sim.Boost = FMath::Max(K.Sim.Boost, 1.2f); H.bSpun = Spun;
    // Asked as a line to cross: a fast kart, or one heard about fifteen times a second, would jump over a puddle's width.
    const float Was = H.Was; H.Was = K.Along; for (const auto& S : Field.Showers) if (!Quiet(Mode->Course(), K.Along) && Was < S.Along && K.Along >= S.Along && K.Along - Was < 15 && FMath::Abs(K.Side - S.Side) < 1.35f && H.Wet <= 0)
    {
        // Water washes it all off. The owner says so: two games can disagree by a hand's width about who drove through and who drove past.
        H.Wet = 1; if (Own(K)) { FEvent E; E.Kind = FEvent::Grab; E.Kart = uint8(I); E.Id = Shower; Send(E); Wash(K, 0); }
    }
    if (bEcho) { K.Dirty = FMath::Max(0.f, K.Dirty - Dt); return; }
    K.Splat = FMath::Max(0.f, K.Splat - Dt * .62f);   // with what the race takes off, the road is clear again after a second
    static const FKartTune Std; auto& S = K.Sim; K.Skill = K.Keen * (K.Schug > 0 ? .87f : H.Flock > 0 ? .82f : K.Smoke > 0 || K.Arak > 0 ? .91f : 1.f); S.T.Grip = K.Skate > 0 ? .40f : Std.Grip; S.T.TopSpeed = Std.TopSpeed * (K.IsLime() ? .96f : 1.f) * (K.Slowed > 0 ? .34f : 1.f + K.Haul);
    if (Own(K))
    {
        // The inspector caps normal speed as well, so the hit matters without an active boost.
        if (H.Clamp > 0) { S.Boost = 0; S.T.TopSpeed *= .83f; }
        if (H.Drag > 0 && S.Forward() > 8)
        {
            const float Factor = FMath::Exp(-Dt * .55f);
            S.V.X *= Factor; S.V.Y *= Factor;
        }
        if (K.Slowed > 0) { S.Boost = 0; if (S.Forward() > 10) S.V *= FMath::Exp(-Dt * 1.5f); }
        if (K.Ride > 0) S.Boost = FMath::Max(S.Boost, .15f);
        if (H.Spill > 0 && !K.bDone && (H.NextSpill -= Dt) <= 0) { H.NextSpill = .17f; Spill(K, I); }
    }
    // The exhaust: a cough now and then, more under power, a stream under turbo.
    const AKart* Me = Mode->Player(); if (!Me || K.bDone || K.Ride > 0 || FVector::DistSquared(Me->Sim.Pose.P, S.Pose.P) > 55. * 55.) return;
    const FVector Fwd = S.Pose.Q.GetForwardVector(), Pipe = S.Pose.P - Fwd * .98 + S.Pose.Q.GetUpVector() * .06; const float Floor = float(S.Pose.P.Z) - S.T.Centre; const FVector Slope = FVector(Fwd.X, Fwd.Y, 0) * Fwd.Z;
    H.Cough -= Dt * (S.Boost > 0 || H.Spill > 0 ? 34.f : .7f + 3.2f * K.Input.Throttle); if (H.Cough <= 0)
    {
        const bool Turbo = S.Boost > 0; H.Cough = FMath::FRandRange(.6f, 1.4f); const int32 N = Turbo || FMath::FRand() < .75f ? 1 : 3;
        Mode->Effects->Bits(EBit::Chickpea, Pipe, S.V * (Turbo ? .42 : .55) - Fwd * 1.5 + FVector(0, 0, 1.1), N, Turbo ? 1.5f : .9f, Turbo ? 1.15f : 1.f, Floor, Slope); if (!Turbo) Mode->Effects->Puff(Pipe, S.V * .5, .09f, .35f, FLinearColor(.45f, .42f, .38f), .35f);
    }
    if (K.Schug > 0 && !K.bHeadless)
    {
        // Fire from the mouth, steam from the ears. Both travel with the driver, or at this speed they would be metres behind before anyone saw them.
        const FVector M = K.Mouth(), Up = S.Pose.Q.GetUpVector(), Side = S.Pose.Q.GetRightVector(); const float Hot = FMath::Min(K.Schug, 1.f);
        for (float N = Dt * 75 * Hot; FMath::FRand() < N; N -= 1) Mode->Effects->Puff(M + Fwd * .04 - Up * .04, S.V + Fwd * FMath::FRandRange(1.6f, 3.f) + Up * .1, .075f, .28f, FLinearColor(1.f, FMath::FRandRange(.16f, .62f), .02f), 1.f, .5f);
        if (FMath::FRand() < Dt * 18) Mode->Effects->Bits(EBit::Spark, M, S.V + Fwd * 2.6, 1, .9f, .8f);
        for (int32 E : {-1, 1}) if (FMath::FRand() < Dt * 20 * Hot) Mode->Effects->Puff(M - Fwd * .12 + Side * E * .17 + Up * .08, S.V + Side * E * 1.5 + Up * .7, .07f, .45f, FLinearColor(.96f, .96f, .96f), .8f, .9f);
    }
}
bool ABalagan::Fly(FShot& S, float Dt)
{
    const FCourse& C = Mode->Course(); S.Age += Dt; S.Wait = FMath::Max(0.f, S.Wait - Dt); if ((S.Life -= Dt) <= 0) return true;
    const bool Hunting = All().IsValidIndex(S.Target); S.Along += S.Speed * Dt; S.Side += S.Drift * Dt; const FSpot X = C.At(S.Along); float Up = .42f; const float Edge = S.Kind == EItem::Watermelon ? .45f : .2f;
    if (FMath::Abs(S.Side) > X.Half - Edge) { S.Side = FMath::Clamp(S.Side, -X.Half + Edge, X.Half - Edge); S.Drift = -FMath::Sign(S.Side) * FMath::Abs(S.Drift); }
    if (Hunting)
    {
        const AKart& T = *All()[S.Target]; float Gap = T.Along - S.Along; S.Side += FMath::Clamp(T.Side - S.Side, -5.5f * Dt, 5.5f * Dt); S.Speed = FMath::Max(S.Speed, T.Sim.Forward() + 9.f);
        // It has caught somebody whose own game decides. It stays with them until the answer comes, and gives up if none does.
        if (!Own(T) && (Gap < .6f || S.Held > 0)) { if (Gap < .6f) { S.Along = T.Along - .6f; Gap = .6f; } if ((S.Held += Dt) > .9f) return true; }
        if (S.Kind == EItem::Kafkaf) { Up = FMath::Clamp(.7f + Gap * .16f, .7f, 5.2f); S.Speed = FMath::Max(S.Speed, T.Sim.Forward() + 17.f); } else Up = .45f + .5f * FMath::Abs(FMath::Sin(S.Age * 5.5f));
        if (Gap < -3 || T.bDone) return true;
    }
    else if (S.Kind == EItem::Bourekas) Up = .68f + .14f * FMath::Sin(S.Age * 11.f);
    else if (S.Kind == EItem::Falafel) Up = .30f + .28f * FMath::Abs(FMath::Sin(S.Age * 7.f));
    else if (S.Kind == EItem::Watermelon) Up = .43f + .22f * FMath::Exp(-S.Age * .5f) * FMath::Abs(FMath::Sin(S.Age * 6.f));
    if (S.Along >= C.Length - 20 || Quiet(C, S.Along)) return true;
    S.Up = FMath::Lerp(S.Up, Up, FMath::Min(1.f, Dt * 9)); const FVector Last = S.P; S.P = X.P + X.Right * S.Side + FVector(0, 0, S.Up);
    for (int32 J = 0; J < All().Num() && S.Wait <= 0; ++J)
    {
        AKart& K = *All()[J]; if (J == S.Owner || K.bDone || Quiet(C, K.Along) || (S.Kind == EItem::Kafkaf && J != S.Target)) continue; const float Pass = FMath::Max(S.Kind == EItem::Watermelon ? 1.2f : 1.05f, float((S.P - Last).Size()) * .5f + .7f);
        if (FVector::DistSquared(K.Sim.Pose.P + FVector(0, 0, .2), S.P) >= FMath::Square(Pass)) continue;
        // Somebody else's kart: they say whether it counts. Until they have had time to, it leaves everyone behind them alone.
        if (!Own(K)) { S.Wait = .5f; break; }
        const uint16 Id = S.Id; const uint8 P = S.Part; const EItem Kind = S.Kind; const int32 By = S.Owner; Contact(K, By, Kind, Id, P); return true;   // S is gone by now
    }
    return false;
}
bool ABalagan::Carry(FLob& L, float Dt)
{
    AKart& T = *All()[L.Target]; if (T.bDone || Quiet(Mode->Course(), T.Along)) return true; L.Age += Dt; if (L.Age < L.Time) return false;
    if (Own(T)) { const uint16 Id = L.Id; const uint8 P = uint8(L.Target); Contact(T, L.Owner, L.Kind, Id, P); } return true;
}
bool ABalagan::CoolerAhead(AKart& K, float& Side) const
{
    if (K.Item >= 0 || Quiet(Mode->Course(), K.Along)) { K.Cooler = -1; return false; }
    // Whatever stands within three to four seconds: time enough to drift across to any place on the road.
    const float V = FMath::Max(K.Sim.Forward(), 6.f); auto In = [&](const FBox& B) { return (B.Along - K.Along) / V; };
    auto Free = [&](int32 J, float& Cost)
    {
        const auto& B = Boxes[J]; const float There = In(B); if (B.Along < K.Along + 1 || There > 3.6f || B.Back > There) return false;
        // Now and then a driver just does not see them, the slower ones more often. The same driver misses the same ones for as long as they are ahead.
        if (FMath::Frac(FMath::RoundToFloat((B.Along - 130 - RowStep * .5f) / RowGap) * .263f + K.Racer * .381f) < (1.f - K.Keen) * .8f) return false;
        const float Across = FMath::Abs(B.Side - K.Side); if (Across > .9f + 2.6f * There) return false;   // too far over to get there
        // Not far from the good line, least of all in a bend, and the nearer row first.
        const FSpot X = Mode->Course().At(B.Along); Cost = Across + (X.Speed < 29 ? .6f : .2f) * FMath::Abs(B.Side - X.Line) + There * 1.5f;
        // Somebody who gets there just before leaves nothing behind. A computer driver has said which one it wants, a person is taken to go straight on.
        for (const auto& O : All())
        {
            if (O == &K || O->bDone || O->Along > B.Along || (O->Item >= 0 && !O->bPlayer)) continue; const float When = (B.Along - O->Along) / FMath::Max(O->Sim.Forward(), 6.f);
            if (When > There + .25f || When < There - BoxRest) continue;
            if (O->Cooler >= 0 ? O->Cooler == J : (O->bPlayer || O->Who >= 0) && FMath::Abs(O->Side - B.Side) < 1.1f) return false;
        }
        return true;
    };
    // Stay with the choice while it holds, or the kart would weave between two.
    float Cost = 0, Best = 99; if (!Boxes.IsValidIndex(K.Cooler) || !Free(K.Cooler, Cost)) { K.Cooler = -1; for (int32 J = 0; J < Boxes.Num(); ++J) if (Free(J, Cost) && Cost < Best) { Best = Cost; K.Cooler = J; } }
    if (K.Cooler < 0) return false; Side = Boxes[K.Cooler].Side; return true;
}
bool ABalagan::SlickAhead(const AKart& K, float Reach, float& Side) const
{
    float Best = Reach; bool Any = false;
    for (const auto& S : Slicks) { const float G = S.Along - K.Along; if (G > .5f && G < Best) { Best = G; Side = S.Side; Any = true; } } return Any;
}
void ABalagan::Step(float Dt)
{
    if (!bOn) return; Clock += Dt; const auto& Karts = All(); if (Hands.Num() < Karts.Num()) Hands.SetNum(Karts.Num());
    if (bEcho)
    {
        // What the others' games would know: where the karts were at the last of fifteen messages a second.
        if ((StateAt -= Dt) <= 0) { StateAt += 1 / 15.f; for (int32 I = 0; I < Karts.Num(); ++I) { const AKart& K = *Mode->Karts[I]; AKart& D = *Karts[I]; D.Sim = K.Sim; D.Along = K.Along; D.Side = K.Side; D.Rank = K.Rank; D.bDone = K.bDone; D.Racer = K.Racer; D.Shield = K.Shield; D.Schug = K.Schug; } }
        while (Post.Num() && Post[0].Due <= Clock) { const FPost P = Post[0]; Post.RemoveAt(0); ++Heards; Heard(P.E, Clock - P.At); }
    }
    Field.Step(Dt);
    for (int32 I = 0; I < Karts.Num(); ++I)
    {
        AKart& K = *Karts[I];
        if (Own(K))
        {
            if (Echo && Quiet(Mode->Course(), K.Along))
            {
                ++QuietSteps;
                const int32 Before = Eaten;
                Pick(K, I, Dt);
                QuietEvents += Eaten - Before;
            }
            else Pick(K, I, Dt);
        }
        Bear(K, I, Dt);
    }
    for (auto& B : Boxes) if (B.Back > 0 && (B.Back -= Dt) <= 0) { B.Back = 0; if (B.C) B.C->SetVisibility(true); }
    // A contact takes things out of these lists, so they are walked by number and looked up again afterwards.
    TArray<uint32, TInlineAllocator<32>> Gone; TArray<uint16, TInlineAllocator<16>> Dry;
    for (auto& S : Slicks) { S.Age += Dt; if ((S.Life -= Dt) <= 0) Dry.Add(S.Id); }
    for (uint16 Id : Dry) { const int32 J = Slicks.IndexOfByPredicate([Id](const FSlick& S) { return S.Id == Id; }); if (J >= 0) { Give(Slicks[J].C); Slicks.RemoveAt(J); } }
    for (int32 I = 0; I < Karts.Num(); ++I)
    {
        AKart& K = *Karts[I]; if (!Own(K) || K.Sim.Airborne()) continue;
        for (int32 J = Slicks.Num() - 1; J >= 0; --J)
        {
            const FSlick S = Slicks[J]; if ((I == S.Owner && S.Age < 1.2f) || FMath::Abs(K.Along - S.Along) > 4 || FVector::DistSquared2D(K.Sim.Pose.P, S.P) > FMath::Square(S.Kind == EItem::Hummus ? 1.28 : 1.2)) continue;
            Contact(K, S.Owner, S.Kind, S.Id, 0);
        }
    }
    for (const auto& S : Shots) Gone.Add(Key(S.Id, S.Part));
    for (uint32 Which : Gone)
    {
        auto Find = [&] { return Shots.IndexOfByPredicate([&](const FShot& S) { return Key(S.Id, S.Part) == Which; }); }; int32 J = Find(); if (J < 0 || !Fly(Shots[J], Dt)) continue;
        if ((J = Find()) >= 0) { if (Shots[J].Kind == EItem::Watermelon && !bEcho) { Mode->Effects->Bits(EBit::Melon, Shots[J].P, FVector::ZeroVector, 30, 3.5f); Mode->Sound(TEXT("Squash"), Shots[J].P, .8f); } Give(Shots[J].C); Shots.RemoveAt(J); }
    }
    Gone.Reset(); for (const auto& L : Lobs) Gone.Add(Key(L.Id, uint8(L.Target)));
    for (uint32 Which : Gone)
    {
        auto Find = [&] { return Lobs.IndexOfByPredicate([&](const FLob& L) { return Key(L.Id, uint8(L.Target)) == Which; }); }; int32 J = Find(); if (J < 0 || !Carry(Lobs[J], Dt)) continue;
        if ((J = Find()) >= 0) { Give(Lobs[J].C); Lobs.RemoveAt(J); }
    }
    if (bEcho) return;
    // What the player threw and nobody was hit by. Somebody else's game gets a moment to answer first.
    for (auto It = Mine.CreateIterator(); It; ++It)
    {
        if (Shots.ContainsByPredicate([&](const FShot& S) { return S.Id == It.Key(); }) || Lobs.ContainsByPredicate([&](const FLob& L) { return L.Id == It.Key(); }) || (It.Value() += Dt) < .5f) continue;
        It.RemoveCurrent(); Mode->Say(TEXT("פספסת!"), TEXT("Missed"), 1.1f, FLinearColor(.72f, .76f, .82f)); Mode->Audio->Flat(TEXT("Click"), .8f, .6f);
    }
    Draw(Dt); if (Food() && FApp::CanEverRender() && Mode->Player())
    {
        // One thing every few seconds, done by the player or to the player.
        static int32 At = 0; AKart& K = *Mode->Player(); const int32 Me = Index(K); static const int32 Do[] = {6, 106, 7, 8, 108, 109, 10, 105, 107, 9, 5}; Film(nullptr, K, FVector::ZeroVector);
        if (Clock > 7 + At * 2.9f && At < int32(UE_ARRAY_COUNT(Do)))
        {
            const int32 I = Do[At++]; K.Mercy = K.Sure = K.Shield = K.Ghost = K.Sim.SpinOut = K.Ride = K.Schug = K.Slowed = 0; if (I < 100) { K.Item = I; K.ItemRoll = 0; Use(K); } else { const int32 By = Me ? 0 : 1; Contact(K, By, EItem(I - 100), NewId(), 0); }
        }
    } if (Echo) { Echo->Step(Dt); Compare(Dt); }
    if (!bTold && !Karts.ContainsByPredicate([&](const TObjectPtr<AKart>& K) { return !K->bDone && K->Along < Mode->Course().Length - 30; })) Report();   // a game that drives itself is gone the moment the last one is home
}
void ABalagan::Draw(float Dt)
{
    const FCourse& C = Mode->Course(); const AKart* Me = Mode->Player(); const auto* Lens = UGameplayStatics::GetPlayerCameraManager(this, 0); const FVector Eye = Lens ? Lens->GetCameraLocation() / 100. : FVector::ZeroVector;   // a cooler too far off to see need not turn
    for (int32 I = 0; I < Boxes.Num(); ++I) if (auto& B = Boxes[I]; B.Back <= 0 && FVector::DistSquared(B.P, Eye) < 165. * 165.) { const float T = Clock * 1.7f + I; B.C->SetWorldLocationAndRotation((B.P + FVector(0, 0, .08 * FMath::Sin(T * 1.6f))) * 100., FRotator(8.f * FMath::Sin(T * 1.1f), FMath::Fmod(T * 57.f, 360.f), 6.f * FMath::Cos(T))); }
    for (auto& S : Slicks)
    {
        const float Size = FMath::Min(FMath::InterpEaseOut(.05f, 1.f, FMath::Min(S.Age / .5f, 1.f), 2.f), FMath::Max(S.Life * 2, .05f));
        const bool Pipe = S.Kind == EItem::Pipe;
        S.C->SetWorldScale3D((Pipe ? FVector(1.65, 1.65, .12) : S.Kind == EItem::Amba ? FVector(2.5, 2.15, .09) : FVector::OneVector) * Size);
        if (Pipe && FVector::DistSquared(Eye, S.P) < 85. * 85. && FMath::FRand() < Dt * 30)
        {
            Mode->Effects->Bits(EBit::Water, S.P, FVector(0, 0, 4.8), 4, 1.5f, 1.f, float(S.P.Z));
            Mode->Effects->Puff(S.P + FVector(0, 0, .28), FVector(0, 0, 3.2), .28f, .55f, FLinearColor(.15f,.69f,1.f), .65f);
        }
    }
    for (auto& S : Shots)
    {
        const FSpot X = C.At(S.Along); const bool Melon = S.Kind == EItem::Watermelon; const FQuat Way = X.Dir.ToOrientationQuat();
        S.C->SetWorldLocationAndRotation(S.P * 100., Melon ? Way * FQuat(FVector(0, 1, 0), S.Age * S.Speed / .42f) : Way * FQuat(S.Kind == EItem::Kafkaf ? FVector(0, 1, 0) : FVector(.3, 1, .1).GetSafeNormal(), S.Age * 14.f)); S.C->SetWorldScale3D(FVector(S.Kind == EItem::Kafkaf ? 4.4 : S.Kind == EItem::Falafel ? 1.7 : Melon ? 1. : 1.35));
        if (S.Kind == EItem::Bourekas)
        {
            S.C->SetWorldRotation(Way * FQuat(FVector::UpVector, S.Age * 12.f));
            S.C->SetWorldScale3D(FVector(2.8, 2.1, .85));
            if (FMath::FRand() < Dt * 25) Mode->Effects->Bits(EBit::Crumb, S.P, X.Dir * S.Speed * .3, 2, .8f);
        }
        if (S.Kind == EItem::Falafel && int32(S.Age * 30) % 2 == 0) Mode->Effects->Bits(EBit::Crumb, S.P, X.Dir * S.Speed * .4, 1, .6f, .5f);
        if (Melon && FMath::FRand() < Dt * 14) Mode->Effects->Puff(S.P - FVector(0, 0, .35), X.Dir * S.Speed * .2, .20f, .6f, FLinearColor(.72f, .64f, .52f), .18f);
    }
    for (auto& L : Lobs)
    {
        const AKart& T = *All()[L.Target]; const float U = FMath::Clamp(L.Age / L.Time, 0.f, 1.f); const bool Jar = L.Kind == EItem::Schug; const FVector To = T.Sim.Pose.P + FVector(0, 0, .55); const float High = Jar ? 1.6f + L.Time * 1.4f : 3.4f;
        const FVector P = FMath::Lerp(L.From + All()[L.Owner]->Sim.V * L.Age * (1 - U), To, U) + FVector(0, 0, High * 4 * U * (1 - U)); L.C->SetWorldLocationAndRotation(P * 100., Jar ? FQuat(FVector(.4, 1, .2).GetSafeNormal(), L.Age * 9.f) : FRotator(35 * FMath::Sin(L.Age * 9), L.Age * 260, 40 * FMath::Cos(L.Age * 7)).Quaternion()); L.C->SetWorldScale3D(FVector(Jar ? 1.5 : L.Kind == EItem::Kafkaf ? 4.4 : 1.9));
        if (L.Kind == EItem::Taxi || L.Kind == EItem::Pigeons)
        {
            const bool Bird = L.Kind == EItem::Pigeons;
            L.C->SetWorldScale3D(Bird ? FVector(.25, .61, .14) : FVector(.05));
            if (FMath::FRand() < Dt * 24) Mode->Effects->Puff(P, FVector(0,0,.25), Bird ? .16f : .30f, .32f,
                Bird ? FLinearColor(.65f,.73f,.85f) : FLinearColor(1.f,.68f,.06f), .65f);
        }
        if (L.Kind == EItem::Hookah || L.Kind == EItem::Arak)
        {
            const bool Fog = L.Kind == EItem::Hookah;
            L.C->SetWorldScale3D(FVector(Fog ? .14 : .09, Fog ? .14 : .09, Fog ? .14 : .28));
            if (FMath::FRand() < Dt * 24) Mode->Effects->Puff(P, FVector(0,0,.6), Fog ? .52f : .15f, .6f,
                Fog ? FLinearColor(.6f,.48f,.8f) : FLinearColor(.2f,.9f,1.f), .54f);
        }
        if (Jar && FMath::FRand() < Dt * 22) Mode->Effects->Bits(EBit::Schug, P, FVector::ZeroVector, 1, .7f, .7f);
    }
    // Only what is near the player is drawn, always the same number of pieces.
    TArray<FTransform> X, G; X.Init(Nowhere, MaxLoose); G.Init(Nowhere, MaxGolden); int32 Nx = 0, Ng = 0; const float Here = Me ? Me->Along : 0;
    for (int32 I = 0; I < Field.Beans.Num(); ++I)
    {
        const auto& B = Field.Beans[I]; const float D = B.Along - Here; if (D < -14 || D > 190 || B.Back > .25f || Quiet(C, B.Along)) continue; int32& N = B.bGold ? Ng : Nx; if (N >= (B.bGold ? MaxGolden : MaxLoose)) continue;
        // They wobble along the row like a wave, and pop back up when they return.
        const float T = Clock * 3.2f - B.Along * .45f, Size = (B.bGold ? .46f : .34f) * FMath::Clamp(1 - B.Back * 4, 0.f, 1.f) * FMath::Clamp((190 - D) / 25, .01f, 1.f); (B.bGold ? G : X)[N++] = FTransform(FRotator(14 * FMath::Sin(T), Clock * 95 + I * 40, 10 * FMath::Cos(T * .8f)), (B.P + FVector(0, 0, .07 * FMath::Sin(T))) * 100., FVector(Size));
        if (B.bGold && B.Back <= 0 && FMath::Abs(D) < 60 && FMath::FRand() < Dt * 5) Mode->Effects->Bits(EBit::Spark, B.P, FVector(0, 0, .6), 1, 1.f, .7f);
    }
    Loose->BatchUpdateInstancesTransforms(0, X, true, true, true); Golden->BatchUpdateInstancesTransforms(0, G, true, true, true);
    for (const auto& S : Field.Showers) if (FMath::Abs(S.Along - Here) < 60 && FMath::FRand() < Dt * 40) { const FSpot Y = C.At(S.Along); Mode->Effects->Bits(EBit::Water, Y.P + Y.Right * (S.Side + FMath::FRandRange(-.4f, .4f)) + Y.Dir * FMath::FRandRange(-.4f, .4f) + FVector(0, 0, .12), FVector::ZeroVector, 1, 1.3f, .6f, float(Y.P.Z)); }
    // The krembo sits on the driver's head like a very large hat.
    for (int32 I = 0; I < Mode->Karts.Num(); ++I)
    {
        while (Bubbles.Num() <= I) { Bubbles.Add(Part(Meshes[int32(EItem::Krembo)])); Bubbles.Last()->SetVisibility(false); }
        AKart& K = *Mode->Karts[I]; auto* B = Bubbles[I].Get(); B->SetVisibility(K.Shield > 0 && !K.bHeadless);
        if (K.Shield > 0) { const bool Blink = K.Shield < 2 && FMath::Fmod(K.Shield, .3f) < .15f; const float Big = Blink ? .74f : .92f; B->SetWorldLocationAndRotation(K.Crown() + K.GetActorUpVector() * (30.f * Big - 9.f), K.GetActorQuat() * FRotator(4 * FMath::Sin(Clock * 6), 0, 5 * FMath::Cos(Clock * 7)).Quaternion()); B->SetWorldScale3D(FVector(Big)); }
    }
}

void ABalagan::Film(const TCHAR* What, const AKart& K, FVector From)
{
    static TMap<FString, int32> Had; static TWeakObjectPtr<ACameraActor> Cam; static FString Now; static float Since = 0; static int32 Shot = 0; static const float At[] = {.12f, .55f, 1.2f, 2.f};
    if (!What)
    {
        if (Now.IsEmpty()) return; Since += GetWorld()->GetDeltaSeconds(); if (Shot >= int32(UE_ARRAY_COUNT(At))) { Now.Empty(); return; }
        if (Since >= At[Shot]) { FString Folder; FParse::Value(FCommandLine::Get(), TEXT("RaceOut="), Folder); FScreenshotRequest::RequestScreenshot(Folder / FString::Printf(TEXT("%s_%d.png"), *Now, Shot++), false, false); } return;
    }
    const AKart* Me = Mode->Player(); if (bEcho || !FApp::CanEverRender() || !Now.IsEmpty() || !Me || &K != Me || Clock < 6 || Had.FindRef(What) >= 1 || FVector::Dist(Me->Sim.Pose.P, K.Sim.Pose.P) > 45) return;
    Now = FString::Printf(TEXT("%s%d"), What, ++Had.FindOrAdd(What)); Since = 0; Shot = 0; if (!Cam.IsValid()) { Cam = GetWorld()->SpawnActor<ACameraActor>(); Cam->GetCameraComponent()->SetFieldOfView(58); Cam->GetCameraComponent()->bConstrainAspectRatio = false; }
    Cam->AttachToActor(const_cast<AKart*>(&K), FAttachmentTransformRules::SnapToTargetIncludingScale); Cam->SetActorRelativeLocation(From); Cam->SetActorRelativeRotation((FVector(From.X < 0 ? 60 : 0, 0, 62) - From).Rotation()); UGameplayStatics::GetPlayerController(this, 0)->SetViewTarget(Cam.Get());
}

// ---- Reading how it went ----

void ABalagan::Compare(float Dt)
{
    // Anything that differs between the two for longer than a message can take is a fault.
    TSet<uint32> A, B; for (const auto& S : Slicks) A.Add(Key(S.Id, 0)); for (const auto& S : Echo->Slicks) B.Add(Key(S.Id, 0)); for (const auto& S : Shots) A.Add(Key(S.Id, S.Part)); for (const auto& S : Echo->Shots) B.Add(Key(S.Id, S.Part)); for (const auto& L : Lobs) A.Add(Key(L.Id, uint8(L.Target))); for (const auto& L : Echo->Lobs) B.Add(Key(L.Id, uint8(L.Target)));
    TSet<uint32> Bad; auto Check = [&](uint32 K, bool bBad, float For, const TCHAR* What) { if (!bBad) return; Bad.Add(K); float& T = Odd.FindOrAdd(K); const float Was = T; T += Dt; if (Was <= For && T > For) { ++Echo->Wrong; UE_LOG(LogTemp, Warning, TEXT("RACE_ECHO_ODD %s %08x at %.1f"), What, K, Clock); } };
    for (uint32 K : A.Difference(B)) Check(K, true, .6f, TEXT("missing there")); for (uint32 K : B.Difference(A)) Check(K, true, 1.4f, *(TEXT("still there, ") + FString(ItemText([&] { for (const auto& S : Echo->Shots) if (Key(S.Id, S.Part) == K) return int32(S.Kind); for (const auto& S : Echo->Slicks) if (Key(S.Id, 0) == K) return int32(S.Kind); return int32(EItem::Schug); }()).Name)));
    for (int32 I = 0; I < Boxes.Num(); ++I) { Check(0xB0000000u + I, (Boxes[I].Back > 0) != (Echo->Boxes[I].Back > 0), .4f, TEXT("cooler")); if (Boxes[I].Back > 0 && Echo->Boxes[I].Back > 0) Echo->FarTime = FMath::Max(Echo->FarTime, FMath::Abs(Boxes[I].Back - Echo->Boxes[I].Back) * (Boxes[I].Back < 3 ? 1 : 0)); }
    for (int32 I = 0; I < Field.Beans.Num(); ++I) Check(0xC0000000u + I, (Field.Beans[I].Back > 0) != (Echo->Field.Beans[I].Back > 0), .8f, TEXT("chickpea"));
    // The counts are compared once they have stood still for as long as a message takes: under a spill of chickpeas the next hit lands before the last is heard of.
    for (int32 I = 0; I < Mode->Karts.Num(); ++I) { const AKart& K = *Mode->Karts[I]; const AKart& D = *Echo->Doubles[I]; int32 N = 0; auto& H = Hands[I]; const int32 Sum = K.Beans + K.Taken * 16 + K.Landed * 4096; H.Ate = H.Had == Sum ? H.Ate + Dt : 0; H.Had = Sum; const bool Still = H.Ate > .3f; for (bool b : {Still && K.Beans != D.Beans, FMath::Abs(K.Slowed - D.Slowed) > .1f, FMath::Abs(K.Ride - D.Ride) > .1f, FMath::Abs(K.Dirty - D.Dirty) > .35f, FMath::Abs(K.Skate - D.Skate) > .1f, FMath::Abs(K.Schug - D.Schug) > .15f, Still && K.Taken != D.Taken, Still && K.Landed != D.Landed}) Check(0xD0000000u + I * 16 + N++, b, .8f, TEXT("kart")); }
    for (int32 I = 0; I < Hands.Num(); ++I)
    {
        const auto& Local = Hands[I]; const auto& Remote = Echo->Hands[I];
        const bool Different = FMath::Abs(Local.Crunch - Remote.Crunch) > .1f ||
            FMath::Abs(Local.Drag - Remote.Drag) > .1f || FMath::Abs(Local.Clamp - Remote.Clamp) > .1f ||
            FMath::Abs(Local.Flock - Remote.Flock) > .1f;
        Check(0xE0000000u + I, Different, .8f, TEXT("bonus timers"));
    }
    for (const auto& S : Shots) if (S.Target < 0) for (const auto& O : Echo->Shots) if (O.Id == S.Id && O.Part == S.Part) Echo->FarShot = FMath::Max(Echo->FarShot, float(FVector::Dist(S.P, O.P)));
    for (auto It = Odd.CreateIterator(); It; ++It) if (!Bad.Contains(It.Key())) It.RemoveCurrent();
}
void ABalagan::Report()
{
    bTold = true; for (int32 I = 0; I < int32(EItem::Count); ++I) UE_LOG(LogTemp, Display, TEXT("RACE_ITEM %-14s uses=%d hits=%d popped=%d shrugged=%d"), ItemText(I).Name, Tally[I].Uses, Tally[I].Hits, Tally[I].Popped, Tally[I].Shrugged);
    if (Echo)
    {
        if (Mode->Course().Id == TEXT("jerusalem"))
            UE_LOG(LogTemp, Display, TEXT("RACE_QUIET steps=%d events=%d"), QuietSteps, QuietEvents);
        for (int32 I = int32(EItem::Hookah); I < int32(EItem::Count); ++I)
        {
            const auto& A = Tally[I]; const auto& B = Echo->Tally[I];
            if (A.Uses != B.Uses || A.Hits != B.Hits || A.Popped != B.Popped || A.Shrugged != B.Shrugged)
            {
                UE_LOG(LogTemp, Warning, TEXT("RACE_ECHO_ODD %s event counts"), ItemText(I).Name);
                ++Echo->Wrong;
            }
        }
    }
    FString Taken; for (const auto& K : Mode->Karts) Taken += FString::Printf(TEXT(" %s=%d"), Racers()[K->Racer].Id, K->Taken);
    UE_LOG(LogTemp, Display, TEXT("RACE_FIELD coolers=%d full_hands=%d chickpeas=%d turbos=%d showers=%d messages=%d busiest_second=%d hits taken:%s"), Opened, Kept, Eaten, Turbos, Washed, Sent, SentPeak, *Taken);
    if (Echo) UE_LOG(LogTemp, Display, TEXT("RACE_ECHO %s heard=%d of %d wrong=%d shots_apart=%.2fm coolers_apart=%.3fs"), Echo->Wrong ? TEXT("FAILED") : TEXT("OK"), Echo->Heards, Sent, Echo->Wrong, Echo->FarShot, Echo->FarTime);
}
