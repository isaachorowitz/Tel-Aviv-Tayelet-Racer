#include "NaNach.h"
#include "Balagan.h"
#include "Camera/CameraActor.h"
#include "Components/AudioComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Dom/JsonObject.h"
#include "Effects.h"
#include "Engine/GameViewportClient.h"
#include "Engine/StaticMesh.h"
#include "Engine/Texture2D.h"
#include "Fonts/FontMeasure.h"
#include "Framework/Application/SlateApplication.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "RaceHud.h"
#include "RaceMode.h"
#include "RaceSound.h"
#include "Rendering/DrawElements.h"
#include "Rendering/SlateRenderer.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundWave.h"
#include "Widgets/SCompoundWidget.h"
#include "Widgets/SWeakWidget.h"

using namespace Race;

static constexpr float FaceFor = 2.4f;         // seconds with a sticker on the windshield
static constexpr float FullFor = 8.f;          // seconds at full Na Nach
static constexpr int32 MaxPaper = 72, MaxTokens = 40;
static const FTransform Away(FQuat::Identity, FVector(0, 0, -60000), FVector(.0001));
static FLinearColor Hue(int32 I) { static const FColor C[] = {{255, 59, 48}, {255, 149, 0}, {34, 177, 76}, {22, 119, 255}, {176, 38, 255}}; return FLinearColor::FromSRGBColor(C[I % 5]); }
static const FName Words[] = {TEXT("Word0"), TEXT("Word1"), TEXT("Word2"), TEXT("Word3"), TEXT("Word4")};

// The stations. The first is whatever the race itself plays.
struct FStation { const TCHAR* Tune; const TCHAR* Name; const TCHAR* Song; };
static const FStation Dials[] = {
    {TEXT(""), TEXT("Race FM"), TEXT("Music to overtake to")},
    {TEXT("NaNach_Song"), TEXT("Radio Na Nach"), TEXT("Live from King David's Tomb")},
    {TEXT("NaNach_Traffic"), TEXT("Traffic Radio"), TEXT("Jam on Ayalon. And here.")},
    {TEXT("NaNach_Savta"), TEXT("Kol Savta 88 FM"), TEXT("First eat. Then a song.")}};
static const TCHAR* Sea[] = {
    TEXT("Ribono shel olam... just one parking spot. One!"), TEXT("Ribono shel olam, thank you for the sea. Really. It came out beautiful."),
    TEXT("My mother is asking when there will be a wedding. What do I tell her?"), TEXT("I ask for one thing: make the neighbor stop drilling."),
    TEXT("I went on a diet. Two days! You saw, right?"), TEXT("Watch over these drivers. They don't look at the road."),
    TEXT("Today I'm not asking for anything. I just came to say hello."), TEXT("My battery is at three percent, so I'll be brief.")};

