#include "Kart.h"
#include "Components/PoseableMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"

namespace Race
{
    TArrayView<const FRacer> Racers()
    {
        static const FRacer All[] = {
            {TEXT("Savta"), TEXT("Savta Shosh"), TEXT("סבתא שוש"), TEXT("Did you eat? Eat my dust."), FLinearColor(.02f,.36f,.40f), FLinearColor(1.f,.32f,.04f), 1.00f, 1.52f},
            {TEXT("Shuki"), TEXT("Shuki the Lifeguard"), TEXT("שוקי המציל"), TEXT("You in the kart! Move left! LEFT!"), FLinearColor(.72f,.03f,.02f), FLinearColor(.95f,.95f,.9f), .985f, 1.78f},
            {TEXT("Avi"), TEXT("Avi Style"), TEXT("אבי סטייל"), TEXT("Smooth hair. Smoother corners."), FLinearColor(.20f,.03f,.42f), FLinearColor(1.f,.70f,.10f), .99f, 1.80f},
            {TEXT("Motti"), TEXT("Motti Falafel"), TEXT("מוטי פלאפל"), TEXT("Everything goes in the pita."), FLinearColor(.12f,.34f,.05f), FLinearColor(.93f,.80f,.45f), .96f, 1.80f},
            {TEXT("Gila"), TEXT("Gila Matkot"), TEXT("גילה מטקות"), TEXT("Tak. Tak. Tak. You lose."), FLinearColor(.90f,.04f,.30f), FLinearColor(.85f,1.f,.05f), 1.01f, 1.68f},
            {TEXT("Dudu"), TEXT("Dudu Exit"), TEXT("דודו אקזיט"), TEXT("We are pre-revenue and post-corner."), FLinearColor(.45f,.47f,.50f), FLinearColor(0.f,.62f,.58f), .975f, 1.76f},
            {TEXT("Noga"), TEXT("Noga Waves"), TEXT("נוגה גלים"), TEXT("Chill. I already won."), FLinearColor(.95f,.42f,.02f), FLinearColor(.02f,.18f,.55f), 1.005f, 1.70f},
            {TEXT("Kobi"), TEXT("Kobi Express"), TEXT("קובי אקספרס"), TEXT("Two minutes, I'm downstairs!"), FLinearColor(.38f,.74f,.02f), FLinearColor(1.f,.30f,.02f), .995f, 1.75f},
            {TEXT("Simcha"), TEXT("Simcha Na Nach"), TEXT("שמחה נ נח"), TEXT("It is a great mitzvah to pass you."), FLinearColor(.90f,.90f,.86f), FLinearColor(.02f,.16f,.75f), .99f, 1.75f}};
        return All;
    }
}
static UStaticMesh* Mesh(const TCHAR* Name) { return LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Race/Kart/%s.%s"), Name, Name), nullptr, LOAD_NoWarn | LOAD_Quiet); }

AKart::AKart()
{
    PrimaryActorTick.bCanEverTick = false;
    Base = CreateDefaultSubobject<USceneComponent>(TEXT("Base")); RootComponent = Base; Base->SetMobility(EComponentMobility::Movable);
    auto Make = [&](const TCHAR* N) {
        auto* C = CreateDefaultSubobject<UStaticMeshComponent>(N); C->SetupAttachment(Base); C->SetMobility(EComponentMobility::Movable);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision); C->SetGenerateOverlapEvents(false); C->SetCanEverAffectNavigation(false); C->SetReceivesDecals(false); return C; };
    Body = Make(TEXT("Body")); Bumper = Make(TEXT("Bumper")); Topper = Make(TEXT("Topper")); Helm = Make(TEXT("Helm")); Gunk = Make(TEXT("Gunk")); Gunk->SetVisibility(false); Scoot = Make(TEXT("Scoot")); Scoot->SetVisibility(false); Fine = Make(TEXT("Fine")); Fine->SetVisibility(false);
    for (int32 I = 0; I < 4; ++I) Tire[I] = Make(*FString::Printf(TEXT("Tire%d"), I));
    Driver = CreateDefaultSubobject<UPoseableMeshComponent>(TEXT("Driver")); Driver->SetupAttachment(Base);
    Driver->SetCollisionEnabled(ECollisionEnabled::NoCollision);
}
FTransform AKart::Ref(FName Bone) const { return FTransform(CastChecked<USkeletalMesh>(Driver->GetSkinnedAsset())->GetComposedRefPoseMatrix(Bone)); }

