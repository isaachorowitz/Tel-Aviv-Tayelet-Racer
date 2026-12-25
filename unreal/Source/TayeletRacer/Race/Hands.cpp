#include "Hands.h"

namespace Race
{
    FKartInput FHands::Read(const FFingers& F, const FKartSim& Kart, float Dt)
    {
        // Keys ramp toward full lock and return faster than they go in, so a tap is a small correction.
        // They are all or nothing, so at speed they wind on more slowly and stop near what the tires can hold. The handbrake gives back the full lock.
        const float Quick = FMath::Clamp((Kart.Forward() - 6.f) / 16.f, 0.f, 1.f), Want = F.Keys * (F.bSlide ? 1.f : FMath::Lerp(1.f, .62f, Quick));
        if (Kart.T.bArcade && (F.bSlide != bWasSlide || F.Keys * Wheel < 0)) Wheel *= .18f;
        bWasSlide = F.bSlide;
        const bool Widen = Kart.T.bArcade && F.bSlide && Kart.SlideDir * Want < 0;
        const float Rate = Want == 0 || Widen ? 7.5f : Want * Wheel < 0 ? 9.f : FMath::Lerp(3.4f, F.bSlide ? 3.4f : 2.35f, Quick); Wheel += FMath::Clamp(Want - Wheel, -Rate * Dt, Rate * Dt);
        float Stick = FMath::Abs(F.Stick) < .11f ? 0.f : (F.Stick - FMath::Sign(F.Stick) * .11f) / .89f; Stick = FMath::Sign(Stick) * FMath::Pow(FMath::Abs(Stick), 1.45f);
        FKartInput In; In.Steer = FMath::Abs(Stick) > .01f ? Stick * (F.bSlide ? 1.f : FMath::Lerp(1.f, .8f, Quick)) : Wheel;
        In.Throttle = F.Gas; In.Brake = F.Stop; In.Hand = F.bSlide; return In;
    }
    int32 FHands::Stage(float Slide, float& Progress)
    {
        constexpr float Marks[] = {0.f, .6f, 1.4f, 2.5f};
        int32 Level = 0;
        while (Level < 3 && Slide >= Marks[Level + 1]) ++Level;
        Progress = Level == 3 ? 1.f : FMath::Max(0.f, Slide - Marks[Level]) / (Marks[Level + 1] - Marks[Level]);
        return Level;
    }
    float FHands::Release(float& Slide, FKartSim& Kart, float Bump, float Dt)
    {
        if (Kart.T.bArcade)
        {
            if (Kart.SpinOut > 0) Kart.CancelSlide();
            else if (Bump >= FKartSim::SlideHit) Kart.CancelSlide(Bump);
            if (Kart.SlideDir)
            {
                const FVector Up = Kart.Pose.Q.GetUpVector();
                const FVector A = Kart.LastTravel - Up * FVector::DotProduct(Up, Kart.LastTravel);
                const FVector B = Kart.V - Up * FVector::DotProduct(Up, Kart.V);
                const float Bend = Kart.SlideDir * float(FMath::Atan2(FVector::DotProduct(Up, FVector::CrossProduct(A, B)), FVector::DotProduct(A, B)));
                Kart.LastTravel = Kart.V;
                if (!Kart.Airborne() && -Kart.SlideDir * Kart.SlipAngle() > .09f)
                    Slide = FMath::Min(2.5f, Slide + FMath::Clamp(Bend * 4.f, 0.f, Dt * (1.12f + .03f * Kart.SlideSteer)));
                return 0;
            }
            if (Kart.Grace > 0 && !Kart.bReleased) return 0;
            constexpr float Seconds[] = {0.f, 1.4f, 2.1f, 2.8f};
            float Progress;
            const float Won = Kart.bReleased ? Seconds[Stage(Slide, Progress)] : 0;
            Kart.bReleased = false;
            Kart.Grace = 0;
            Slide = 0;
            return Won;
        }
        // Hold a slide, let go, get a kick. The longer the slide the bigger the kick.
        const float B = Kart.SlipAngle(), V = Kart.Forward();
        if (FMath::Abs(B) > .11f && V > 7 && !Kart.Airborne() && Kart.SpinOut <= 0 && Bump < 1) { Slide = FMath::Min(Slide + Dt, 2.2f); return 0; }
        const float Won = Slide > .75f && FMath::Abs(B) < .08f && V > 7 ? .35f + Slide * .40f : 0.f; Slide = 0; return Won;
    }
}
