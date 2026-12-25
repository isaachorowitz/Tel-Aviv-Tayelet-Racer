#pragma once
#include "CoreMinimal.h"

class IWebSocket; class AKart; class ARaceMode; struct FRaceSetup;

/**
 * Racing against other people. The wire format is in docs/multiplayer.md.
 * Every game drives its own kart and is the only judge of what happens to it; the host's game also drives the computer rivals.
 * Everybody else's karts are shown from what their owners send. A small room on the website passes the messages on and keeps the clock.
 */
namespace Race
{
    inline constexpr int32 NetVersion = 2, MaxSeats = 8;
    enum class EOnline : uint8 { Off, Joining, Lobby, Racing, Results, Lost };

    struct FSeat { int32 Seat = -1, Racer = 0; FString Name; bool bReady = false, bAway = false; };
    /** One kart on the grid. Its place in the list is the kart's index in every player's game. Seat -1 is a computer rival, driven by the host. */
    struct FGridSlot { int32 Seat = -1, Racer = 0; FString Name; int32 Style = 0; };

    /** Something that happened in the food fight. Sent as it stands, so keep it at 28 bytes and plain. */
    struct FItemEvent
    {
        enum EKind : uint8 { Use, Hit, Box, Grab, Horn, Other };
        uint8 Kind = Use;
        uint8 Kart = 0;       // who used it, was hit, or picked it up
        uint8 By = 255;       // who threw what hit them
        uint8 Item = 0;       // EItem
        uint16 Id = 0;        // the thing itself: unique in a race, made by ABalagan::NewId for things thrown, the box number for boxes, for Grab the run of chickpeas, or 0xFFFF for a shower
        int8 Target = -1;     // the kart being chased
        uint8 Extra = 0;      // free for the item's own use
        float A = 0, B = 0, C = 0, D = 0, E = 0;   // for Use: along, side, speed, random seed as a number, free
    };
    static_assert(sizeof(FItemEvent) == 28);

    struct FRoom
    {
        FString Code; bool bPublic = false; int32 Host = -1, You = -1; TArray<FSeat> Seats;
        /** Seconds until the race starts by itself. Below zero: the host decides. */
        float StartsIn = -1;
        /** A race is on that this player joined too late for. */
        bool bRaceOn = false;
        const FSeat* Me() const { return Seats.FindByPredicate([this](const FSeat& S) { return S.Seat == You; }); }
        bool bHost() const { return You >= 0 && You == Host; }
    };

    class FNet
    {
    public:
        explicit FNet(ARaceMode& InMode);
        ~FNet();

        // For the screens.
        EOnline State() const { return Now; }
        bool Online() const { return Now != EOnline::Off && Now != EOnline::Lost; }
        const FRoom& Room() const { return Here; }
        /** Why the last attempt ended, in words for the player. Empty while all is well. */
        const FString& Trouble() const { return Why; }
        /** Round trip to the room in milliseconds, 0 before the first answer. */
        int32 Ping() const { return Trip; }
        void Quick();
        void Create();
        void Join(const FString& Code);
        void Leave();
        void SetRacer(int32 Racer);
        void SetName(const FString& Name);
        void SetReady(bool b);
        /** Host only: course, mode, light and rivals for everyone. */
        void SetRules(const FRaceSetup& S);
        /** Host only. */
        void Go();
        /** From the results back to the same room. */
        void Again();
        FString MyName() const { return Name; }
        FString InviteLink() const;

        // For the race.
        void Step(float Dt);
        /** True when this game decides what happens to the kart: always when racing alone. */
        bool Mine(const AKart& K) const;
        void Tell(const FItemEvent& E);
        void Finished(int32 Kart, float Seconds, int32 Landed);
        /** Seconds since the start signal by the room's clock. Negative before it. */
        double RaceTime() const;
        const TArray<FGridSlot>& Grid() const { return Slots; }
        /** Whether news of another game's kart is recent enough to show it by. When it is not, the kart drives itself for a moment. */
        bool Fresh(int32 Kart) const;
        /** Draws another game's kart toward where its owner has it by now. At is the race time of this step. */
        void Follow(AKart& K, int32 Kart, double At, float Dt) const;
        /** Sends this game's karts, 15 times a second. At is the race time they are at. */
        void Report(double At);

    private:
        friend class ::ARaceMode;
        struct FImpl; friend struct FImpl; TUniquePtr<FImpl> Do;
        ARaceMode& Mode; EOnline Now = EOnline::Off; FRoom Here; FString Why, Name; int32 Trip = 0; TArray<FGridSlot> Slots;
    };
}
