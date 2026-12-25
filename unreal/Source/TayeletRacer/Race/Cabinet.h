#pragma once

namespace Race::Cabinet
{
    // Stable save, ghost and network IDs. Keep in sync with site/src/roster.ts.
    enum { Bus=16, Podium, Defectors, Solo, Patrol, Lost, Count };
    constexpr bool Has(int Id) { return Id>=Bus && Id<Count; }
    constexpr float DropAt(int Index) { return .125f + Index*.15f; }
    constexpr bool Speech(int Id,int Rank,bool Finished)
    {
        return Finished && Id==Podium && Rank==2;
    }
}
