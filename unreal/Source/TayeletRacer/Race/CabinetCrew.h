#pragma once
#include "CoreMinimal.h"
#include "Components/PoseableMeshComponent.h"
#include "Engine/SkeletalMesh.h"

namespace Race::Crew
{
    // The four partners in the bus. Ride coordinates in cm. The two in front have both
    // hands on the driver's wheel. The two behind reach for it over the driver's shoulders and
    // point the way with the other hand, each a different way.
    struct FPartner
    {
        const TCHAR* Cast;
        FVector Seat;
        double Turn, Lean;        // degrees: turned to the right, bent forward
        double Rim, Outer;        // places on the wheel in degrees from the top; no Outer means that hand points
        FVector Point, Foot;      // where the free hand goes, and the feet
    };
    inline constexpr int32 Count = 4;
    inline const FPartner& Partner(int32 I)
    {
        static const FPartner All[Count] = {
            {TEXT("Tourist"), {3,-37,72},  30, 12, -132, -40, {}, {62,-32,41}},
            {TEXT("Linen"),   {3, 37,72}, -30, 12,  132,  40, {}, {62, 32,41}},
            {TEXT("Retiree"), {-54,-29,66},   6, 30,  -30, 0, {-20,-112,150}, {-24,-29,41}},
            {TEXT("Jogger"),  {-54, 30,66},  -6, 30,   30, 0, {-66,  92,166}, {-24, 30,41}}
        };
        return All[I];
    }

