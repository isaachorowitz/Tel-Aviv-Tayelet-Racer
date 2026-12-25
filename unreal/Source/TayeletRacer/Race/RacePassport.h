#pragma once
#include "CoreMinimal.h"
#include "RaceSeries.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"

namespace Race
{
    // Local records use integer milliseconds. No device ID, network call or cross-device ranking.
    struct FPassport
    {
        static constexpr int32 Count = 10;
        int32 Best[Count*2]{}, Finishes = 0, Wins = 0, Stamps = 0, LastDay = -1;
        int32 XP = 0, Paint = 0, Outfit = 0, Plate = 0, Week = -1, Weekly = 0, Badges = 0, Festivals = 0, LastXP = 0;
        bool bImproved = false, bStamped = false, bSaved = true, bGhost = true;
        static int32 Day() { return int32(FDateTime::UtcNow().ToUnixTimestamp() / 86400); }
        static int32 Daily(int32 Today) { return Today % Count; }
        static int32 Event()
        {
            // Civil dates in UTC. The festival cup spans the entire holiday.
            const auto D=FDateTime::UtcNow();
            const int32 Date=D.GetYear()*10000+D.GetMonth()*100+D.GetDay();
            if ((Date>=20261204 && Date<=20261212) || (Date>=20271224 && Date<=20280101) || (Date>=20281212 && Date<=20281220)) return 1;
            if ((Date>=20270322 && Date<=20270324) || (Date>=20280311 && Date<=20280313)) return 2;
            return 0;
        }
        static int32 WeekOf(int32 Today) { return (Today+3)/7; }
        void RestoreClub(int32 ClubXP)
        {
            const int32 Floor=Series::GarageFloor(ClubXP);
            if (Floor>XP) { XP=Floor; Save(); }
        }
        int32 Level() const { return 1 + XP / 250; }
        int32 Unlocked() const { return FMath::Min(Level()-1, 3); }
        int32 Style() const { return Paint + 4 * Outfit + 16 * Plate; }
        int32 Record(int32 Track, bool Items) const { return Track >= 0 && Track < Count ? Best[2*Track+int32(Items)] : 0; }
        static FString Path(int32 Version = 2) { return FPaths::ProjectSavedDir() / FString::Printf(TEXT("race-passport-v%d.dat"),Version); }
        void Load()
        {
            FString Data;
            const bool Legacy = !FFileHelper::LoadFileToString(Data, *Path());
            if (Legacy && !FFileHelper::LoadFileToString(Data, *Path(1))) return;
            TArray<FString> Fields;
            Data.ParseIntoArrayWS(Fields);
            if (Fields.Num() != (Legacy ? 12 : 13 + Count * 2)) return;
            TArray<int32> V;
            for (const FString& Field : Fields) {
                if (Field.Len()>9 || !Field.IsNumeric() || FCString::Atoi(*Field)<0) return;
                V.Add(FCString::Atoi(*Field));
            }
            Finishes=V[0]; Wins=V[1]; Stamps=V[2]; LastDay=V[3];
            for (int32 I=0; I<(Legacy ? 8 : Count*2); ++I) Best[I]=V[4+I];
            if (Legacy) { XP=FMath::Min(1000000,Finishes)*100; return; }
            const int32 B=4+Count*2;
            XP=V[B]; Paint=FMath::Min(Unlocked(),V[B+1]); Outfit=FMath::Min(Unlocked(),V[B+2]); Plate=FMath::Min(Unlocked(),V[B+3]);
            Week=V[B+4]; Weekly=V[B+5]; Badges=V[B+6]; Festivals=V[B+7]; bGhost=V[B+8]!=0;
        }
        void Finish(int32 Track, bool Items, int32 Ms, int32 Place, int32 Today, int32 Feats=0, int32 Event=0)
        {
            if (Track < 0 || Track >= Count || Ms <= 0 || Place <= 0) return;
            ++Finishes;
            if (Place == 1) ++Wins;
            int32& Time = Best[2 * Track + int32(Items)];
            bImproved = !Time || Ms < Time;
            if (bImproved) Time = Ms;
            bStamped = Daily(Today) == Track && Today > LastDay;
            if (bStamped) { ++Stamps; LastDay = Today; }
            if (WeekOf(Today)!=Week) { Week=WeekOf(Today); Weekly=0; }
            const bool Completed=Weekly==((1<<Count)-1);
            Weekly |= 1 << Track;
            const int32 New = Feats & ~Badges;
            Badges |= Feats;
            LastXP=100+(Place==1 ? 50 : 0)+(bStamped ? 100 : 0)+(bImproved ? 25 : 0)+
                (New ? 50 : 0)+(Weekly==((1<<Count)-1) && !Completed ? 250 : 0);
            if (Weekly==((1<<Count)-1)) Badges |= 1024;
            if (Event && !(Festivals & Event)) { Festivals |= Event; LastXP+=200; }
            XP=FMath::Min(XP+LastXP,999999999);
        }
        void Save()
        {
            FString Data = FString::Printf(TEXT("%d %d %d %d"), Finishes,Wins,Stamps,FMath::Max(0,LastDay));
            for (int32 V : Best) Data += FString::Printf(TEXT(" %d"), V);
            Data += FString::Printf(TEXT(" %d %d %d %d %d %d %d %d %d"),XP,Paint,Outfit,Plate,FMath::Max(0,Week),Weekly,Badges,Festivals,int32(bGhost));
            bSaved = FFileHelper::SaveStringToFile(Data, *Path());
        }
    };
}