/** The notes caught so far, the station, the overheard sentence, and the sticker on the windshield. */
class SNaNach : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SNaNach) {} SLATE_END_ARGS()
    void Construct(const FArguments&, ANaNach* A) { N = A; SetVisibility(EVisibility::HitTestInvisible); }
    virtual int32 OnPaint(const FPaintArgs&, const FGeometry& Geo, const FSlateRect&, FSlateWindowElementList& Out, int32 L, const FWidgetStyle&, bool) const override
    {
        const ANaNach* A = N.Get(); if (!A || !A->Mode || !A->bRacing || !A->Sheet || A->Mode->Paused() || A->Mode->Phase < EPhase::Count || A->Mode->Phase > EPhase::Race) return L;
        const FVector2f Z = Geo.GetLocalSize(); const float S = FMath::Min(Z.X / 1920.f, Z.Y / 1080.f), Mid = Z.X * .5f, Beat = A->Beat(), Kick = FMath::Pow(1 - FMath::Frac(Beat), 2.f), Full = A->Full(A->Mode->PlayerAt);
        auto Font = [&](float Px, bool Heavy) { FSlateFontInfo F(FPaths::ProjectContentDir() / TEXT("Survey/Fonts") / (Heavy ? TEXT("Rubik760.ttf") : TEXT("Rubik620.ttf")), FMath::Max(1.f, Px * S * .75f)); F.OutlineSettings.OutlineSize = FMath::Max(1, FMath::RoundToInt(3 * S)); return F; };
        auto Text = [&](const FString& T, float X, float Y, float Px, FLinearColor C, float Align, bool Heavy = true) { FSlateFontInfo F = Font(Px, Heavy); F.OutlineSettings.OutlineColor = FLinearColor(.003f, .023f, .037f, C.A * .92f); const FVector2D M = FSlateApplication::Get().GetRenderer()->GetFontMeasureService()->Measure(T, F); FSlateDrawElement::MakeText(Out, L + 3, Geo.ToPaintGeometry(FVector2f(M), FSlateLayoutTransform(FVector2f(X - float(M.X) * Align, Y - float(M.Y) * .5f))), T, F, ESlateDrawEffect::None, C); };
        // X and Y are the middle of the picture.
        auto Pic = [&](FName Name, float X, float Y, float W, FLinearColor C, float Turn = 0, int32 Up = 1) { const FVector4f* R = A->Rects.Find(Name); if (!R) return; const FVector2f Q(W, W * R->W / R->Z); const FSlateBrush* B = Brush(Name, *R); FSlateDrawElement::MakeRotatedBox(Out, L + Up, Geo.ToPaintGeometry(Q, FSlateLayoutTransform(FVector2f(X, Y) - Q * .5f)), B, ESlateDrawEffect::None, FMath::DegreesToRadians(Turn), TOptional<FVector2f>(), FSlateDrawElement::RelativeToElement, C); };
        // Nothing here may stay over the road and the player's kart (560 to 1360 across, 330 to 1000 down) for more than a quarter of a second.
        // A sticker across the windshield: it slaps on, slides over to the side, sits there grinning, and the wind peels it off.
        if (A->Face > 0) { const float T = FaceFor - A->Face, On = FMath::Clamp(T / .06f, 0.f, 1.f), To = FMath::SmoothStep(.10f, .22f, T), Off = FMath::Square(FMath::Clamp((T - FaceFor + .45f) / .45f, 0.f, 1.f)), X = Mid + (585 * To + 700 * Off) * S, Y = FMath::Lerp(Z.Y * .43f, 330 * S, To) - 160 * S * Off; Pic(TEXT("Smile"), X, Y, FMath::Lerp(620.f, 300.f, To) * S * (1.7f - .7f * On), FLinearColor(1, 1, 1, On), -9 + 9 * To * FMath::Sin(T * 9) + 70 * Off); if (To >= 1 && Off < .1f) Text(TEXT("Smile, tzaddik!"), X, 516 * S, 38, FLinearColor(1, .82f, .12f), .5f); }
        if (A->bBalaganOn())
        {
            // The phrase runs from right to left, and so do its five places.
            const float Edge = A->Mode->bTouch ? Mid : Mid-704*S;
            const float Y=A->Mode->bTouch ? Z.Y-40*S : (Z.Y*.5f+205*S);
            const float Unit=S*(A->Mode->bTouch ? 1.f : .64f);
             static const FSlateRoundedBoxBrush Plate(FLinearColor::White, 14.f); const FVector2f Q(548 * Unit, 62 * Unit); FSlateDrawElement::MakeBox(Out, L, Geo.ToPaintGeometry(Q, FSlateLayoutTransform(FVector2f(Edge, Y) - Q * .5f)), &Plate, ESlateDrawEffect::None, FLinearColor(.0015f, .018f, .030f, .90f)); if (Full <= 0) for (int32 I = 0; I < 5; ++I) { const bool Got = A->Have >> I & 1; const float P = A->Pop[I], X = Edge + (2 - I) * 104 * Unit; FLinearColor C = Got ? FMath::Lerp(Hue(I), FLinearColor::White, .22f) : FLinearColor(.80f, .86f, .88f, .62f); Pic(Words[I], X, Y - 10 * S * FMath::Sin(P * PI), 100 * Unit * (1 + .55f * P), Got ? FMath::Lerp(C, FLinearColor::White, P) : C); }
        }
        if (Full > 0)
        {
            // It lands with the clash of the song, then moves up and bounces out the seconds that are left.
            const float T = FullFor - Full, In = FMath::Clamp(T / .16f, 0.f, 1.f), Up = FMath::SmoothStep(1.3f, 1.75f, T), Out_ = FMath::Clamp(Full / .3f, 0.f, 1.f); const float W = FMath::Lerp(1020.f, 760.f, Up) * S * (2.2f - 1.2f * In) * (1 + .055f * Kick), Y = Z.Y * .175f;
            if (A->Said <= 0 && A->Mode->CallLeft <= 0) Pic(TEXT("Van"), Mid, Y, W, FLinearColor(1, 1, 1, In * Out_), 1.6f * FMath::Sin(Beat * PI)); for (int32 I = 0; I < 5; ++I) { const float U = FMath::Clamp((Full - I * FullFor / 5) / (FullFor / 5), 0.f, 1.f); Pic(Words[4 - I], (A->Mode->bTouch ? Mid : Mid-704*S) + (I - 2) * (A->Mode->bTouch?104:66) * S, (A->Mode->bTouch?Z.Y - 40*S:Z.Y*.5f+205*S) - 5 * S * Kick, 104 * S, FMath::Lerp(FLinearColor(1, 1, 1, .25f), Hue(4 - I), U)); }
        }
        // What the crowd sings: under the big words at full Na Nach, and beside the road when it is only the radio.
        if (const TCHAR* Line = A->Singing(); Line && A->Mode->CallLeft <= 0 && (Full <= 0 || A->Said <= 0))
        {
            const float B = FMath::Fmod(Beat, 16.f), T = FMath::Clamp(B * 2, 0.f, 1.f) * FMath::Clamp((16 - B) * 2, 0.f, 1.f) * (Full > 0 ? FMath::Clamp(Full / .3f, 0.f, 1.f) : 1.f); const FLinearColor C = FMath::Lerp(FLinearColor(1, .88f, .67f, T), FLinearColor(1, 1, 1, T), Kick);
            if (Full > 0) Text(Line, Mid, Z.Y * .175f + (30 + 1020 * .0732f) * S, 40, C, .5f); else Text(Line, 96 * S, Z.Y * .56f + 84 * S, 28, C, 0);
        }
        if (A->Label > 0) { const float T = FMath::Clamp((7 - A->Label) * 5, 0.f, 1.f) * FMath::Clamp(A->Label * 3, 0.f, 1.f), X = (96 - 40 * (1 - T)) * S, Y = Z.Y * .56f; const FStation& D = Dials[A->Dial]; Text(D.Name, X, Y, 40, FLinearColor(1, .58f, .05f, T), 0); Text(A->bHint ? (A->Mode && A->Mode->Hud ? A->Mode->Hud->KeyFor('N') : FString(TEXT("N"))) + TEXT(" changes the station") : FString(D.Song), X, Y + 42 * S, 26, FLinearColor(1, .88f, .67f, T), 0, false); }
        if (A->Said > 0 && A->Mode->CallLeft <= 0) { const float T = FMath::Clamp((A->SaidFor - A->Said) * 5, 0.f, 1.f) * FMath::Clamp(A->Said * 2.5f, 0.f, 1.f), Y = 208 * S; if (!A->Small.IsEmpty()) Text(A->Small, Mid, Y - 42 * S, 25, FLinearColor(1, .58f, .05f, T), .5f, false); FString One = A->Big, Two; if (One.Len() > 52) { int32 Cut = One.Len() / 2; while (Cut < One.Len() - 1 && One[Cut] != ' ') ++Cut; Two = One.Mid(Cut + 1); One = One.Left(Cut); }
            // On the same dark plate as the names of places, so that the words read over any scenery.
            { const FSlateFontInfo F = Font(36, true); auto& M = *FSlateApplication::Get().GetRenderer()->GetFontMeasureService(); static const FSlateRoundedBoxBrush Under(FLinearColor::White, 24.f); const float Top = Y - (A->Small.IsEmpty() ? 32 : 66) * S, End = Y + (Two.IsEmpty() ? 32 : 76) * S; const FVector2f Q(FMath::Max(float(M.Measure(One, F).X), float(M.Measure(Two, F).X)) + 72 * S, End - Top); FSlateDrawElement::MakeBox(Out, L + 2, Geo.ToPaintGeometry(Q, FSlateLayoutTransform(FVector2f(Mid - Q.X * .5f, Top))), &Under, ESlateDrawEffect::None, FLinearColor(.0015f, .018f, .030f, .80f * T)); }
            Text(One, Mid, Y, 36, FLinearColor(1, .88f, .67f, T), .5f); if (!Two.IsEmpty()) Text(Two, Mid, Y + 44 * S, 36, FLinearColor(1, .88f, .67f, T), .5f); }
        return L + 6;
    }
private:
    const FSlateBrush* Brush(FName Name, const FVector4f& R) const
    {
        if (const auto* F = Brushes.Find(Name)) return F->Get();
        auto B = MakeShared<FSlateBrush>(); B->SetResourceObject(N->Sheet); B->DrawAs = ESlateBrushDrawType::Image; B->ImageSize = FVector2D(R.Z, R.W) * 2048.; B->SetUVRegion(FBox2f(FVector2f(R.X, R.Y), FVector2f(R.X + R.Z, R.Y + R.W))); Brushes.Add(Name, B); return &B.Get();
    }
    TWeakObjectPtr<ANaNach> N; mutable TMap<FName, TSharedPtr<FSlateBrush>> Brushes;
};

