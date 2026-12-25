#include "Kart.h"
#include "RideArt.h"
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
            {TEXT("Simcha"), TEXT("Simcha Na Nach"), TEXT("שמחה נ נח"), TEXT("It is a great mitzvah to pass you."), FLinearColor(.90f,.90f,.86f), FLinearColor(.02f,.16f,.75f), .99f, 1.75f},
            {TEXT("Kobi"), TEXT("Lime Scooter"), TEXT("קורקינט ליים"), TEXT("I take the corners standing up."), FLinearColor(.34f, 1.f, .012f), FLinearColor(.018f, .035f, .042f), .995f, 1.75f},
            {TEXT("Noga"), TEXT("Electric Bike"), TEXT("אופניים חשמליים"), TEXT("One charge to Jaffa and back."), FLinearColor(.015f,.32f,.88f), FLinearColor(1.f,.64f,.01f), 1.005f, 1.70f},
            {TEXT("Kobi"), TEXT("Delivery Scooter"), TEXT("קטנוע משלוחים"), TEXT("Your order just overtook you."), FLinearColor(.84f,.045f,.012f), FLinearColor(1.f,.57f,.015f), .995f, 1.75f},
            {TEXT("Motti"), TEXT("Tuk-Tuk"), TEXT("טוק טוק"), TEXT("Three wheels. Six extra pickles."), FLinearColor(.008f,.43f,.32f), FLinearColor(1.f,.55f,.01f), .96f, 1.80f},
            {TEXT("Gila"), TEXT("Electric Wheelchair"), TEXT("כיסא גלגלים חשמלי"), TEXT("My thumb does the steering."), FLinearColor(.38f,.065f,.92f), FLinearColor(1.f,.12f,.24f), 1.01f, 1.68f},
            {TEXT("Shuki"), TEXT("Sherut Minibus"), TEXT("מונית שירות"), TEXT("Last stop, finish line!"), FLinearColor(.94f,.91f,.79f), FLinearColor(1.f,.55f,.008f), .985f, 1.78f},
            {TEXT("Savta"), TEXT("Golf Cart"), TEXT("רכב גולף"), TEXT("Who packed the sandwiches?"), FLinearColor(.012f,.46f,.35f), FLinearColor(1.f,.56f,.04f), 1.f, 1.52f},
            {TEXT("Coalition"), TEXT("Eisenkot"), TEXT("איזנקוט"), TEXT("Four partners. One steering wheel."), {.015f,.39f,.58f}, {1.f,.54f,.025f},1.f,1.7f},
            {TEXT("Podium"), TEXT("Netanyahu"), TEXT("נתניהו"), TEXT("Second place. Victory speech ready."), {.035f,.045f,.14f}, {1.f,.63f,.065f},1.f,1.7f},
            {TEXT("Defectors"), TEXT("Bennett"), TEXT("בנט"), TEXT("Six parts are leaving for Eisenkot."), {.025f,.47f,.21f}, {.85f,1.f,.07f},1.f,1.7f},
            {TEXT("SoloLane"), TEXT("Liberman"), TEXT("ליברמן"), TEXT("This lane is taken."), {.22f,.04f,.43f}, {1.f,.43f,.025f},1.f,1.7f},
            {TEXT("Ticket"), TEXT("Golan"), TEXT("גולן"), TEXT("The minister issues his own tickets."), {.025f,.15f,.53f}, {.98f,.88f,.54f},1.f,1.7f},
            {TEXT("Detour"), TEXT("Ben Gvir"), TEXT("בן גביר"), TEXT("Siren on. GPS recalculating."), {.88f,.075f,.022f}, {.018f,.41f,1.f},1.f,1.7f}};
        static_assert(UE_ARRAY_COUNT(All)==Cabinet::Count);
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
    // A remote seat can switch vehicle during an active rental.
    const bool WasHeadless = bHeadless;
    Behead(false);
    PaintChoice = OutfitChoice = PlateChoice = 0;
    for (float& Roll : WheelRoll) Roll = 0;
    Lean = FVector::ZeroVector;
    HelmAngle = 0;
    Racer = Index>=0 && Index<Race::Cabinet::Count ? Index : 0; Number = InNumber; const auto& R = Race::Racers()[Racer]; Skill = R.Skill;
    const Race::FKartTune Standard;
    Sim.T.TopSpeed = Standard.TopSpeed * (IsLime() ? .96f : 1.f);
    const auto* Layout = Racer >= 10 ? &Race::Rides::Layout(Racer) : nullptr;
    Sim.T.Lock = Standard.Lock * (Layout ? Layout->Lock : IsLime() ? 1.12f : 1.f);
    Sim.T.Power = Standard.Power * (Layout ? Layout->Power : 1.f);
    auto Put = [](UStaticMeshComponent* C, UStaticMesh* M, FVector P, FRotator Q = FRotator::ZeroRotator) { C->SetStaticMesh(M); C->SetVisibility(M != nullptr); C->SetRelativeLocationAndRotation(P, Q); };
    Body->SetRelativeScale3D(FVector::OneVector);
    if (IsLime() || Layout)
    {
        Put(Body, nullptr, FVector::ZeroVector);
        Put(Helm, Layout && Racer >= 14 ? Mesh(TEXT("KartHelm")) : nullptr, Layout ? Layout->Control : Race::Lime::Bar);
        Put(Bumper, nullptr, FVector::ZeroVector); Put(Topper, nullptr, FVector::ZeroVector);
    }
    else
    {
        Put(Body, Mesh(TEXT("KartBody")), FVector::ZeroVector); Put(Bumper, Mesh(TEXT("KartBumper")), FVector::ZeroVector);
        Put(Topper, Mesh(*FString::Printf(TEXT("Topper_%s"), R.Id)), FVector(-66, 0, 50)); Put(Helm, Mesh(TEXT("KartHelm")), HelmAt, FRotator(HelmTilt, 0, 0));
    }
    Helm->SetRelativeScale3D(FVector(Layout ? Layout->Rim : 1.));
    UStaticMesh* Cube = nullptr;
    if (Racer < 9 && !Body->GetStaticMesh())
    {
        Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
        Put(Body, Cube, FVector(0, 0, 18)); Body->SetRelativeScale3D(FVector(1.7, .9, .2));
    }
    Gunk->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Race/Items/Item_Hummus.Item_Hummus"), nullptr, LOAD_NoWarn | LOAD_Quiet));
    Scoot->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Race/Items/Item_Scooter.Item_Scooter"), nullptr, LOAD_NoWarn | LOAD_Quiet)); Fine->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Race/Items/Item_Ticket.Item_Ticket"), nullptr, LOAD_NoWarn | LOAD_Quiet));
    bRiding = Ride > 0 && Scoot->GetStaticMesh();
    Paints.Reset();
    for (int32 I = 0; I < 4; ++I)
    {
        const bool Front = I < 2;
        UStaticMesh* T = Mesh(Front ? TEXT("KartTireF") : TEXT("KartTireR"));
        const double StockRadius = Front ? 13.5 : 15., StockWidth = Front ? 12.5 : 20.5;
        const double Radius = Layout ? Layout->Hub(I).Z : StockRadius;
        const double Width = Layout ? (Front ? Layout->FrontWidth : Layout->RearWidth) : IsLime() ? StockWidth * (Front ? .64 : .4) : StockWidth;
        Tire[I]->SetStaticMesh(T ? T : LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cylinder.Cylinder")));
        Tire[I]->SetRelativeScale3D(T ? FVector(Radius/StockRadius, Width/StockWidth, Radius/StockRadius) : FVector(Radius/50, Radius/50, Width/100));
    }
    for (UStaticMeshComponent* C : {Body.Get(), Bumper.Get(), Helm.Get(), Tire[0].Get(), Tire[1].Get(), Tire[2].Get(), Tire[3].Get()})
    {
        C->EmptyOverrideMaterials();
        for (int32 K = 0; K < C->GetNumMaterials(); ++K)
            if (auto* M = C->CreateDynamicMaterialInstance(K)) Paints.Add(M);
    }
    auto Cast = [](const TCHAR* Id) { return LoadObject<USkeletalMesh>(nullptr, *FString::Printf(TEXT("/Game/Race/Cast/%s/SK_%s.SK_%s"), Id, Id, Id), nullptr, LOAD_NoWarn | LOAD_Quiet); };
    auto* S = Cast(R.Id);
    if (!S && Race::Cabinet::Has(Racer))
    {
        // An open car is never empty: somebody from the cast drives until this driver's own mesh is there.
        static bool bSaid = false; if (!bSaid) UE_LOG(LogTemp, Warning, TEXT("RACE_CAST SK_%s is missing, Motti drives instead"), R.Id); bSaid = true;
        S = Cast(TEXT("Motti"));
    }
    if (S)
    {
        Driver->SetSkinnedAssetAndUpdate(S, true); Driver->SetVisibility(true); Tall = float(S->GetImportedBounds().GetBox().Max.Z - Ref(TEXT("head")).GetLocation().Z); Seat();
    }
    else { Driver->SetVisibility(false); Driver->SetSkinnedAssetAndUpdate(nullptr, true); }
    RefreshStyle();
    Behead(WasHeadless);
}