// Fixed points of the chassis in centimetres from the ground under the centre of mass.
static const FVector HelmAt(27., -1., 57.), SeatAt(-15., -1., 29.);
static constexpr float HelmTilt = -38.f;

void AKart::Dress(int32 Index, int32 InNumber)
{
    Racer = Index; Number = InNumber; const auto& R = Race::Racers()[Index]; Skill = R.Skill;
    auto Put = [](UStaticMeshComponent* C, UStaticMesh* M, FVector P, FRotator Q = FRotator::ZeroRotator) { C->SetStaticMesh(M); C->SetVisibility(M != nullptr); C->SetRelativeLocationAndRotation(P, Q); };
    Put(Body, Mesh(TEXT("KartBody")), FVector::ZeroVector); Put(Bumper, Mesh(TEXT("KartBumper")), FVector::ZeroVector);
    Put(Topper, Mesh(*FString::Printf(TEXT("Topper_%s"), R.Id)), FVector(-66, 0, 50)); Put(Helm, Mesh(TEXT("KartHelm")), HelmAt, FRotator(HelmTilt, 0, 0));
    UStaticMesh* Cube = nullptr;
    if (!Body->GetStaticMesh())
    {
        Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
        Put(Body, Cube, FVector(0, 0, 18)); Body->SetRelativeScale3D(FVector(1.7, .9, .2));
    }
    Gunk->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Race/Items/Item_Hummus.Item_Hummus"), nullptr, LOAD_NoWarn | LOAD_Quiet));
    Scoot->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Race/Items/Item_Scooter.Item_Scooter"), nullptr, LOAD_NoWarn | LOAD_Quiet)); Fine->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Race/Items/Item_Ticket.Item_Ticket"), nullptr, LOAD_NoWarn | LOAD_Quiet));
    Paints.Reset();
    for (int32 I = 0; I < 4; ++I) Tire[I]->SetStaticMesh(Mesh(I < 2 ? TEXT("KartTireF") : TEXT("KartTireR")));
    for (UStaticMeshComponent* C : {Body.Get(), Bumper.Get(), Helm.Get(), Tire[0].Get(), Tire[1].Get(), Tire[2].Get(), Tire[3].Get()})
        for (int32 K = 0; K < C->GetNumMaterials(); ++K)
            if (auto* M = C->CreateDynamicMaterialInstance(K)) { M->SetVectorParameterValue(TEXT("Paint"), R.Paint); M->SetVectorParameterValue(TEXT("Trim"), R.Trim); M->SetScalarParameterValue(TEXT("Number"), Number); Paints.Add(M); }
    for (int32 I = 0; I < 4; ++I)
    {
        UStaticMesh* T = Mesh(I < 2 ? TEXT("KartTireF") : TEXT("KartTireR"));
        const float Rad = I < 2 ? Sim.T.RadiusF : Sim.T.RadiusR;
        Tire[I]->SetStaticMesh(T ? T : LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cylinder.Cylinder")));
        if (!T) Tire[I]->SetRelativeScale3D(FVector(Rad * 2, Rad * 2, .16));
    }
    if (auto* S = LoadObject<USkeletalMesh>(nullptr, *FString::Printf(TEXT("/Game/Race/Cast/%s/SK_%s.SK_%s"), R.Id, R.Id, R.Id), nullptr, LOAD_NoWarn | LOAD_Quiet))
    {
        Driver->SetSkinnedAssetAndUpdate(S, true); Driver->SetVisibility(true); Tall = float(S->GetImportedBounds().GetBox().Max.Z - Ref(TEXT("head")).GetLocation().Z); Seat();
    }
    else Driver->SetVisibility(false);
}
void AKart::Seat()
{
    // Everyone sits at the same hip height. Short racers sit slightly forward so that they reach the pedals.
    const FQuat Yaw = FRotator(0, -90, 0).Quaternion();
    Hip = Ref(TEXT("pelvis")).GetLocation();
    Driver->SetRelativeLocationAndRotation(SeatAt - Yaw.RotateVector(Hip), Yaw);
    // Recline the torso as one piece around the hips.
    const FQuat Recline = FQuat(FVector(1, 0, 0), FMath::DegreesToRadians(-17.));   // component space: +Y is forward
    const auto& Rig = Driver->GetSkinnedAsset()->GetRefSkeleton(); const int32 Spine = Rig.FindBoneIndex(TEXT("spine_01"));
    const FVector Pivot = Ref(TEXT("spine_01")).GetLocation();
    for (int32 I = 0; I < Rig.GetNum(); ++I)
    {
        if (Spine == INDEX_NONE || (I != Spine && !Rig.BoneIsChildOf(I, Spine))) continue;
        FTransform X = Ref(Rig.GetBoneName(I)); const bool HeadPart = Rig.FindBoneIndex(TEXT("neck_01")) == I || Rig.BoneIsChildOf(I, Rig.FindBoneIndex(TEXT("neck_01")));
        X.SetLocation(Pivot + Recline.RotateVector(X.GetLocation() - Pivot));
        X.SetRotation(((HeadPart ? FQuat(FVector(1, 0, 0), FMath::DegreesToRadians(-3.)) : Recline) * X.GetRotation()).GetNormalized());
        Driver->SetBoneTransformByName(Rig.GetBoneName(I), X, EBoneSpaces::ComponentSpace);
    }
    for (int32 Sign : {1, -1})
    {
        auto L = [Sign](const TCHAR* N) { return FName(*(FString(N) + (Sign > 0 ? TEXT("_l") : TEXT("_r")))); };
        auto Turn = [&](const TCHAR* A, const TCHAR* B, FVector At, FVector Dir) {
            FTransform X = Ref(L(A)); const FVector Seg = Ref(L(B)).GetLocation() - X.GetLocation();
            const FQuat Q = FQuat::FindBetweenNormals(Seg.GetSafeNormal(), Dir.GetSafeNormal());
            X.SetRotation((Q * X.GetRotation()).GetNormalized()); X.SetLocation(At); Driver->SetBoneTransformByName(L(A), X, EBoneSpaces::ComponentSpace); return At + Q.RotateVector(Seg); };
        // Two-link solve from the hip to the pedal: knees rise and splay around the tank.
        const FVector Thigh = Ref(L(TEXT("thigh"))).GetLocation();
        const double A = (Ref(L(TEXT("calf"))).GetLocation() - Thigh).Size(), B = (Ref(L(TEXT("foot"))).GetLocation() - Ref(L(TEXT("calf"))).GetLocation()).Size();
        const double Stretch = FMath::Min(84., SeatAt.X + (A + B) * .93);                    // short legs, closer pedals
        const FVector Pedal = Hip + Yaw.UnrotateVector(FVector(Stretch, SeatAt.Y - Sign * 15., 15.) - SeatAt);
        const FVector To = (Pedal - Thigh).GetSafeNormal(); const double D = FMath::Clamp((Pedal - Thigh).Size(), FMath::Abs(A - B) + 1., A + B - .5);
        const double Al = (A * A - B * B + D * D) / (2 * D);
        const FVector Bend = FVector::VectorPlaneProject(FVector(Sign * .42, .1, 1), To).GetSafeNormal();
        const FVector Knee = Turn(TEXT("thigh"), TEXT("calf"), Thigh, To * Al + Bend * FMath::Sqrt(FMath::Max(A * A - Al * Al, 0.)));
        const FVector Ankle = Turn(TEXT("calf"), TEXT("foot"), Knee, Thigh + To * D - Knee);
        Turn(TEXT("foot"), TEXT("ball"), Ankle, FVector(Sign * .12, .72, .52));
    }
    LastHelm = 99; Steer(0);
}
void AKart::Steer(float Angle)
{
    Helm->SetRelativeRotation(FQuat(FRotator(HelmTilt, 0, 0)) * FQuat(FVector(1, 0, 0), Angle));
    if (!Driver->IsVisible() || (FMath::Abs(Angle - LastHelm) < .012f && !Face && !bRub)) return;
    LastHelm = Angle;
    const FQuat Yaw = FRotator(0, -90, 0).Quaternion(); const FQuat Column = FRotator(HelmTilt, 0, 0).Quaternion();
    const FQuat Recline(FVector(1, 0, 0), FMath::DegreesToRadians(-17.)); const FVector Pivot = Ref(TEXT("spine_01")).GetLocation();
    for (int32 Sign : {1, -1})
    {
        auto L = [Sign](const TCHAR* N) { return FName(*(FString(N) + (Sign > 0 ? TEXT("_l") : TEXT("_r")))); };
        auto Leaned = [&](FName N) { FTransform X = Ref(N); X.SetLocation(Pivot + Recline.RotateVector(X.GetLocation() - Pivot)); X.SetRotation(Recline * X.GetRotation()); return X; };
        const double Grip = FMath::DegreesToRadians(90. - 8.) * -Sign + Angle;   // left hand on the left of the rim
        const FVector Rim = HelmAt + Column.RotateVector(FVector(-1.5, FMath::Sin(Grip) * 14.5, FMath::Cos(Grip) * 14.5));
        const FVector Hub = Hip + Yaw.UnrotateVector(Rim - SeatAt);
        const FTransform Sh = Leaned(L(TEXT("upperarm"))), El = Leaned(L(TEXT("lowerarm"))), Ha = Leaned(L(TEXT("hand"))), Mi = Leaned(L(TEXT("middle_01")));
        const FVector S = Sh.GetLocation(); const double Palm = (Mi.GetLocation() - Ha.GetLocation()).Size() * .85;
        // Wrist sits behind the rim, in line with the forearm.
        const FVector Back = Yaw.UnrotateVector(Column.RotateVector(FVector(-1, -Sign * .10, -.12))).GetSafeNormal();
        FVector Wrist = Hub + Back * Palm;
        if (Face == 1) Wrist = Sh.GetLocation() + FVector(Sign * (20 + 5 * FMath::Sin(Beat * 9 + Sign)), 8, 46 + 5 * FMath::Sin(Beat * 9));   // both fists in the air
        // Schug in the eyes: one hand off the wheel, rubbing. It makes nothing better.
        const bool Rub = bRub && Sign > 0; const FVector Up1 = FVector(-.42, -.22, .88).GetSafeNormal();
        if (Rub) Wrist = Leaned(TEXT("head")).GetLocation() + FVector(3.5 + 3.5 * FMath::Sin(Beat * 17), FMath::Min(Tall * .55f, 17.f), Tall * .50 + 1.5 * FMath::Cos(Beat * 17)) - Up1 * Palm;
        const double A = (El.GetLocation() - S).Size(), B = (Ha.GetLocation() - El.GetLocation()).Size();
        const FVector To = (Wrist - S).GetSafeNormal(); const double D = FMath::Clamp((Wrist - S).Size(), FMath::Abs(A - B) + 1., A + B - .3), Al = (A * A - B * B + D * D) / (2 * D);
        const FVector Bend = FVector::VectorPlaneProject(FVector(Sign * .85, -.15, -1), To).GetSafeNormal();
        auto Aim = [&](FName N, const FTransform& X, const FVector& Next, const FVector& At, const FVector& Dir) {
            const FQuat Q = FQuat::FindBetweenNormals((Next - X.GetLocation()).GetSafeNormal(), Dir.GetSafeNormal());
            FTransform Y = X; Y.SetLocation(At); Y.SetRotation((Q * X.GetRotation()).GetNormalized()); Driver->SetBoneTransformByName(N, Y, EBoneSpaces::ComponentSpace); return Q; };
        const FVector E = S + To * Al + Bend * FMath::Sqrt(FMath::Max(A * A - Al * Al, 0.));
        Aim(L(TEXT("upperarm")), Sh, El.GetLocation(), S, E - S);
        const FVector W = E + (S + To * D - E).GetSafeNormal() * B;
        Aim(L(TEXT("lowerarm")), El, Ha.GetLocation(), E, W - E);
        // Palm: fingers forward over the rim, thumb up.
        const FVector F0 = (Mi.GetLocation() - Ha.GetLocation()).GetSafeNormal(), W0 = (Leaned(L(TEXT("index_01"))).GetLocation() - Leaned(L(TEXT("pinky_01"))).GetLocation()).GetSafeNormal();
        const FVector F1 = Rub ? Up1 : Face == 1 ? FVector(Sign * .15, .1, 1).GetSafeNormal() : FVector(-Back), W1 = Rub ? FVector(.9, 0, .43) : Face == 1 ? FVector(-Sign * .3, .9, -.1) : Yaw.UnrotateVector(Column.RotateVector(FVector(0, FMath::Sin(Grip + Sign * 1.45), FMath::Cos(Grip + Sign * 1.45))));
        const FQuat H = FRotationMatrix::MakeFromXY(F1, W1).ToQuat() * FRotationMatrix::MakeFromXY(F0, W0).ToQuat().Inverse();
        FTransform Y = Ha; Y.SetLocation(W); Y.SetRotation((H * Ha.GetRotation()).GetNormalized()); Driver->SetBoneTransformByName(L(TEXT("hand")), Y, EBoneSpaces::ComponentSpace);
        const FVector Across = W1.GetSafeNormal();
        for (const TCHAR* Digit : {TEXT("index"), TEXT("middle"), TEXT("ring"), TEXT("pinky"), TEXT("thumb")})
        {
            const bool Thumb = FCString::Strcmp(Digit, TEXT("thumb")) == 0;
            FQuat T = H; FVector P = W, Prior = Ha.GetLocation();
            for (int32 I = 0; I < 3; ++I)
            {
                const FName N = L(*FString::Printf(TEXT("%s_0%d"), Digit, I + 1)); if (Driver->GetBoneIndex(N) == INDEX_NONE) break;
                const FTransform J = Leaned(N); P += T.RotateVector(J.GetLocation() - Prior); Prior = J.GetLocation();
                T = FQuat(Across, FMath::DegreesToRadians((Thumb ? 10. : 34. + 33. * I) * Sign)) * H;
                FTransform Z = J; Z.SetLocation(P); Z.SetRotation((T * J.GetRotation()).GetNormalized()); Driver->SetBoneTransformByName(N, Z, EBoneSpaces::ComponentSpace);
            }
        }
    }
    if (const FName Neck(TEXT("neck_01")); Driver->GetBoneIndex(Neck) != INDEX_NONE)
    {
        // Chin up for a win, chin on the chest after a bad day.
        const auto& Rig = Driver->GetSkinnedAsset()->GetRefSkeleton(); const int32 Nk = Rig.FindBoneIndex(Neck); const FQuat Nod(FVector(1, 0, 0), FMath::DegreesToRadians(Face == 1 ? -14. : Face == 2 ? 27. : bRub ? 13. + 7. * FMath::Sin(Beat * 11) : 0.));
        const FVector At = Pivot + Recline.RotateVector(Ref(Neck).GetLocation() - Pivot);
        for (int32 I = 0; I < Rig.GetNum(); ++I) if (I == Nk || Rig.BoneIsChildOf(I, Nk))
        {
            FTransform X = Ref(Rig.GetBoneName(I)); const FVector P = Pivot + Recline.RotateVector(X.GetLocation() - Pivot); X.SetLocation(At + Nod.RotateVector(P - At));
            X.SetRotation((Nod * FQuat(FVector(1, 0, 0), FMath::DegreesToRadians(-3.)) * X.GetRotation()).GetNormalized()); Driver->SetBoneTransformByName(Rig.GetBoneName(I), X, EBoneSpaces::ComponentSpace);
        }
    }
    Driver->RefreshBoneTransforms();
}
FVector AKart::Crown() const { return Driver->GetBoneLocationByName(TEXT("head"), EBoneSpaces::WorldSpace) + GetActorUpVector() * (Tall - 5.); }
FVector AKart::Mouth() const { return (Crown() - GetActorUpVector() * FMath::Min(Tall * .62f, 19.f) + GetActorForwardVector() * 13.) / 100.; }
void AKart::Behead(bool b) { if (b == bHeadless || !Driver->GetSkinnedAsset()) return; bHeadless = b; for (const TCHAR* N : {TEXT("neck_01"), TEXT("head")}) if (b) Driver->HideBoneByName(N, PBO_None); else Driver->UnHideBoneByName(N); }
FVector AKart::Eye() const { return GetActorTransform().TransformPosition(FVector(-34, -4, 92)); }
void AKart::Show(float Alpha, float Dt)
{
    const FVector P = FMath::Lerp(Sim.Last.P, Sim.Pose.P, Alpha); const FQuat Q = FQuat::Slerp(Sim.Last.Q, Sim.Pose.Q, Alpha);
    SetActorLocationAndRotation((P - Q.GetUpVector() * Sim.T.Centre) * 100., Q);
    for (int32 I = 0; I < 4; ++I)
    {
        const auto& W = Sim.Wheel[I]; const FVector M = Sim.Mount(I) + FVector(0, 0, Sim.T.Centre + W.Drop);
        // The mesh axle lies along Y with the rim facing out on the right side.
        const FQuat Out = I & 1 ? FQuat::Identity : FQuat(FVector::UpVector, PI);
        const float Roll = float(I & 1 ? W.Angle : -W.Angle);
        Tire[I]->SetRelativeLocation(M * 100.);
        FQuat Spin = FQuat(FVector::UpVector, W.Steer) * Out * FQuat(FVector(0, 1, 0), Roll);
        if (Tire[I]->GetStaticMesh() && Tire[I]->GetStaticMesh()->GetName() == TEXT("Cylinder")) Spin = Spin * FQuat(FVector(1, 0, 0), HALF_PI);
        Tire[I]->SetRelativeRotation(Spin);
    }
    // Flattened by a slipper, and springing back.
    Beat += Dt; Squash = FMath::Max(0.f, Squash - Dt * .9f); const float Sq = Squash > .55f ? 1.f : FMath::Square(Squash / .55f) * FMath::Cos((1 - Squash / .55f) * 14.f); SetActorScale3D(FVector(1 + .22f * Sq, 1 + .28f * Sq, 1 - .60f * Sq));
    Dirty = FMath::Max(0.f, Dirty - Dt); Gunk->SetVisibility(Dirty > 0 && !bHeadless && Gunk->GetStaticMesh());
    if (Dirty > 0) { Gunk->SetWorldLocationAndRotation(Crown(), Q * FQuat(FVector::UpVector, Racer * 1.3f)); Gunk->SetWorldScale3D(FVector(.17f * FMath::Min(1.f, Dirty))); }
    if (const bool b = Schug > .25f && !bDone; b != bRub) { bRub = b; LastHelm = 99; }
    // The parking ticket flaps on the steering wheel until it is paid.
    Fine->SetVisibility(Slowed > 0 && Fine->GetStaticMesh()); if (Slowed > 0) Fine->SetRelativeLocationAndRotation(FVector(64, 0, 47), FRotator(56 + 9 * FMath::Sin(Beat * 23), 0, 0));
    // On the rented scooter there is no kart, only the driver and too much speed.
    if (const bool b = Ride > 0 && Scoot->GetStaticMesh(); b != bRiding) { bRiding = b; Scoot->SetVisibility(b); for (UStaticMeshComponent* C : {Body.Get(), Bumper.Get(), Topper.Get(), Helm.Get(), Tire[0].Get(), Tire[1].Get(), Tire[2].Get(), Tire[3].Get()}) C->SetVisibility(!b && C->GetStaticMesh()); }
    HelmAngle += (Sim.SteerAngle * 3.1f - HelmAngle) * FMath::Min(1.f, Dt * 22.f);
    Steer(HelmAngle);
    // The body stays planted while the driver is thrown around by the measured g.
    Lean += (FVector(FMath::Clamp(-Sim.G.X * 3.2, -5., 5.), FMath::Clamp(-Sim.G.Y * 3.6, -7., 7.), 0) - Lean) * FMath::Min(1.f, Dt * 7.f);
    const FQuat Yaw = FRotator(0, -90, 0).Quaternion(); 
    const FQuat Tip = FRotator(Lean.X * .5, 0, Lean.Y * .8).Quaternion();
    Driver->SetRelativeLocationAndRotation(SeatAt - (Tip * Yaw).RotateVector(Hip), Tip * Yaw);
    const float Buzz = FMath::Sin(float(GetGameTimeSinceCreation()) * 97.f) * .05f * (Sim.Rpm / 11000.f);
    Body->SetRelativeLocation(FVector(0, 0, Body->GetStaticMesh() && Body->GetStaticMesh()->GetName() == TEXT("Cube") ? 18 : Buzz));
}