ANaNach::ANaNach()
{
    PrimaryActorTick.bCanEverTick = false; RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
    auto Make = [&](const TCHAR* Name, bool bShadow) {
        auto* C = CreateDefaultSubobject<UInstancedStaticMeshComponent>(Name); C->SetupAttachment(RootComponent); C->SetMobility(EComponentMobility::Movable); C->SetCollisionEnabled(ECollisionEnabled::NoCollision); C->SetCanEverAffectNavigation(false);
        C->SetCastShadow(bShadow); C->bAffectDistanceFieldLighting = false; C->SetVisibleInRayTracing(false); C->bAffectDynamicIndirectLighting = false; return C; };
    Paint = Make(TEXT("Paint"), false); Paper = Make(TEXT("Paper"), false); Tokens = Make(TEXT("Tokens"), false); VanMesh = Make(TEXT("Van"), true); Posts = Make(TEXT("Posts"), true); Stop = Make(TEXT("Stop"), true); Hoppers = Make(TEXT("Hoppers"), true);
    for (const TCHAR* N : {TEXT("Leap"), TEXT("Swing"), TEXT("Clap"), TEXT("Talk")}) Crowd.Add(Make(N, true));
    for (auto* C : {Paint.Get(), Paper.Get()}) C->SetNumCustomDataFloats(8); Tokens->SetNumCustomDataFloats(3); Hoppers->SetNumCustomDataFloats(1); for (auto& C : Crowd) C->SetNumCustomDataFloats(1);
    // The dancers leave their own outlines when they jump.
    Hoppers->SetBoundsScale(1.6f); for (auto& C : Crowd) C->SetBoundsScale(1.2f);
}
void ANaNach::BeginPlay()
{
    Super::BeginPlay();
    auto Mesh = [](const TCHAR* N) { return LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Race/NaNach/%s.%s"), N, N), nullptr, LOAD_NoWarn | LOAD_Quiet); };
    Paint->SetStaticMesh(Mesh(TEXT("E_NaNachQuad"))); Paper->SetStaticMesh(Mesh(TEXT("E_NaNachQuad"))); Tokens->SetStaticMesh(Mesh(TEXT("I_NaNachNote"))); VanMesh->SetStaticMesh(Mesh(TEXT("L_NaNachVan"))); Posts->SetStaticMesh(Mesh(TEXT("E_NaNachPost"))); Stop->SetStaticMesh(Mesh(TEXT("E_NaNachStop")));
    static const TCHAR* Dance[] = {TEXT("Fan_NaNach_Leap"), TEXT("Fan_NaNach_Swing"), TEXT("Fan_NaNach_Clap"), TEXT("Fan_NaNach_Talk")};
    auto Move = [&](UInstancedStaticMeshComponent* C, const TCHAR* N, float Hop, float Quick) { C->SetStaticMesh(Mesh(N)); if (auto* M = C->GetStaticMesh() ? C->CreateDynamicMaterialInstance(0) : nullptr) { M->SetScalarParameterValue(TEXT("Hop"), Hop); M->SetScalarParameterValue(TEXT("Quick"), Quick); Steps.Add(M); } };
    Move(Crowd[0], Dance[0], 34, 1); Move(Crowd[1], Dance[1], 24, 1); Move(Crowd[2], Dance[2], 20, 1); Move(Crowd[3], Dance[3], 0, .14f); Move(Hoppers, Dance[1], 13, 1);
    Sheet = LoadObject<UTexture2D>(nullptr, TEXT("/Game/Race/NaNach/UI_NaNachPrint.UI_NaNachPrint"), nullptr, LOAD_NoWarn | LOAD_Quiet);
    if (Sheet) { Sheet->bForceMiplevelsToBeResident = true; Sheet->bIgnoreStreamingMipBias = true; }   // screen pieces are drawn sharp from the first moment
    TArray<FTransform> Zero; Zero.Init(Away, MaxPaper); Paper->AddInstances(Zero, false); Zero.Init(Away, MaxTokens); Tokens->AddInstances(Zero, false); Zero.Init(Away, 16); Hoppers->AddInstances(Zero, false); for (int32 I = 0; I < 16; ++I) Hoppers->SetCustomDataValue(I, 0, float(I & 1));
    Loud = NewObject<USoundAttenuation>(this); auto& A = Loud->Attenuation; A.bAttenuate = A.bSpatialize = true; A.DistanceAlgorithm = EAttenuationDistanceModel::NaturalSound; A.dBAttenuationAtMax = -42; A.AttenuationShape = EAttenuationShape::Sphere; A.AttenuationShapeExtents = FVector(700, 0, 0); A.FalloffDistance = 9500;
    auto* Song = LoadObject<USoundWave>(nullptr, TEXT("/Game/Race/Audio/NaNach_Song.NaNach_Song"), nullptr, LOAD_NoWarn | LOAD_Quiet);
    for (int32 I = 0; I < 3; ++I) { auto* C = NewObject<UAudioComponent>(this); C->SetupAttachment(RootComponent); C->bAutoActivate = false; C->SetSound(Song); C->AttenuationSettings = Loud; C->RegisterComponent(); Speakers.Add(C); }
    FString T; if (FFileHelper::LoadFileToString(T, *(FPaths::ProjectContentDir() / TEXT("Survey/nanach.json")))) FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(T), Layout);
    const TSharedPtr<FJsonObject>* R; if (Layout && Layout->TryGetObjectField(TEXT("prints"), R)) for (const auto& X : (*R)->Values) { const auto& Q = X.Value->AsArray(); Rects.Add(FName(*FString(X.Key)), FVector4f(Q[0]->AsNumber(), Q[1]->AsNumber(), Q[2]->AsNumber(), Q[3]->AsNumber()) / 2048.f); }
    Sentence = FMath::RandRange(0, UE_ARRAY_COUNT(Sea) - 1); Dice.Initialize(FMath::Rand());
    if (auto* V = GetWorld()->GetGameViewport(); V && Sheet && !FParse::Param(FCommandLine::Get(), TEXT("RaceNoHud"))) { SAssignNew(Screen, SNaNach, this); V->AddViewportWidgetContent(SNew(SWeakWidget).PossiblyNullContent(Screen), 11); }
}
void ANaNach::EndPlay(const EEndPlayReason::Type Why) { Screen.Reset(); Super::EndPlay(Why); }
bool ANaNach::bBalaganOn() const { return Mode && Mode->Setup.bBalagan; }

void ANaNach::Print(UInstancedStaticMeshComponent* C, int32 I, FName Name, const FTransform& T, const FLinearColor& Tint, float Glow)
{
    const FVector4f* R = Rects.Find(Name); if (!R) return; if (I < 0) I = C->AddInstance(T, true); else C->UpdateInstanceTransform(I, T, true, false, true);
    const float D[] = {R->X, R->Y, R->Z, R->W, Tint.R, Tint.G, Tint.B, Glow}; C->SetCustomData(I, MakeArrayView(D, 8), true);
}
void ANaNach::Spray(FName Name, const FVector& P, const FVector& Out, float Width) { if (const FVector4f* R = Rects.Find(Name)) Print(Paint, -1, Name, FTransform(Out.Rotation(), P * 100., FVector(1, Width, Width * R->W / R->Z))); }

