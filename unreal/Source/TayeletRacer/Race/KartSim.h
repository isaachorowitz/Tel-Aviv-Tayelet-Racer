#pragma once
#include "CoreMinimal.h"

/** Go-kart rigid body on four stiff corners. SI units in Unreal's axes: X forward, Y right, Z up. */
namespace Race
{
    enum class ESurface : uint8 { Asphalt, Paving, Track, Wood, Grass, Sand, Water, Slick, Count };

    struct FGrip { float Mu; float Roll; float Rough; };
    inline const FGrip& GripOf(ESurface S)
    {
        static const FGrip Table[] = {
            {1.58f, .016f, .0006f}, {1.42f, .018f, .0016f}, {1.50f, .017f, .0008f}, {1.12f, .024f, .0040f},
            { .82f, .085f, .0090f}, { .66f, .190f, .0110f}, { .55f, .400f, .0040f}, { .13f, .010f, .0004f}};
        return Table[FMath::Min<int32>(int32(S), int32(ESurface::Count) - 1)];
    }

    struct FKartTune
    {
        float Mass = 168.f;
        FVector Inertia{13.5, 25., 29.};      // roll, pitch, yaw
        float Front = .60f, Rear = .45f;       // axle distances from the centre of mass
        float TrackF = .55f, TrackR = .61f;    // half tracks
        float RadiusF = .135f, RadiusR = .150f;
        float Centre = .270f;                  // centre of mass above the ground
        float Spring = 34000.f, Damper = 1250.f;
        float Power = 20500.f, Tractive = 1500.f, TopSpeed = 31.5f;
        float BrakeForce = 2000.f, BrakeRear = .54f;
        float Drag = .52f;                     // half rho Cd A
        float Lock = .47f;                     // steering lock in radians
        float Grip = 1.f;
        float Assist = .55f;                   // 0 raw, 1 very forgiving
    };

    struct FKartInput { float Steer = 0, Throttle = 0, Brake = 0; bool Hand = false; };

    struct FContact
    {
        bool bHit = false;
        FVector Point = FVector::ZeroVector, Normal = FVector::UpVector;
        ESurface Surface = ESurface::Asphalt;
    };

    struct FWheel
    {
        FVector Hub = FVector::ZeroVector;     // world
        float Load = 0, Spin = 0, Angle = 0, Drop = 0, Slip = 0, Side = 0, Steer = 0;
        bool bGround = false;
        ESurface Surface = ESurface::Asphalt;
    };

    struct FPose { FVector P = FVector::ZeroVector; FQuat Q = FQuat::Identity; };

    struct FKartSim
    {
        FKartTune T;
        FPose Pose, Last;
        FVector V = FVector::ZeroVector, W = FVector::ZeroVector;   // world velocities
        FWheel Wheel[4];                                             // FL FR RL RR
        float SteerAngle = 0, Boost = 0, SpinOut = 0, SpinLeft = 0, Rpm = 0, Accel = 0;
        FVector G = FVector::ZeroVector;                             // smoothed body acceleration, in g
        FVector Mount(int32 I) const;
        void Place(const FVector& Ground, float Yaw);
        void Step(float Dt, const FKartInput& In, const FContact (&Contact)[4]);
        void Impulse(const FVector& J, const FVector& At, float Twist = 1.f);
        float Forward() const { return float(FVector::DotProduct(V, Pose.Q.GetForwardVector())); }
        float SlipAngle() const;
        bool Airborne() const { return !Wheel[0].bGround && !Wheel[1].bGround && !Wheel[2].bGround && !Wheel[3].bGround; }
    private:
        float RearSpin = 0;
        double Clock = 0;
    };
}
