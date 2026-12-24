#pragma once
#include "CoreMinimal.h"
#include "KartSim.h"

/** Between the player's fingers and the kart: how keys and a stick become steering, and what a held slide earns. Nothing here knows the world, so scripts/race/feel can test it alone. */
namespace Race
{
    struct FFingers { float Keys = 0, Stick = 0, Gas = 0, Stop = 0; bool bSlide = false; };   // Keys is -1, 0 or 1

    struct FHands
    {
        float Wheel = 0;
        bool bWasSlide = false;
        FKartInput Read(const FFingers& F, const FKartSim& Kart, float Dt);
        /** Slide holds charge in weighted seconds. Returns the boost duration on release. */
        static float Release(float& Slide, FKartSim& Kart, float Bump, float Dt);
        /** Completed stages and progress toward the next, full at stage three. */
        static int32 Stage(float Slide, float& Progress);
    };
}
