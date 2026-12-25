#pragma once
#include "CoreMinimal.h"
#include "Fonts/SlateFontInfo.h"
#include "Net.h"
#include "Widgets/SCompoundWidget.h"

class ARaceMode; class AKart; struct FSlateBrush; struct FRaceSetup;

/** Everything drawn over the race: menu, room, countdown, race readout, pause, results and the picture card. Laid out on a 1920 by 1080 page. The screens for racing with other people are in Lobby.cpp. */
class SRaceHud : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SRaceHud) {} SLATE_ARGUMENT(ARaceMode*, Mode) SLATE_END_ARGS()
    void Construct(const FArguments& A);
    void Forget() { Mode = nullptr; }
    void Press(int32 R, int32 C) { Act(R, C); }
    /** A line at the bottom left for three seconds, such as the name of a radio station. */
    /** Somebody came into the race that is on. */
    void Joined(const AKart& K);
    /** What to press for this, on what the player is holding: the letter on their own keyboard, or the button on their pad. */
    FString KeyFor(TCHAR Letter) const;
    void Note(const FString& Big, const FString& Small) { NoteBig = Big; NoteSmall = Small; NoteLeft = 3; }
    virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& Geo, const FSlateRect& Cull, FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool bEnabled) const override;
    virtual void Tick(const FGeometry& Geo, const double Now, const float Dt) override;
    virtual FReply OnTouchStarted(const FGeometry& Geo, const FPointerEvent& E) override { return OnMouseButtonDown(Geo, E); }
    virtual FReply OnMouseButtonDown(const FGeometry& Geo, const FPointerEvent& E) override;
    virtual FReply OnMouseMove(const FGeometry& Geo, const FPointerEvent& E) override;
    virtual FReply OnKeyDown(const FGeometry& Geo, const FKeyEvent& E) override;
    virtual FReply OnKeyChar(const FGeometry& Geo, const FCharacterEvent& E) override;
    virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(1920, 1080); }
    virtual bool SupportsKeyboardFocus() const override { return bTyping || Screen() == Friends; }
