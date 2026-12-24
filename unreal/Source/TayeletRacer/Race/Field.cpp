#include "Field.h"
#include "Course.h"

void Race::FField::Lay(const FCourse& C, int32 Seed)
{
    Beans.Reset(); Runs.Reset(); Showers.Reset(); FRandomStream R(Seed);
    auto Run = [&](float A, int32 N, float Gap, bool bGoldLast, TFunctionRef<float(int32, const FSpot&)> Side)
    {
        Runs.Add({A, A + Gap * (N - 1), Beans.Num(), N});
        for (int32 I = 0; I < N; ++I)
        {
            const FSpot X = C.At(A + Gap * I); const float Room = X.Half - .6f; FBean B; B.Along = A + Gap * I; B.Side = FMath::Clamp(Side(I, X), -Room, Room);
            B.P = X.P + X.Right * B.Side + FVector(0, 0, .40); B.bGold = bGoldLast && I == N - 1; Beans.Add(B);
        }
    };
    int32 Leg = 0; const int32 Wet = FMath::Abs(Seed) % 3;
    // The coolers stand every 165 metres from 130, with a second row 20 metres on. Three places between each pair hold a run, a shower or nothing.
    for (float From = -35; From < C.Length - 120; From += 165, ++Leg) for (float Off : {42.f, 84.f, 126.f})
    {
        const float A = From + Off, Pick = R.FRand(), Turn = R.FRand(); const float Sign = R.FRand() < .5f ? -1.f : 1.f;
        if (A < 60 || A > C.Length - 70) continue;
        if (Off == 84.f && Leg % 3 == Wet) { const FSpot X = C.At(A); FShower S; S.Along = A; S.Sign = Sign; S.Side = Sign * (X.Half - 1.55f); S.P = X.P + X.Right * Sign * (X.Half + .12f); Showers.Add(S); continue; }
        if (Pick < .40f) Run(A, 5, 2.7f, Pick < .07f, [](int32, const FSpot& X) { return X.Line; });                                                            // the good line
        else if (Pick < .64f) Run(A, 7, 2.5f, false, [&](int32 I, const FSpot& X) { return Sign * (X.Half - 1.f) * .62f * FMath::Sin(Turn * 1.5f + I * .52f); });   // a curve across the road
        else if (Pick < .88f) Run(A, 4, 2.9f, true, [&](int32, const FSpot& X) { return Sign * X.Half; });                                                      // by the barrier, with a golden one at the end
    }
}