void AKart::SetStyle(int32 Paint, int32 Outfit, int32 Plate)
{
    Paint = FMath::Clamp(Paint,0,3);
    Outfit = FMath::Clamp(Outfit,0,3);
    Plate = FMath::Clamp(Plate,0,3);
    if (Paint == PaintChoice && Outfit == OutfitChoice && Plate == PlateChoice) return;
    PaintChoice = Paint; OutfitChoice = Outfit; PlateChoice = Plate;
    RefreshStyle();
}

void AKart::RefreshStyle()
{
    const auto& R = Race::Racers()[Racer];
    const FLinearColor Colors[] = {R.Paint, {.008f,.58f,.55f}, {1.f,.075f,.032f}, {.33f,.05f,.96f}};
    const FLinearColor Accents[] = {R.Trim, {1.f,.79f,.12f}, {.04f,.11f,.23f}, {.18f,1.f,.69f}};
    for (auto& M : Paints)
    {
        M->SetVectorParameterValue(TEXT("Paint"), Colors[PaintChoice]);
        M->SetVectorParameterValue(TEXT("Trim"), Accents[PaintChoice]);
        M->SetScalarParameterValue(TEXT("Number"), Number);
    }
    Race::Lime::Clear(*this);
    Race::Rides::Build(*this, Colors[PaintChoice], Accents[PaintChoice], OutfitChoice, PlateChoice, PaintChoice);
    Race::Lime::SetRental(*this, bRiding);
}
void AKart::Seat()
{
    const bool Standing = IsLime() && !bRiding;
    const auto* Layout = Racer >= 10 && !bRiding ? &Race::Rides::Layout(Racer) : nullptr;
    const FVector Origin = Layout ? Layout->Seat : Standing ? Race::Lime::Stance : SeatAt;
    // Kobi plants staggered feet on the deck. The rental uses the normal seated pose.
    const FQuat Yaw = FRotator(0, -90, 0).Quaternion();
    Hip = Ref(TEXT("pelvis")).GetLocation();
    Driver->SetRelativeLocationAndRotation(Origin - Yaw.RotateVector(Hip), Yaw);
    // Recline the torso as one piece around the hips.
    const FQuat Recline = FQuat(FVector(1, 0, 0), FMath::DegreesToRadians(Layout ? (Layout->Banks() ? -14. : -5.) : Standing ? -12. : -17.));   // component space: +Y is forward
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
        // Solve to each foot, bending the knees forward on the deck and outward in the kart.
        const FVector Thigh = Ref(L(TEXT("thigh"))).GetLocation();
        const double A = (Ref(L(TEXT("calf"))).GetLocation() - Thigh).Size(), B = (Ref(L(TEXT("foot"))).GetLocation() - Ref(L(TEXT("calf"))).GetLocation()).Size();
        const double Stretch = FMath::Min(84., SeatAt.X + (A + B) * .93);                    // short legs, closer pedals
        const FVector Foot = Layout ? FVector(Layout->Foot.X, Origin.Y - Sign * Layout->Foot.Y, Layout->Foot.Z) : Standing ? FVector(Sign * 14. - 6., -Sign * 5., 25.) : FVector(Stretch, SeatAt.Y - Sign * 15., 15.);
        const FVector Pedal = Hip + Yaw.UnrotateVector(Foot - Origin);
        const FVector To = (Pedal - Thigh).GetSafeNormal(); const double D = FMath::Clamp((Pedal - Thigh).Size(), FMath::Abs(A - B) + 1., A + B - .5);
        const double Al = (A * A - B * B + D * D) / (2 * D);
        const FVector Bend = FVector::VectorPlaneProject((Layout || Standing) ? FVector(Sign * .22, 1., 0.) : FVector(Sign * .42, .1, 1), To).GetSafeNormal();
        const FVector Knee = Turn(TEXT("thigh"), TEXT("calf"), Thigh, To * Al + Bend * FMath::Sqrt(FMath::Max(A * A - Al * Al, 0.)));
        const FVector Ankle = Turn(TEXT("calf"), TEXT("foot"), Knee, Thigh + To * D - Knee);
        Turn(TEXT("foot"), TEXT("ball"), Ankle, (Layout || Standing) ? FVector(Sign * .12, 1., -.33) : FVector(Sign * .12, .72, .52));
    }
    LastHelm = 99; Steer(0);
}
void AKart::Steer(float Angle)
{
    const bool Standing = IsLime() && !bRiding;
    const auto* Layout = Racer >= 10 && !bRiding ? &Race::Rides::Layout(Racer) : nullptr;
    const bool Bars = Standing || (Layout && Layout->Bars()), Stick = Layout && Racer == 13;
    const FVector Origin = Layout ? Layout->Seat : Standing ? Race::Lime::Stance : SeatAt;
    const FVector Control = Layout ? Layout->Control : Standing ? Race::Lime::Bar : HelmAt;
    const double Round = 14.5 * (Layout ? Layout->Rim : 1.);
    const FQuat Column = Bars ? FQuat(FVector::UpVector, Angle) : FRotator(HelmTilt, 0, 0).Quaternion();
    if (Bars)
    {
        const FQuat Bank = Standing || Layout->Banks() ? Race::Lime::Bank(Lean) : FQuat::Identity;
        Helm->SetRelativeLocationAndRotation(Bank.RotateVector(Control), Bank * Column);
    }
    else if (Stick) Helm->SetRelativeLocationAndRotation(Control + FVector(0, Angle*10., 0), FRotator(0,0,Angle*40.));
    else Helm->SetRelativeLocationAndRotation(Control, Column * FQuat(FVector(1, 0, 0), Angle));
    if (!Driver->IsVisible() || (FMath::Abs(Angle - LastHelm) < .012f && !Face && !bRub)) return;
    LastHelm = Angle;
    const FQuat Yaw = FRotator(0, -90, 0).Quaternion();
    const FQuat Recline(FVector(1, 0, 0), FMath::DegreesToRadians(Layout ? (Layout->Banks() ? -14. : -5.) : Standing ? -12. : -17.)); const FVector Pivot = Ref(TEXT("spine_01")).GetLocation();
    for (int32 Sign : {1, -1})
    {
        auto L = [Sign](const TCHAR* N) { return FName(*(FString(N) + (Sign > 0 ? TEXT("_l") : TEXT("_r")))); };
        auto Leaned = [&](FName N) { FTransform X = Ref(N); X.SetLocation(Pivot + Recline.RotateVector(X.GetLocation() - Pivot)); X.SetRotation(Recline * X.GetRotation()); return X; };
        const double Grip = FMath::DegreesToRadians(90. - 8.) * -Sign + Angle;   // left hand on the left of the rim
        const FVector Rim = Stick ? (Sign < 0 ? Control + FVector(0, Angle*10., 0) : FVector(13,-29,68)) : Bars ? Control + Column.RotateVector(FVector(0, -Sign * 24., 0)) : Control + Column.RotateVector(FVector(-1.5, FMath::Sin(Grip) * Round, FMath::Cos(Grip) * Round));
        const FVector Hub = Hip + Yaw.UnrotateVector(Rim - Origin);
        const FTransform Sh = Leaned(L(TEXT("upperarm"))), El = Leaned(L(TEXT("lowerarm"))), Ha = Leaned(L(TEXT("hand"))); FTransform Mi = Leaned(L(TEXT("middle_01")));
        // A hand may come without finger bones: then it goes on in line with the forearm.
        if (Driver->GetBoneIndex(L(TEXT("middle_01"))) == INDEX_NONE) Mi.SetLocation(Ha.GetLocation() + (Ha.GetLocation() - El.GetLocation()).GetSafeNormal() * 10.);
        const FVector S = Sh.GetLocation(); const double Palm = (Mi.GetLocation() - Ha.GetLocation()).Size() * .85;
        // Wrist sits behind the rim, in line with the forearm.
        const FVector Back = Yaw.UnrotateVector(Column.RotateVector((Bars || Stick) ? FVector(-1, 0, .32) : FVector(-1, -Sign * .10, -.12))).GetSafeNormal();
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
        // Some hands have one finger's bones or none. At rest the palm looks down there, so the thumb side is the front.
        const bool Whole = Driver->GetBoneIndex(L(TEXT("index_01"))) != INDEX_NONE && Driver->GetBoneIndex(L(TEXT("pinky_01"))) != INDEX_NONE;
        const FVector F0 = (Mi.GetLocation() - Ha.GetLocation()).GetSafeNormal(), W0 = Whole ? (Leaned(L(TEXT("index_01"))).GetLocation() - Leaned(L(TEXT("pinky_01"))).GetLocation()).GetSafeNormal() : FVector::VectorPlaneProject(FVector(0, 1, 0), F0).GetSafeNormal();
        const FVector F1 = Rub ? Up1 : Face == 1 ? FVector(Sign * .15, .1, 1).GetSafeNormal() : FVector(-Back);
        const FVector W1 = Rub ? FVector(.9, 0, .43) : Face == 1 ? FVector(-Sign * .3, .9, -.1) : Yaw.UnrotateVector(Column.RotateVector((Bars || Stick) ? FVector(0, Sign, 0) : FVector(0, FMath::Sin(Grip + Sign * 1.45), FMath::Cos(Grip + Sign * 1.45))));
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
FVector AKart::Crown() const { if (!Driver->GetSkinnedAsset()) return GetActorTransform().TransformPosition(FVector(0,0,bRiding ? 100 : Racer==Race::Cabinet::Bus ? 164 : 140)); return Driver->GetBoneLocationByName(TEXT("head"), EBoneSpaces::WorldSpace) + GetActorUpVector() * (Tall - 5.); }
FVector AKart::Mouth() const { return (Crown() - GetActorUpVector() * FMath::Min(Tall * .62f, 19.f) + GetActorForwardVector() * 13.) / 100.; }
void AKart::Behead(bool b) { if (b == bHeadless || !Driver->GetSkinnedAsset()) return; bHeadless = b; for (const TCHAR* N : {TEXT("neck_01"), TEXT("head")}) if (b) Driver->HideBoneByName(N, PBO_None); else Driver->UnHideBoneByName(N); }
FVector AKart::Eye() const
{
    if (Racer >= 10 && !bRiding)
    {
        const auto& Layout = Race::Rides::Layout(Racer);
        const FVector Local = Layout.Seat + FVector(Layout.Banks() ? 19 : 10,0,Race::Racers()[Racer].Height * 41.);
        return GetActorTransform().TransformPosition(Layout.Banks() ? Race::Lime::Bank(Lean).RotateVector(Local) : Local);
    }
    return GetActorTransform().TransformPosition(IsLime() && !bRiding ? Race::Lime::Bank(Lean).RotateVector(FVector(12, 0, 172)) : FVector(-34, -4, 92));
}
void AKart::Show(float Alpha, float Dt)
{
    const FVector P = FMath::Lerp(Sim.Last.P, Sim.Pose.P, Alpha); const FQuat Q = FQuat::Slerp(Sim.Last.Q, Sim.Pose.Q, Alpha);
    SetActorLocationAndRotation((P - Q.GetUpVector() * Sim.T.Centre) * 100., Q);
    if (const bool b = Ride > 0 && Scoot->GetStaticMesh(); b != bRiding)
    {
        bRiding = b;
        Race::Lime::SetRental(*this, b);
        if (Racer >= 9)
        {
            Lean = FVector::ZeroVector;
            HelmAngle = 0;
            Body->SetRelativeRotation(FQuat::Identity);
            if (Driver->GetSkinnedAsset()) Seat();
            if (OutfitChoice) RefreshStyle();
        }
    }
    const bool Standing = IsLime() && !bRiding;
    const auto* Layout = Racer >= 10 && !bRiding ? &Race::Rides::Layout(Racer) : nullptr;
    const bool Banking = Standing || (Layout && Layout->Banks());
    if (Banking)
    {
        const double Bank = FMath::Clamp(Sim.G.Y * 8. + Sim.SteerAngle * FMath::Min(30.f, FMath::Abs(Sim.Forward()) * 3.f), -15., 15.);
        Lean.Y += (Bank - Lean.Y) * FMath::Min(1.f, Dt * 9.f);
        Body->SetRelativeRotation(Race::Lime::Bank(Lean));
    }
    for (int32 I = 0; I < 4; ++I)
    {
        if (bRiding || (Standing && (I & 1)) || (Layout && !Layout->Wheel(I))) continue;
        const auto& W = Sim.Wheel[I]; const FVector M = Sim.Mount(I) + FVector(0, 0, Sim.T.Centre + W.Drop);
        // The mesh axle lies along Y with the rim facing out on the right side.
        const FQuat Out = I & 1 ? FQuat::Identity : FQuat(FVector::UpVector, PI);
        const FQuat Bank = Banking ? Race::Lime::Bank(Lean) : FQuat::Identity;
        FVector Hub = M * 100.;
        if (Layout)
        {
            Hub = Layout->Hub(I);
            const double Radius = Hub.Z;
            Hub.Z += W.Drop * 100.;
            // Sim angles wrap at 2 pi. Integrate the road speed so larger
            // wheels turn more slowly without jumping at the wrap.
            WheelRoll[I] = FMath::Fmod(WheelRoll[I] + W.Spin * Dt * float((I < 2 ? 13.5 : 15.) / Radius), 2.f * PI);
        }
        if (!(I & 1) && (Standing || (Layout && Hub.Y == 0)))
        {
            Hub.Y = 0;
            Hub.Z += (Sim.Wheel[I + 1].Drop - W.Drop) * 50.;
        }
        Tire[I]->SetRelativeLocation(Bank.RotateVector(Hub));
        const float Roll = (I & 1 ? 1.f : -1.f) * (Layout ? WheelRoll[I] : W.Angle);
        FQuat Spin = FQuat(FVector::UpVector, W.Steer) * Out * FQuat(FVector(0, 1, 0), Roll);
        if (Tire[I]->GetStaticMesh() && Tire[I]->GetStaticMesh()->GetName() == TEXT("Cylinder")) Spin = Spin * FQuat(FVector(1, 0, 0), HALF_PI);
        Tire[I]->SetRelativeRotation(Bank * Spin);
    }
    // Flattened by a slipper, and springing back.
    Beat += Dt; Squash = FMath::Max(0.f, Squash - Dt * .9f); const float Sq = Squash > .55f ? 1.f : FMath::Square(Squash / .55f) * FMath::Cos((1 - Squash / .55f) * 14.f); SetActorScale3D(FVector(1 + .22f * Sq, 1 + .28f * Sq, 1 - .60f * Sq));
    Dirty = FMath::Max(0.f, Dirty - Dt); Gunk->SetVisibility(Dirty > 0 && !bHeadless && Gunk->GetStaticMesh());
    if (Dirty > 0) { Gunk->SetWorldLocationAndRotation(Crown(), Q * FQuat(FVector::UpVector, Racer * 1.3f)); Gunk->SetWorldScale3D(FVector(.17f * FMath::Min(1.f, Dirty))); }
    if (const bool b = Schug > .25f && !bDone; b != bRub) { bRub = b; LastHelm = 99; }
    // The parking ticket flaps on the steering wheel until it is paid.
    Fine->SetVisibility(Slowed > 0 && Fine->GetStaticMesh()); if (Slowed > 0) Fine->SetRelativeLocationAndRotation(Layout ? Helm->GetRelativeLocation() : Standing ? Race::Lime::Bank(Lean).RotateVector(Race::Lime::Bar) : FVector(64, 0, 47), FRotator(56 + 9 * FMath::Sin(Beat * 23), 0, 0));
    HelmAngle += (Sim.SteerAngle * (Standing || (Layout && Racer < 14) ? 1.f : 3.1f) - HelmAngle) * FMath::Min(1.f, Dt * 22.f);
    if (Race::Cabinet::Has(Racer) && !bRiding) Race::Rides::AnimateCabinet(*this,Beat);
    Steer(HelmAngle);
    if (Banking)
    {
        const FQuat Bank = Race::Lime::Bank(Lean);
        const FQuat Rider = Bank * FRotator(0, -90, 0).Quaternion();
        Driver->SetRelativeLocationAndRotation(Bank.RotateVector(Layout ? Layout->Seat : Race::Lime::Stance) - Rider.RotateVector(Hip), Rider);
        return;
    }
    // The body stays planted while the driver is thrown around by the measured g.
    Lean += (FVector(FMath::Clamp(-Sim.G.X * 3.2, -5., 5.), FMath::Clamp(-Sim.G.Y * 3.6, -7., 7.), 0) - Lean) * FMath::Min(1.f, Dt * 7.f);
    const FQuat Yaw = FRotator(0, -90, 0).Quaternion(); 
    const FQuat Tip = FRotator(Lean.X * .5, 0, Lean.Y * .8).Quaternion();
    Driver->SetRelativeLocationAndRotation((Layout ? Layout->Seat : SeatAt) - (Tip * Yaw).RotateVector(Hip), Tip * Yaw);
    const float Buzz = FMath::Sin(float(GetGameTimeSinceCreation()) * 97.f) * .05f * (Sim.Rpm / 11000.f);
    Body->SetRelativeLocation(FVector(0, 0, Body->GetStaticMesh() && Body->GetStaticMesh()->GetName() == TEXT("Cube") ? 18 : Buzz));
}