/** Puts the van, the dancers, the paint and the stickers where the survey of this course found room for them. */
void ANaNach::Dress()
{
    for (auto* C : {Paint.Get(), VanMesh.Get(), Posts.Get(), Stop.Get()}) C->ClearInstances(); for (auto& C : Crowd) C->ClearInstances(); Parked.Reset(); Talk = Span = -1;
    const TSharedPtr<FJsonObject>* All; const TSharedPtr<FJsonObject>* Me; if (!Layout || !Layout->TryGetObjectField(TEXT("courses"), All) || !(*All)->TryGetObjectField(Mode->Course().Id, Me)) return;
    auto Vec = [](const TArray<TSharedPtr<FJsonValue>>& A) { return FVector(A[0]->AsNumber(), A[1]->AsNumber(), A.Num() > 2 ? A[2]->AsNumber() : 0.); };
    auto Person = [&](int32 Pose, const FVector& P, float Yaw, float Beat, float Size = 1.f) { const int32 I = Crowd[Pose]->AddInstance(FTransform(FRotator(0, Yaw, 0), P * 100., FVector(Size)), true); Crowd[Pose]->SetCustomDataValue(I, 0, Beat); };
    FRandomStream R(7);
    for (const auto& V : (*Me)->GetArrayField(TEXT("vans")))
    {
        const auto O = V->AsObject(); FVan& X = Parked.AddDefaulted_GetRef(); X.P = Vec(O->GetArrayField(TEXT("at"))); X.Along = O->GetNumberField(TEXT("along")); X.Side = O->GetIntegerField(TEXT("side")); FVector D = Vec(O->GetArrayField(TEXT("dir")));
        // It faces the oncoming karts, like everyone who parks where they should not.
        X.Q = (-D).Rotation(); VanMesh->AddInstance(FTransform(X.Q, X.P * 100.), true); const FVector Road = FVector(-D.Y, D.X, 0) * -X.Side; int32 I = 0;
        for (const auto& W : O->GetArrayField(TEXT("dancers"))) { const FVector P = Vec(W->AsArray()); const float Yaw = (Road - D * .9).Rotation().Yaw + R.FRandRange(-22, 22); Person(I % 3, P, Yaw, float(I & 1), R.FRandRange(.94f, 1.06f)); ++I; }
        // And on top of the loudspeakers, one at the back and one in the middle.
        const FQuat Q = X.Q.Quaternion(); Person(0, X.P + Q.RotateVector(FVector(-1.45, .38, 3.24)), (Road - D).Rotation().Yaw, 1); Person(1, X.P + Q.RotateVector(FVector(-.52, -.35, 2.92)), (Road - D * .6).Rotation().Yaw, 0);
    }
    for (const auto& V : (*Me)->GetArrayField(TEXT("walls"))) { const auto O = V->AsObject(); Spray(FName(*O->GetStringField(TEXT("print"))), Vec(O->GetArrayField(TEXT("at"))), Vec(O->GetArrayField(TEXT("out"))), O->GetNumberField(TEXT("w"))); }
    for (const auto& V : (*Me)->GetArrayField(TEXT("poles"))) { const auto O = V->AsObject(); const FName N(*O->GetStringField(TEXT("print"))); const FVector P = Vec(O->GetArrayField(TEXT("at"))), N3 = Vec(O->GetArrayField(TEXT("out"))); if (N == TEXT("Smile")) Spray(N, P, N3, .34f); else if (const FVector4f* Z = Rects.Find(N)) Print(Paint, -1, N, FTransform(N3.Rotation().Quaternion() * FRotator(0, 0, 90).Quaternion(), P * 100., FVector(1, .62, .62 * Z->W / Z->Z))); }
    for (const auto& V : (*Me)->GetArrayField(TEXT("benches"))) { const auto O = V->AsObject(); Spray(FName(*O->GetStringField(TEXT("print"))), Vec(O->GetArrayField(TEXT("at"))), Vec(O->GetArrayField(TEXT("out"))), O->GetNumberField(TEXT("w"))); }
    const TSharedPtr<FJsonObject>* O;
    if ((*Me)->TryGetObjectField(TEXT("talk"), O)) { Talk = (*O)->GetNumberField(TEXT("along")); TalkAt = Vec((*O)->GetArrayField(TEXT("at"))); const FSpot X = Mode->Course().At(Talk); Person(3, TalkAt, (X.Right * (*O)->GetIntegerField(TEXT("side")) - X.Dir * .8).Rotation().Yaw, 0); TalkAt.Z += 1.5; }
    if ((*Me)->TryGetObjectField(TEXT("stop"), O))
    {
        const FVector P = Vec((*O)->GetArrayField(TEXT("at"))), D = Vec((*O)->GetArrayField(TEXT("dir"))), In = FVector(-D.Y, D.X, 0) * -(*O)->GetIntegerField(TEXT("side")); const FQuat Q = In.Rotation().Quaternion(); auto At = [&](double X, double Y, double Z) { return P + Q.RotateVector(FVector(X, Y, Z)); };
        Stop->AddInstance(FTransform(Q, P * 100.), true); Spray(TEXT("Bubble"), At(-.65, 0, 1.72), In, 3.3f); Spray(TEXT("Despair"), At(-.65, .9, 1.08), In, 1.2f); Spray(TEXT("Phrase"), At(-.65, -.6, 1.10), In, 1.3f); Spray(TEXT("Smile"), At(-.65, .1, 1.05), In, .5f); Spray(TEXT("Van"), At(.86, 0, 2.51), In, 1.6f);
        // The poster on its end wall, on both faces: one of them looks at the oncoming karts.
        for (int32 S : {-1, 1}) Spray(TEXT("Flyer"), At(.05, 1.9 + S * .10, 1.30), Q.RotateVector(FVector(0, S, 0)), 1.0f);
    }
    if ((*Me)->TryGetObjectField(TEXT("sign"), O)) { const FVector P = Vec((*O)->GetArrayField(TEXT("at"))), D = Vec((*O)->GetArrayField(TEXT("dir"))); Posts->AddInstance(FTransform(FQuat::Identity, P * 100., FVector(.6, .6, .56)), true); for (int32 S : {-1, 1}) Spray(TEXT("Sign"), P + FVector(0, 0, 3.05) + D * S * .06, D * S, 1.5f); Spray(TEXT("Phrase"), P + FVector(0, 0, 2.66) - D * .06, -D, .95f); }
    if ((*Me)->TryGetObjectField(TEXT("card"), O)) { const FVector P = Vec((*O)->GetArrayField(TEXT("at"))), D = Vec((*O)->GetArrayField(TEXT("dir"))), F = (-D + FVector(-D.Y, D.X, 0) * -.35 * (*O)->GetIntegerField(TEXT("side"))).GetSafeNormal(); Person(3, P, F.Rotation().Yaw, .5f); Spray(TEXT("Card"), P + F * .36 + FVector(0, 0, 1.02), F, .95f); }
    if ((*Me)->TryGetObjectField(TEXT("span"), O))
    {
        Span = (*O)->GetNumberField(TEXT("along")); const FVector A = Vec((*O)->GetArrayField(TEXT("left"))), B = Vec((*O)->GetArrayField(TEXT("right"))), D = Vec((*O)->GetArrayField(TEXT("dir"))), M = (A + B) * .5 + FVector(0, 0, 5.4); const float W = float(FVector::Dist2D(A, B)); for (const FVector& P : {A, B}) Posts->AddInstance(FTransform(FQuat::Identity, P * 100.), true);
        const FVector Out = FVector(-(B - A).Y, (B - A).X, 0).GetSafeNormal() * ((FVector(-(B - A).Y, (B - A).X, 0) | D) > 0 ? -1. : 1.); if (const FVector4f* Z = Rects.Find(TEXT("Bridge"))) Print(Paint, -1, TEXT("Bridge"), FTransform(Out.Rotation(), M * 100., FVector(1, W - .1, FMath::Min(W * Z->W / Z->Z, 1.5f))));
    }
    for (auto* C : {Paint.Get(), VanMesh.Get(), Posts.Get(), Stop.Get()}) C->MarkRenderStateDirty(); for (auto& C : Crowd) C->MarkRenderStateDirty();
}
void ANaNach::Set(ARaceMode* InMode, bool bRace)
{
    Mode = InMode; if (Dip > 0 && Mode->Audio->MusicLevel == DipTo) Mode->Audio->MusicLevel = DipFrom; Dip = 0; for (auto& C : Speakers) C->Stop(); Theirs = -1; Playing = NAME_None; bRacing = bRace; Rest.Reset(); Dress();
    const FCourse& C = Mode->Course(); Left.Init(0, Mode->Karts.Num()); Worn.Init(0, Mode->Karts.Num()); Flying.Reset(); Spots.Reset(); Have = 0; bTalked = bBridge = bDespair = bHome = bSimcha = false; LastFor = Label = Said = Face = Bang = 0; for (float& P : Pop) P = 0;
    for (int32 I = 0; I < MaxPaper; ++I) Paper->UpdateInstanceTransform(I, Away, true); for (int32 I = 0; I < MaxTokens; ++I) Tokens->UpdateInstanceTransform(I, Away, true); for (int32 I = 0; I < 16; ++I) Hoppers->UpdateInstanceTransform(I, Away, true); Paper->MarkRenderStateDirty(); Tokens->MarkRenderStateDirty(); Hoppers->MarkRenderStateDirty();
    if (!bRace) return; bHint = !Dial; Label = 7;
    // A note every hundred and forty metres, now left, now right, and never where everybody drives anyway.
    if (Mode->Setup.bBalagan) for (float A = 150; A < C.Length - 120; A += 140) { if (Quiet(C,A)) continue; const FSpot X = C.At(A); const float Room = X.Half - 1.1f; float S = (Spots.Num() & 1 ? 1.f : -1.f) * FMath::Lerp(.25f, .85f, FMath::Frac(Spots.Num() * .618f + .2f)) * Room; if (FMath::Abs(S - X.Line) < .8f) S = -S; Spots.Add({A, S}); }
}
FName ANaNach::Station() const { return Dial ? FName(Dials[Dial].Tune) : FName(Mode->Setup.bBalagan ? TEXT("Music_Balagan") : TEXT("Music_Pure")); }
void ANaNach::Tune(FName What) { if (Playing == What) return; if (What == TEXT("NaNach_Song")) SongAt = FPlatformTime::Seconds(); Playing = What; Mode->Audio->Music(What); }
bool ANaNach::Talking() const { return Said > 0 || (Mode && Full(Mode->PlayerAt) > 0 && Singing()); }
const TCHAR* ANaNach::Singing() const
{
    // The recording is 32 bars long. It opens with the words, and from the fifth bar the crowd sings without any.
    if (Playing != TEXT("NaNach_Song") || bHome) return nullptr; const float B = FMath::Fmod(Beat(), 128.f); return B < 16 ? TEXT("Nachman Me'uman, Nachman Me'uman") : B < 32 ? TEXT("Na na na na, na na na na") : nullptr;
}
void ANaNach::Radio()
{
    if (!Mode || !bRacing || Mode->Phase == EPhase::Menu || Mode->Phase == EPhase::Done) return; Dial = (Dial + 1) % UE_ARRAY_COUNT(Dials); Label = 4.5f; bHint = false; Mode->Audio->Flat(TEXT("Click"), .7f); if (Full(Mode->PlayerAt) <= 0) Tune(Station());
}
void ANaNach::Caption(const FString& S, const FString& B, float For) { Small = S; Big = B; Said = SaidFor = For; }