    /** Seats a cast mesh once. Nothing here runs again while the race is on. */
    inline void Sit(UPoseableMeshComponent& C, const FPartner& Who, const FVector& Wheel, const FQuat& Column, double Radius)
    {
        const auto* Mesh = CastChecked<USkeletalMesh>(C.GetSkinnedAsset());
        const auto& Rig = Mesh->GetRefSkeleton();
        TArray<FTransform> Pose;
        for (int32 I = 0; I < Rig.GetNum(); ++I) Pose.Add(FTransform(Mesh->GetComposedRefPoseMatrix(I)));
        auto Bone = [&](const FString& Name) { return Rig.FindBoneIndex(FName(*Name)); };
        auto At = [&](int32 I) { return Pose[I].GetLocation(); };
        // Turns a bone and everything that hangs from it.
        auto Swing = [&](int32 Root, const FQuat& Q) {
            if (Root == INDEX_NONE) return;
            const FVector Pivot = At(Root);
            for (int32 I = Root; I < Rig.GetNum(); ++I) if (I == Root || Rig.BoneIsChildOf(I, Root))
            {
                Pose[I].SetLocation(Pivot + Q.RotateVector(At(I) - Pivot));
                Pose[I].SetRotation((Q * Pose[I].GetRotation()).GetNormalized());
            }
        };
        const int32 Pelvis = Bone(TEXT("pelvis"));
        if (Pelvis == INDEX_NONE) return;
        const FQuat Facing = FRotator(0, Who.Turn - 90, 0).Quaternion();
        const FVector Hip = At(Pelvis);
        // The parent sits at the hips, so that rocking it rocks the whole person.
        C.SetRelativeLocationAndRotation(-Facing.RotateVector(Hip), Facing);
        auto Local = [&](const FVector& Ride) { return Hip + Facing.UnrotateVector(Ride - Who.Seat); };
        const FVector X(1, 0, 0);   // component space: +Y is forward, +X is the left hand
        Swing(Bone(TEXT("spine_01")), FQuat(X, FMath::DegreesToRadians(-Who.Lean)));
        Swing(Bone(TEXT("neck_01")), FQuat(X, FMath::DegreesToRadians(Who.Lean * .7)));
        auto Limb = [&](int32 A, int32 B, int32 End, const FVector& Goal, const FVector& Pole) {
            if (A == INDEX_NONE || B == INDEX_NONE || End == INDEX_NONE) return;
            const FVector S = At(A);
            const double L = (At(B) - S).Size(), M = (At(End) - At(B)).Size();
            const FVector To = (Goal - S).GetSafeNormal();
            const double D = FMath::Clamp((Goal - S).Size(), FMath::Abs(L - M) + 1., L + M - .5);
            const double Along = (L * L - M * M + D * D) / (2 * D);
            const FVector Bend = FVector::VectorPlaneProject(Pole, To).GetSafeNormal();
            const FVector Joint = S + To * Along + Bend * FMath::Sqrt(FMath::Max(L * L - Along * Along, 0.));
            Swing(A, FQuat::FindBetweenVectors(At(B) - S, Joint - S));
            Swing(B, FQuat::FindBetweenVectors(At(End) - At(B), S + To * D - At(B)));
        };
        for (int32 Sign : {1, -1})
        {
            auto L = [&](const TCHAR* Name) { return Bone(FString(Name) + (Sign > 0 ? TEXT("_l") : TEXT("_r"))); };
            Limb(L(TEXT("thigh")), L(TEXT("calf")), L(TEXT("foot")),
                Local(Who.Foot + Facing.RotateVector(FVector(Sign * 10., 0, 0))), FVector(Sign * .2, 1, .35));
            // The soles stay flat on the floor.
            if (const int32 Sole = L(TEXT("foot")); Sole != INDEX_NONE)
                Swing(Sole, FTransform(Mesh->GetComposedRefPoseMatrix(Sole)).GetRotation() * Pose[Sole].GetRotation().Inverse());
            const int32 Upper = L(TEXT("upperarm")), Hand = L(TEXT("hand")), Middle = L(TEXT("middle_01"));
            if (Upper == INDEX_NONE || Hand == INDEX_NONE) continue;
            // The hand on the driver's side always goes for the wheel.
            const bool Inner = (Who.Seat.Y < 0) == (Sign < 0), Holds = Inner || Who.Outer != 0;
            const double Angle = FMath::DegreesToRadians(Inner ? Who.Rim : Who.Outer);
            const FVector Rim = Wheel + Column.RotateVector(FVector(0, Radius * FMath::Sin(Angle), Radius * FMath::Cos(Angle)));
            // From the second row the only way to the wheel is over the driver's shoulder.
            const bool Over = Holds && Who.Outer == 0;
            FVector Goal = Local(Over ? FVector(14, FMath::Sign(Who.Seat.Y) * 21, 149) : Holds ? Rim : Who.Point);
            const double Palm = Middle == INDEX_NONE ? 8. : (At(Middle) - At(Hand)).Size() * .85;
            if (Holds) Goal -= (Goal - At(Upper)).GetSafeNormal() * Palm;
            Limb(Upper, L(TEXT("lowerarm")), Hand, Goal, FVector(Sign * .85, -.15, -1));
            if (Middle == INDEX_NONE) continue;
            // Lay the hand along the forearm, then close it: all fingers on the wheel, all but the first when pointing.
            const FVector Arm = (At(Hand) - At(L(TEXT("lowerarm")))).GetSafeNormal();
            Swing(Hand, FQuat::FindBetweenVectors(At(Middle) - At(Hand), Arm));
            const FVector Curl = FVector::CrossProduct(Arm, FVector(0, 0, -1)).GetSafeNormal();
            for (const TCHAR* Digit : {TEXT("index"), TEXT("middle"), TEXT("ring"), TEXT("pinky")})
            {
                if (!Holds && (FCString::Strcmp(Digit, TEXT("index")) == 0 || L(TEXT("index_01")) == INDEX_NONE)) continue;
                for (int32 K = 1; K < 4; ++K) Swing(L(*FString::Printf(TEXT("%s_0%d"), Digit, K)), FQuat(Curl, FMath::DegreesToRadians(Over ? 14. : Holds ? 42. : 62.)));
            }
        }
        for (int32 I = 0; I < Rig.GetNum(); ++I) C.SetBoneTransformByName(Rig.GetBoneName(I), Pose[I], EBoneSpaces::ComponentSpace);
        C.RefreshBoneTransforms();
    }
}