private:
    enum : int32 { Racing, MainMenu, Paused, Table, Picture, Friends, Lobby, Joining, Trouble };
    struct FHot { FSlateRect R; int32 Row, Choice; };
    struct FPage;
    bool bGarage=false;
    void Garage(FPage& P) const;
    void Menu(FPage& P) const; void Race(FPage& P) const; void PauseCard(FPage& P) const; void Results(FPage& P) const; void Card(FPage& P) const; void TallCard(FPage& P) const; void Logo(FPage& P, float X, float Y, float Px) const; void Mess(FPage& P) const; void Keys(FPage& P, float X, float Y) const;
    /** The controls along the bottom while driving. Each one goes once the player has used it, and they come back for somebody who is stuck. */
    enum EHint : int32 { Go, Reverse, Steer, Slide, UseItem, Back, HintCount };
    void Hints(FPage& P, float Live) const; void TickHints(float Dt); void Watch(); void Arrow(FPage& P, float X, float Y, float R, int32 Way, const FLinearColor& C) const;
    float Used[HintCount] = {}, HintIn[HintCount] = {}, HintAside = 0; bool bPad = false, bHints = true, bHeld = false; void SetHints(bool b);
    void Act(int32 Row, int32 Choice); void Turn(int32 By); int32 Rows() const; void Refresh();
    int32 Screen() const;
    const FSlateBrush* Pic(const FString& Name) const;
    const FSlateBrush* Portrait(int32 R) const;   // a face, when that driver has one
    // Shared by all screens.
    void Zone(const FPage& P, float X, float Y, float W, float H, int32 R, int32 C = -1) const;
    void Button(FPage& P, float X, float Y, float W, float H, int32 R, const FString& T, float Px, const FLinearColor& Fill, const FLinearColor& Ink) const;
    void Choices(FPage& P, float X, float Y, float W, float H, float Px, int32 R, const TArray<FString>& Names, int32 On) const;
    /** Every course and every racer at once, each a picture to pick. The same two on the main menu and in a room. */
    static constexpr int32 TrackCols = 5, DriverCols = 8;
    void Tracks(FPage& P, float X, float Y, float W, float H, int32 R) const;
    void Drivers(FPage& P, float X, float Y, float W, int32 R) const;
    /** One step with keys or a pad inside whichever of the two has the focus. False at its edge. */
    bool Pace(int32 H, int32 V);
    const FSlateBrush* Photo(const FString& Name, float Rad) const;
    void Face(FPage& P, float X, float Y, float D, int32 Racer, float A = 1, bool bPerson = false) const;
    void Toggle(FPage& P, float X, float Y, float W, float H, bool bOn, const FLinearColor& Off) const;
    void Pill(FPage& P, float Right, float Y, const FString& T, const FLinearColor& Dot, float A = 1) const;
    /** A course where the light is always the same, so there is none to choose. */
    bool Dusk() const; void NoLight(FPage& P, float X, float Y, float W, float H, float Px) const; void Light(FPage& P, float X, float Y, float W, float H, float Px, int32 R) const;
    FString CourseTitle(int32 I) const;
    // The race.
    void Roadside(FPage& P) const;
    void Tags(FPage& P) const; void Schug(FPage& P) const; void Ticket(FPage& P) const;
    // With other people.
    enum class EAsk : uint8 { Quick, Create, Join, Leave, Racer, Name, Ready, Rules, Go, Again };
    void Ask(EAsk What, int32 N = 0, const FString& T = {}, const FRaceSetup* S = nullptr);
    Race::EOnline Link() const; const Race::FRoom& Room() const; const FString& Why() const; int32 Lag() const;
    bool Online() const { const auto L = Link(); return L != Race::EOnline::Off && L != Race::EOnline::Lost; }
    void Home(); void Number(int32 Digit); void Enter(const FString& Words); void Paste(); void Name(bool bKeep); void Letter(TCHAR C);
    void ActRoom(int32 Screen, int32 R, int32 C); void TurnRoom(int32 By); int32 First(int32 Screen) const; int32 Beside(int32 X, int32 Y) const; void TickRoom(float Dt, int32 S); void Focus(bool b);
    void FriendsPage(FPage& P) const; void LobbyPage(FPage& P) const; void JoiningPage(FPage& P) const; void TroublePage(FPage& P) const; void Backdrop(FPage& P, float W) const;
    /** The pretend room behind -RaceFakeRoom, and the walk through every screen behind -RaceFakeTour. */
    struct FFake; TSharedPtr<FFake> Fake; void Pretend(float Dt); void Walk();
    ARaceMode* Mode = nullptr; int32 OverRow = -1, Over = -1;   // the picture under the pointer
    int32 Row = 0, Was = -1; uint64 Read = 0; float Since = 0, Tapped = 0, Saved = 0, CardAt = 0; bool bCard = false, bStick = false; int32 LastRank = 0; float RankPop = 0; FString Beach; float ZoneAt = 0;
    FString NoteBig, NoteSmall; float NoteLeft = 0; FVector2D MouseWas = FVector2D::ZeroVector; float MouseLeft = 0;
    int32 LastBeans = 0; float BeanPop = 0, SchugLong = 0, SchugAge = 0, TicketAge = 0, Poor = 0;
    bool bFriends = false, bTyping = false, bSat = false, bAgain = false, bPasting = false; FString Code, Typed, Last, Hint; EAsk Asked = EAsk::Leave; float Copied = 0; int32 Told[4] = {-1, -1, -1, -1}; float Changed[4] = {};
    mutable TMap<int32, FVector2f> TagAt; mutable TArray<FHot> Hot; mutable TMap<FString, TSharedPtr<FSlateBrush>> Pics;
};