void ANaNach::Step(float Dt)
{
    if (!Mode || !bRacing || Left.Num() != Mode->Karts.Num()) return; AKart* Me = Mode->Player(); if (!Me) return;
    // The game's own calls stand in the same place, and a saying waits for them.
    for (float* T : {&Label, &Face, &Bang}) *T = FMath::Max(0.f, *T - Dt); for (float& P : Pop) P = FMath::Max(0.f, P - Dt * 2.6f); if (Mode->CallLeft <= 0) Said = FMath::Max(0.f, Said - Dt);
    // The race sets its own tune after it calls Set, and the finish has a tune of its own.
    if (!bHome) { if (Me->bDone || Mode->Phase == EPhase::Done) { bHome = true; if (Playing != NAME_None && Playing != Station()) Playing = NAME_None; } else if (Playing == NAME_None) Tune(Station()); }
    // -RaceNaNach=<seconds> starts it at that moment of the race, with a sticker and a saying after it, to look at them.
    static float Test = 0; static const bool bTest = FParse::Value(FCommandLine::Get(), TEXT("RaceNaNach="), Test); auto At = [&](float T) { return bTest && Mode->Clock() > T && Mode->Clock() - Dt <= T; };
    if (At(Test)) Go(Mode->PlayerAt, 0); if (At(Test + 9)) Stick(Mode->PlayerAt); if (At(Test + 12)) Caption(TEXT("A man, alone with the sea"), Sea[2], 3);
    Vans(Dt); if (Mode->Setup.bBalagan) Notes(Dt); Riders(Dt); Papers(Dt); Sayings(Dt);
}
void ANaNach::Vans(float Dt)
{
    AKart* Me = Mode->Player(); const double Now = FPlatformTime::Seconds(), World = GetWorld()->GetTimeSeconds(); const bool bOwn = Playing == TEXT("NaNach_Song") && !bHome; double Near = 1e9; int32 Best = 0;
    for (int32 I = 0; I < Parked.Num(); ++I)
    {
        FVan& V = Parked[I]; const double D = FVector::Dist(V.P, Me->Sim.Pose.P); if (D < Near) { Near = D; Best = I; }
        // The song starts from its first word as the kart comes into earshot.
        if (!V.bPlaying && D < 135) { V.bPlaying = true; Speakers[I]->SetWorldLocation((V.P + FVector(0, 0, 2.8)) * 100.); Speakers[I]->Play(); VanAt = Now; } else if (V.bPlaying && D > 170) { V.bPlaying = false; Speakers[I]->Stop(); }
        if (V.bPlaying) Speakers[I]->SetVolumeMultiplier(FMath::Max(.0001f, Mode->Audio->SoundLevel * (Mode->Paused() ? .2f : bOwn ? .25f : 1.5f)));
        // The man at the van throws as the kart goes by: paper for everybody, and one sticker for whoever is just ahead.
        for (int32 K = 0; K < Mode->Karts.Num() && Mode->Phase == EPhase::Race; ++K) if (AKart& Q = *Mode->Karts[K]; &Q == Me && !V.bThrew && Q.Along > V.Along - 30 && Q.Along < V.Along + 5)
        {
            V.bThrew = true; const FVector From = V.P + FVector(0, 0, 2.6); Flyers(From, (Mode->Course().At(V.Along).Right * -V.Side) * 2.2 + Q.Sim.V * .3 + FVector(0, 0, 3.2), 18); if (!Mode->Setup.bBalagan) continue; Mode->Audio->Flat(I & 1 ? TEXT("NaNach_Gift") : TEXT("NaNach_Smile"), .95f);
            int32 To = -1; float Close = I ? 0 : 32;   // the second van gives it to the driver himself
            for (int32 J = 0; J < Mode->Karts.Num(); ++J) if (const float G = Mode->Karts[J]->Along - Q.Along; J != K && FMath::Abs(G) < Close && !Mode->Karts[J]->bDone) { Close = FMath::Abs(G); To = J; } Throw(K, To < 0 ? K : To, From, 0);
        }
    }
    // The van rocks on its springs.
    if (Parked.IsValidIndex(Best) && Near < 90) { const float B = FMath::Abs(FMath::Sin(float((Now - (bOwn ? SongAt : VanAt)) * 140. / 60. * PI))); const FVan& V = Parked[Best]; VanMesh->UpdateInstanceTransform(Best, FTransform(V.Q + FRotator(.5f * B, 0, 1.7f * FMath::Sin(float((Now - VanAt) * 140. / 60. * PI))), (V.P + FVector(0, 0, .035 * B)) * 100., FVector(1, 1, 1 + .012 * B)), true, true, true); }
    // The material counts in game time, which slows down for drama; the music does not. So the start is moved whenever they drift apart.
    for (int32 I = 0; I < Steps.Num(); ++I) { const float Want = float(World - (Now - (bOwn || I == 4 ? SongAt : VanAt))); float Was = 0; Steps[I]->GetScalarParameterValue(TEXT("Phase"), Was); if (FMath::Abs(Was - Want) > .025f) Steps[I]->SetScalarParameterValue(TEXT("Phase"), Want); }
}
void ANaNach::Notes(float Dt)
{
    AKart* Me = Mode->Player(); const FCourse& C = Mode->Course(); const bool bBusy = Full(Mode->PlayerAt) > 0 || Me->bDone; int32 T = 0, W = MaxPaper - 1; const float Now = GetWorld()->GetTimeSeconds(); uint8 Shown = Have;
    for (const FNote& N : Spots) if (N.Word >= 0 && !N.bGone && N.Along > Me->Along - 4) Shown |= 1 << N.Word;
    for (FNote& N : Spots)
    {
        const float G = N.Along - Me->Along; if (N.bGone || G < -6 || G > 165) continue; if (bBusy) { if (G < 30) N.bGone = true; continue; }
        // Each one that comes into sight is a part still missing, and not one that is already standing there.
        if (N.Word < 0 || Have >> N.Word & 1) { TArray<int8, TInlineAllocator<5>> Free; for (int8 I = 0; I < 5; ++I) if (!(Shown >> I & 1)) Free.Add(I); if (!Free.Num()) for (int8 I = 0; I < 5; ++I) if (!(Have >> I & 1)) Free.Add(I); if (!Free.Num()) continue; N.Word = Free[Dice.RandHelper(Free.Num())]; Shown |= 1 << N.Word; }
        const FSpot X = C.At(N.Along); const FVector P = X.P + X.Right * N.Side; const float Bob = FMath::Abs(FMath::Sin(Now * 7.33f + N.Along)), Rise = FMath::Clamp((165 - G) / 25.f, 0.f, 1.f);
        if (Mode->Phase == EPhase::Race && FMath::Abs(G) < 1.6f + Me->Sim.V.Size() * Dt && FMath::Abs(Me->Side - N.Side) < 1.45f)
        {
            N.bGone = true; Have |= 1 << N.Word; Pop[N.Word] = 1; Mode->Audio->Flat(*FString::Printf(TEXT("NaNach_Word_%d"), N.Word), 1.f); Mode->Effects->Bits(EBit::Confetti, P + FVector(0, 0, .9), Me->Sim.V * .15, 22, 4.f, 1.f, float(P.Z)); UE_LOG(LogTemp, Display, TEXT("NANACH_NOTE word=%d have=%d along=%.0f"), N.Word, Have, N.Along);
            if (Have == 31) { Have = 0; Go(Mode->PlayerAt, 0); } continue;
        }
        if (T >= MaxTokens - 24) continue; const FQuat Q = ((-X.Dir).Rotation() + FRotator(0, 13 * FMath::Sin(Now * 2.1f + N.Along), 5 * FMath::Sin(Now * 3.3f + N.Along))).Quaternion(); const FVector O = P + FVector(0, 0, .22 + .16 * Bob); const float S = .92f * Rise;
        Tokens->UpdateInstanceTransform(T, FTransform(Q, O * 100., FVector(S)), true, false, true); const FLinearColor H = Hue(N.Word); const float D[] = {H.R, H.G, H.B}; Tokens->SetCustomData(T++, MakeArrayView(D, 3), true);
        Print(Paper, W--, Words[N.Word], FTransform(Q, (O + Q.RotateVector(FVector(.185, 0, .60) * S)) * 100., FVector(1, 1.18 * S, .955 * S)), FLinearColor::White, .55f);
    }
    // Small notes pour out behind a kart in full song.
    for (int32 I = 0; I < Left.Num(); ++I) if (Left[I] > 0) { const AKart& K = *Mode->Karts[I]; const FVector F = K.Sim.Pose.Q.GetForwardVector(), R = K.Sim.Pose.Q.GetRightVector(); for (int32 J = 0; J < 6 && T < MaxTokens; ++J) { const float A = FMath::Frac(Now * 1.1f + J / 6.f), Y = (J & 1 ? 1 : -1) * ((K.bPlayer ? 2.1f : .75f) + 1.0f * A) + .2f * FMath::Sin(J * 2.4f + Now); const FLinearColor H = Hue(J); Tokens->UpdateInstanceTransform(T, FTransform(FRotator(0, (-F).Rotation().Yaw + 40 * FMath::Sin(Now * 5 + J), 20 * FMath::Sin(Now * 6 + J)), (K.Sim.Pose.P - F * (.7 + 1.9 * A) + R * Y + FVector(0, 0, .15 + .75 * A)) * 100., FVector(.17 * FMath::Sin(A * PI) + .001)), true, false, true); const float D[] = {H.R, H.G, H.B}; Tokens->SetCustomData(T++, MakeArrayView(D, 3), true); } }
    for (; T < MaxTokens; ++T) Tokens->UpdateInstanceTransform(T, Away, true, false, true); for (; W >= MaxPaper - 18; --W) Paper->UpdateInstanceTransform(W, Away, true, false, true); Tokens->MarkRenderStateDirty();
}
void ANaNach::Go(int32 I, float Late)
{
    if (!Left.IsValidIndex(I) || Late > FullFor) return; AKart& K = *Mode->Karts[I]; Left[I] = FullFor - Late; UE_LOG(LogTemp, Display, TEXT("NANACH_FULL kart=%d along=%.0f late=%.2f"), I, K.Along, Late); const FVector P = K.Sim.Pose.P;
    Mode->Effects->Bits(EBit::Confetti, P + FVector(0, 0, 1), K.Sim.V * (K.bPlayer ? .2 : 1.), 60, 6.f, 1.5f, float(P.Z) - .3f); Mode->Effects->Bits(EBit::Spark, P, K.Sim.V * .2, 24, 5.f);
    if (I == Mode->PlayerAt) { Playing = NAME_None; Mode->Audio->Music(NAME_None); Tune(TEXT("NaNach_Song")); Mode->Audio->Flat(TEXT("NaNach_Burst"), 1.1f); Bang = 1; Said = 0; Mode->Shake = FMath::Max(Mode->Shake, .5f); }
    else { Theirs = I; Speakers[2]->Stop(); Speakers[2]->SetWorldLocation(P * 100.); Speakers[2]->Play(); Mode->Audio->Play(TEXT("NaNach_Burst"), P, 1.2f); if (Playing != TEXT("NaNach_Song")) SongAt = FPlatformTime::Seconds() - Late; }
    if (!Mode->Mine(K)) return; FItemEvent E; E.Kind = FItemEvent::Other; E.Kart = uint8(I); E.Extra = Began; Mode->Tell(E);
    // The first thing the two on the back do is give the kart in front a sticker.
    int32 To = -1; float Close = 70; for (int32 J = 0; J < Mode->Karts.Num(); ++J) if (const float G = Mode->Karts[J]->Along - K.Along; J != I && G > 1 && G < Close && !Mode->Karts[J]->bDone) { Close = G; To = J; } if (To >= 0) Throw(I, To, P + FVector(0, 0, 1.6), 0);
}
void ANaNach::Lift(AKart& K, const FVector& Up)
{
    // The kart puts its body and driver in place every frame. The other parts stay where they are left, so where they belong is kept here.
    for (USceneComponent* C : {(USceneComponent*)K.Body.Get(), (USceneComponent*)K.Driver.Get()}) C->SetRelativeLocation(C->GetRelativeLocation() + Up);
    for (USceneComponent* C : {(USceneComponent*)K.Bumper.Get(), (USceneComponent*)K.Topper.Get(), (USceneComponent*)K.Helm.Get()}) { const FVector P = Rest.FindOrAdd(C, C->GetRelativeLocation()); C->SetRelativeLocation(P + Up); if (Up.IsZero()) Rest.Remove(C); }
}
void ANaNach::Riders(float Dt)
{
    const float B = Beat(), Air = FMath::Pow(FMath::Abs(FMath::Sin(B * PI)), .75f); int32 H = 0; const AKart* Me = Mode->Player();
    for (int32 I = 0; I < Left.Num(); ++I)
    {
        AKart& K = *Mode->Karts[I]; Worn[I] = FMath::Max(0.f, Worn[I] - Dt);
        // A racer who was born for this takes his moment halfway round, when a computer drives him.
        if (!K.bPlayer && K.Who < 0 && Mode->Setup.bBalagan && !bSimcha && Mode->Mine(K) && Mode->Phase == EPhase::Race && FCString::Strcmp(Racers()[K.Racer].Id, TEXT("Simcha")) == 0 && K.Along > Mode->Course().Length * .45f) { bSimcha = true; Go(I, 0); }
        if (Left[I] <= 0) continue; const float Was = Left[I]; Left[I] = K.bDone ? 0.f : FMath::Max(0.f, Was - Dt); const float T = FullFor - Left[I];
        if (Left[I] <= 0) { Lift(K, FVector::ZeroVector); if (I == Mode->PlayerAt && !bHome) Tune(Station()); if (I == Theirs) { Theirs = -1; Speakers[2]->FadeOut(.4f, 0); } continue; }
        // Only the game that drives the kart makes it fast and safe; the others are told how fast it goes.
        if (Mode->Mine(K)) { K.Sim.Boost = FMath::Max(K.Sim.Boost, .2f); K.Mercy = FMath::Max(K.Mercy, .3f); K.Slowed = 0; K.Schug = 0; }
        if (I == Theirs) { Speakers[2]->SetWorldLocation(K.GetActorLocation()); Speakers[2]->SetVolumeMultiplier(FMath::Max(.0001f, 1.4f * Mode->Audio->SoundLevel)); }
        // The whole kart jumps to the beat, and lands on it. The wheels stay on the road.
        const FVector Up(0, 0, 7.f * Air); Lift(K, Up);
        const FTransform At = K.GetActorTransform(); if (!K.bHeadless) for (int32 S : {-1, 1})
        {
            // Two of them come flying in from the side, stand on the back, and leap off again at the end.
            const float In = FMath::Clamp(T / .45f, 0.f, 1.f), Off = 1 - FMath::Clamp(Left[I] / .4f, 0.f, 1.f), Out = (1 - In) + Off; // On the player's own kart they are no taller than the driver, so that the road ahead stays in sight.
            const float Size = K.bPlayer ? .50f : .80f; const FVector P(-80 - 90 * Out, S * ((K.bPlayer ? 50 : 37) + 230 * Out), 34 + Up.Z + 210 * FMath::Sin(FMath::Clamp(Out, 0.f, 1.f) * PI) * .6f);
            if (H < 16) Hoppers->UpdateInstanceTransform(H++, FTransform(FRotator(0, S * 16 + 360 * Out * S, S * 5), P, FVector(Size)) * At, true, false, true);
        }
        if (FMath::Frac(B) < Dt * 140 / 60) Mode->Effects->Bits(EBit::Confetti, K.Sim.Pose.P - K.Sim.Pose.Q.GetForwardVector() * .9 + (K.bPlayer ? K.Sim.Pose.Q.GetRightVector() * (Dice.FRand() < .5f ? -2.2 : 2.2) : FVector::ZeroVector) + FVector(0, 0, .8), K.Sim.V * .55, 9, K.bPlayer ? 1.2f : 3.f, 1.2f, float(K.Sim.Pose.P.Z) - .3f); if (Dice.FRand() < Dt * 26) Mode->Effects->Bits(EBit::Spark, K.Sim.Pose.P - K.Sim.Pose.Q.GetForwardVector() * .8, K.Sim.V * .2, 2, 2.2f, 1.3f);
    }
    for (int32 I = H; I < 16; ++I) Hoppers->UpdateInstanceTransform(I, Away, true, false, true); Hoppers->MarkRenderStateDirty();
}
void ANaNach::Flyers(const FVector& P, const FVector& V, int32 Count) { for (int32 I = 0; I < Count; ++I) { FPaper Q; Q.P = P + Dice.GetUnitVector() * .5; Q.V = V + Dice.GetUnitVector() * 3.4; Q.Q = FRotator(Dice.FRandRange(-80, 80), Dice.FRandRange(0, 360), Dice.FRandRange(-80, 80)); Q.Spin = FRotator(Dice.FRandRange(-260, 260), Dice.FRandRange(-320, 320), Dice.FRandRange(-260, 260)); Q.Life = Dice.FRandRange(2.2f, 3.6f); Q.Size = .30f; Q.Print = I % 3 == 0 ? TEXT("Phrase") : TEXT("Flyer"); Flying.Add(Q); } }
void ANaNach::Throw(int32 By, int32 To, const FVector& From, float Late)
{
    if (!Left.IsValidIndex(To)) return; FPaper Q; Q.P = Q.From = From; Q.V = FVector::ZeroVector; Q.Q = FRotator::ZeroRotator; Q.Spin = FRotator(0, 0, 900); Q.Life = .75f; Q.Age = Late; Q.Size = .62f; Q.Print = TEXT("Smile"); Q.To = To; Q.By = By; Flying.Add(Q);
    if (By != To && Mode->Karts.IsValidIndex(By) && Mode->Mine(*Mode->Karts[By])) { FItemEvent E; E.Kind = FItemEvent::Other; E.Kart = uint8(By); E.Target = int8(To); E.Extra = Thrown; E.A = float(From.X); E.B = float(From.Y); E.C = float(From.Z); Mode->Tell(E); }
}
/** The sticker is on. Everybody sees it on the back of the kart, and the driver sees rather more of it. */
void ANaNach::Stick(int32 I)
{
    AKart& K = *Mode->Karts[I]; Worn[I] = 14; const FVector P = K.Sim.Pose.P; Mode->Audio->Play(TEXT("Splat"), P, K.bPlayer ? .6f : .35f, 1.5f); Mode->Effects->Bits(EBit::Confetti, P + FVector(0, 0, .9), K.Sim.V * .2, 14, 2.5f, 1.f, float(P.Z) - .3f);
    if (K.bPlayer) Face = FaceFor; else if (K.Who < 0 && Mode->Mine(K)) K.Sim.V *= .9;   // a computer slows down to read it
}
void ANaNach::Papers(float Dt)
{
    int32 N = 0; const FVector Eye = Mode->Camera ? Mode->Camera->GetActorLocation() / 100. : FVector::ZeroVector;
    for (int32 I = Flying.Num() - 1; I >= 0; --I)
    {
        FPaper& Q = Flying[I]; Q.Age += Dt; if (Q.To >= 0)
        {
            const AKart& K = *Mode->Karts[Q.To]; const float T = FMath::Clamp(Q.Age / Q.Life, 0.f, 1.f); Q.P = FMath::Lerp(Q.From, K.Sim.Pose.P + FVector(0, 0, .8), T) + FVector(0, 0, 1.8 * FMath::Sin(T * PI)); Q.Q = (Eye - Q.P).Rotation(); Q.Q.Roll = Q.Age * 700;
            // Whether it sticks is settled by the game that drives this kart, and it does not stick to anyone in full song.
            if (Q.Age >= Q.Life) { const int32 To = Q.To, By = Q.By; Flying.RemoveAtSwap(I); if (Mode->Mine(K) && Left[To] <= 0 && !K.bDone) { Stick(To); FItemEvent E; E.Kind = FItemEvent::Other; E.Kart = uint8(To); E.By = uint8(By); E.Extra = Landed; Mode->Tell(E); } continue; }
        }
        else { if (Q.Age > Q.Life) { Flying.RemoveAtSwap(I); continue; } if (Q.Tint == FLinearColor::White) { Q.V *= FMath::Exp(-Dt * 1.1f); Q.V.Z = FMath::Max(Q.V.Z - Dt * 6.f, -1.5); Q.V += FVector(FMath::Sin(Q.Age * 7 + I), FMath::Cos(Q.Age * 6 + I * 2), 0) * Dt * 4.; } Q.P += Q.V * Dt; Q.Q += Q.Spin * Dt; }
        if (N >= MaxPaper - 27) continue; const FVector4f* R = Rects.Find(Q.Print); const float Fade = FMath::Min(1.f, (Q.Life - Q.Age) * 4); if (R) Print(Paper, N++, Q.Print, FTransform(Q.Q, Q.P * 100., FVector(1, Q.Size * Fade, Q.Size * Fade * R->W / R->Z)), Q.Tint, Q.To >= 0 || Q.Tint != FLinearColor::White ? .4f : .06f);
    }
    for (int32 I = 0; I < Worn.Num(); ++I) if (Worn[I] > 0 && N < MaxPaper - 18) { const FTransform K = Mode->Karts[I]->GetActorTransform(); const float S = .40f * FMath::Min(1.f, Worn[I] * 3); Print(Paper, N++, TEXT("Smile"), FTransform(FRotator(0, 180, 8), FVector(-101, 17, 40), FVector(1, S, S)) * K); }
    for (; N < MaxPaper - 18; ++N) Paper->UpdateInstanceTransform(N, Away, true, false, true); Paper->MarkRenderStateDirty();
}
void ANaNach::Sayings(float Dt)
{
    AKart* Me = Mode->Player(); ARaceSound* A = Mode->Audio;
    // While somebody is talking to heaven the music has the manners to lower itself.
    if (Dip > 0 && (Dip -= Dt) <= 0 && A->MusicLevel == DipTo) A->MusicLevel = DipFrom;
    if (Mode->Phase != EPhase::Race || Me->bDone) return; auto Hush = [&](float For) { if (Dip > 0) { Dip = FMath::Max(Dip, For); return; } DipFrom = A->MusicLevel; A->MusicLevel = DipTo = DipFrom * .22f; Dip = For; };
    if (Talk > 0 && !bTalked && Me->Along > Talk - 62 && Me->Along < Talk) { bTalked = true; Sentence = (Sentence + 1) % UE_ARRAY_COUNT(Sea); Hush(4.2f); A->Flat(*FString::Printf(TEXT("NaNach_Sea_%d"), Sentence), 1.15f); Caption(TEXT("A man, alone with the sea"), Sea[Sentence], 5.2f); }
    if (Span > 0 && !bBridge && Me->Along > Span - 70 && Me->Along < Span) { bBridge = true; if (Full(Mode->PlayerAt) <= 0) { Hush(3.2f); A->Flat(TEXT("NaNach_Bridge"), 1.f); } Caption(TEXT("Rabbi Nachman of Breslov"), TEXT("The whole world is a very narrow bridge. The main thing is not to be afraid."), 5.f); }
    LastFor = Me->Rank >= Mode->Karts.Num() && Mode->Karts.Num() > 2 && Mode->Clock() > 25 ? LastFor + Dt : 0; if (LastFor > 7 && !bDespair && Said <= 0 && Me->Along < Mode->Course().Length - 200) { bDespair = true; Hush(3.f); A->Flat(TEXT("NaNach_NoDespair"), 1.05f); Caption(TEXT("Ein ye'ush ba'olam klal!"), TEXT("There is no despair in the world at all. Not even in last place."), 5.f); }
}
void ANaNach::Heard(const FItemEvent& E, float Late)
{
    if (!Mode || !bRacing || !Left.IsValidIndex(E.Kart)) return; if (E.Extra == Began) Go(E.Kart, Late); else if (E.Extra == Thrown) Throw(E.Kart, E.Target, FVector(E.A, E.B, E.C), FMath::Min(Late, .6f)); else if (E.Extra == Landed) Stick(E.Kart);
}
