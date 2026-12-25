#pragma once

// One row per placement. Day numbers are UTC days since the Unix epoch.
// A blank partner is an unbooked slot. Only build-time text and colors are accepted.
namespace Race::Series
{
    // Keep the six survey stations stable for bookings and ghost comparisons.
    constexpr float Station(int Slot) { return .10f + Slot * .158f; }
    constexpr bool Allowed(bool Jerusalem, float Meters) {
        return !Jerusalem || (Meters > 266 && (Meters < 780 || Meters > 970));
    }
    // All distances are in metres from the centerline. The footing and the
    // entire panel must be beyond the shoulder, even in a reverse view.
    constexpr int Verge(int Course, int Slot) {
        return Course==4 && (Slot==3 || Slot==4) ? -1 : Slot%2 ? -1 : 1;
    }
    constexpr float Edge(float Half) { return Half + .8f; }
    constexpr float Width = 6.4f;
    enum class FFace { Blank, Baba, Partner };
    constexpr FFace Face(int Slot, bool Booked) {
        return Booked ? FFace::Partner :
            (Slot == 0 || Slot == 3 || Slot == 4) ? FFace::Baba : FFace::Blank;
    }
    struct FBooking {
        int Course, FirstDay, LastDay;
        unsigned Slots; // bit 0 is the first board on the course
        const TCHAR* Partner;
        const TCHAR* Contact;
        unsigned Color;
        bool Daily, RaceNight;
        constexpr bool Matches(int Track,int Day,int Slot) const {
            return Partner[0] && Course==Track && Day>=FirstDay && Day<=LastDay &&
                Slot>=0 && Slot<6 && (Slots & (1u<<Slot));
        }
    };
    inline constexpr FBooking Bookings[] = {
        {0,0,0,0,TEXT(""),TEXT(""),0,false,false}
    };
    inline const FBooking* Find(int Track,int Day,int Slot) {
        for (const auto& B:Bookings) if (B.Matches(Track,Day,Slot)) return &B;
        return nullptr;
    }
    // Club grants 10 per accepted run. Map it to the base 100 garage XP.
    // Never add the two totals, since they may describe the very same runs.
    constexpr int GarageFloor(int ClubXP) {
        return ClubXP<=0 ? 0 : ClubXP>=75 ? 750 : ClubXP*10;
    }
    constexpr bool Wing(int Racer,int Paint) { return Racer>=0 && Racer<9 && Paint==3; }
}
