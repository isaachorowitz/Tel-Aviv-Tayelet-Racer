#include "Hands.h"
#include <cassert>
#include <cstdio>

int main()
{
    using namespace Race;
    FKartSim Kart;
    Kart.T.bArcade = true;
    Kart.V = FVector(26, 0, 0);
    for (int Hz : {30, 60, 120})
    {
        FHands Hands;
        FFingers F;
        F.Stick = .09f;
        const float Dt = 1.f / Hz;
        assert(Hands.Read(F, Kart, Dt).Steer == 0);
        F.Keys = 1;
        int Half = 0;
        for (int I = 1; I <= Hz; ++I)
        {
            float Angle = Hands.Read(F, Kart, Dt).Steer;
            if (!Half && Angle >= .31f) Half = I;
            assert(Angle <= .621f);
        }
        F.Keys = -1;
        int Reverse = 0;
        while (Hands.Read(F, Kart, Dt).Steer >= 0 && Reverse < Hz) ++Reverse;
        std::printf("%d Hz: half lock %.1f ms, reverse %.1f ms\n", Hz, 1000.f * Half / Hz, (Reverse+1) * 1000.f / Hz);
        assert(Half > 0 && 1000 * Half <= 150 * Hz);
        assert(Reverse < Hz / 10);
    }
}
