#include "KartSim.h"

namespace Race
{
    static float Curve(float S)
    {
        // Rises steeply, peaks at S = 1 and falls to a sliding level that keeps a drift alive.
        if (S < 1.f) return S * (1.f + .5f * (1.f - S)) * (1.f + .5f * S * (1.f - S));
        return .80f + .20f / (1.f + 1.6f * FMath::Square(S - 1.f));
    }
    FVector FKartSim::Mount(int32 I) const
    {
        const bool F = I < 2;
        return FVector(F ? T.Front : -T.Rear, (I & 1 ? 1. : -1.) * (F ? T.TrackF : T.TrackR), (F ? T.RadiusF : T.RadiusR) - T.Centre);
    }
    void FKartSim::Place(const FVector& Ground, float Yaw)
    {
        Pose.P = Ground + FVector(0, 0, T.Centre - T.Mass * 9.81f / (4.f * T.Spring) + .012);
        Pose.Q = FQuat(FVector::UpVector, Yaw);
        Last = Pose; V = W = G = FVector::ZeroVector; RearSpin = 0; SpinOut = Boost = SteerAngle = 0;
        SlideDir = SlideSteer = AirTime = ContactTime = RubTime = PushSide = 0;
        Grace = Reenter = Settle = Recovery = Counter = 0;
        LastTravel = RoadDir = FVector::ZeroVector;
        bReleased = false;
        for (auto& X : Wheel) { X.Spin = 0; X.Load = 0; }
    }
    float FKartSim::SlipAngle() const
    {
        const FVector L = Pose.Q.UnrotateVector(V);
        return L.X > 3. ? float(FMath::Atan2(L.Y, L.X)) : 0.f;
    }
    void FKartSim::Impulse(const FVector& J, const FVector& At, float Twist)
    {
        const FVector Up = Pose.Q.GetUpVector();
        const FVector Planar = V - Up * FVector::DotProduct(V, Up);
        if (T.bArcade)
        {
            // A brush is harmless. Repeated contact supports the kart and cannot earn a boost.
            if (ContactTime <= 0) RubTime = 0;
            const float Hit = float(J.Size() / T.Mass);
            if (Hit >= 6.f) Recovery = .45f;
            if (RubTime >= .18f) CancelSlide();
            else if (Hit >= SlideHit) CancelSlide(Hit);
            ContactTime = .18f;
            PushSide = float(FMath::Sign(FVector::DotProduct(J, Pose.Q.GetRightVector())));
        }
        V += J / T.Mass;
        if (T.bArcade && Planar.Size() > 5 && J.Size() < .5 * Planar.Size() * T.Mass)
        {
            // A glancing blow redirects more of the kart's momentum than it takes away.
            const FVector Out = V - Up * FVector::DotProduct(V, Up);
            V += Out.GetSafeNormal() * (.75 * FMath::Max(0., Planar.Size() - Out.Size()));
            V += (J - Up * FVector::DotProduct(J, Up)).GetSafeNormal() * FMath::Min(1., J.Size() / T.Mass * .35);
        }
        const FVector L = Pose.Q.UnrotateVector(FVector::CrossProduct(At - Pose.P, J));
        W += Pose.Q.RotateVector(L / T.Inertia) * Twist;
    }
    void FKartSim::CancelSlide(float Hit)
    {
        if (Hit < SlideHit || Hit >= 6.f) Grace = 0;
        else if (SlideDir || bReleased) Grace = .3f;
        SlideDir = 0;
        bReleased = bReleased && Grace > 0;
        Reenter = .65f;
    }
    void FKartSim::Arcade(float Dt, const FKartInput& In, int32 Grounded, FVector& Force, FVector& Torque)
    {
        const FVector Up = Pose.Q.GetUpVector(), Local = Pose.Q.UnrotateVector(V);
        const float Speed = float(Local.Size2D());
        AirTime = Grounded ? 0.f : AirTime + Dt;
        ContactTime = FMath::Max(0.f, ContactTime - Dt);
        Recovery = FMath::Max(0.f, Recovery - Dt);
        if (ContactTime > 0) RubTime += Dt;
        Grace = FMath::Max(0.f, Grace - Dt);
        Reenter = FMath::Max(0.f, Reenter - Dt);
        if (!In.Hand)
        {
            Reenter = 0;
            if (Grace > 0) { bReleased = true; Grace = 0; }
        }
        if (SpinOut > 0 || Speed < 4 || (SlideDir && AirTime > .65f) || Up.Z < .65)
        {
            if (SlideDir || SpinOut > 0) CancelSlide();
            // A pinned kart needs to pivot even when the tires have no rolling speed.
            if (Grounded && SpinOut <= 0 && ContactTime > 0 && Speed < 4 && In.Throttle > .1f)
                Torque += Up * ((In.Steer * 2.8f - FVector::DotProduct(W, Up)) * T.Inertia.Z * 32. - FVector::DotProduct(Torque, Up));
            return;
        }
        if (Local.X < 0 && In.Throttle <= .01f && !SlideDir) return;
        if (!In.Hand)
        {
            if (SlideDir) { bReleased = true; SlideDir = 0; }
        }
        else if (!SlideDir && Reenter <= 0 && Grounded >= 2 && Local.X > 5 && FMath::Abs(In.Steer) > .01f)
        {
            SlideDir = FMath::Sign(In.Steer);
            LastTravel = V;
            // Spend a little forward speed on the hop so repeated hops never help on a straight.
            V += Up * .68f - Pose.Q.GetForwardVector() * .2f;
        }
        SlideSteer = SlideDir * FMath::Clamp(In.Steer, -1.f, 1.f);
        const float Slip = float(FMath::Atan2(Local.Y, Local.X));

        float Grip = 0, Roll = 0;
        for (const auto& X : Wheel) if (X.bGround)
        {
            Grip += GripOf(X.Surface).Mu;
            Roll += GripOf(X.Surface).Roll;
        }
        const float Traction = FMath::Min(1.f, Grip * T.Grip / (1.4f * FMath::Max(1, Grounded)));
        // Turn the path independently of the nose. Keep suspension, grade and vertical velocity.
        const FVector Along = (V - Up * FVector::DotProduct(V, Up)).GetSafeNormal();
        const FVector Across = FVector::CrossProduct(Up, Along);
        const float Lock = FMath::Clamp(24.f / Speed, .8f, 1.3f);
        // Unwind the turn quickly, then hold a nearly straight path.
        Counter = SlideSteer < 0 ? Counter + Dt : 0.f;
        const float Unwind = FMath::Clamp(1.f - Counter / .55f, 0.f, 1.f);
        const float Arc = .5f + (SlideSteer < 0 ? .5f + .32f * Unwind : .43f) * SlideSteer;
        const float Steering = FMath::Clamp(In.Steer * 1.04f, -.67f, .67f);
        float Turn = Traction * Lock * (T.Lock / .47f) * (SlideDir ? SlideDir * Arc : Steering);
        if (!Grounded || In.Hand || SlideDir) Settle = 0;
        else if (In.Steer != 0) { Settle = 1.6f; RoadDir = FVector::ZeroVector; }
        else if (Settle > 0)
        {
            // Remember the road on release. A bend ends the correction rather than steering for the driver.
            const FVector Road = Along * FMath::Cos(In.Road) + Across * FMath::Sin(In.Road);
            if (RoadDir.SizeSquared() == 0)
            {
                RoadDir = Road;
                if (FMath::Abs(In.Road) < .013f) Settle = 0;
            }
            Settle -= Dt;
            if (FMath::Abs(In.Road) > .15f || FVector::DotProduct(RoadDir, Road) < .9995) Settle = 0;
            else if (Settle > 0) Turn = Traction * In.Road * 2.5f;
        }
        if (ContactTime > 0 && Turn * PushSide < 0) Turn *= .5f;
        const float Want = SlideDir * (.165f + .012f * SlideSteer);
        const float Align = FMath::Clamp((Slip + Want) * (SlideDir ? 9.f : 13.f), -2.5f, 2.5f);
        // Beyond normal slide angles the path may be blocked. Turn the nose back toward travel instead.
        const float Freedom = FMath::Clamp((.36f - FMath::Abs(Slip)) / .15f, 0.f, 1.f);
        const float Swing = Grounded && Recovery <= 0 ? Align * .95f * Freedom : 0.f;
        const float Yaw = Turn + Align - Swing;
        Torque += Up * ((Yaw - FVector::DotProduct(W, Up)) * T.Inertia.Z * 32. - FVector::DotProduct(Torque, Up));
        if (!Grounded) return;
        const FVector Gravity(0, 0, -9.81 * T.Mass);
        Force += Across * (T.Mass * Speed * (Turn - Swing) - FVector::DotProduct(Force - Gravity, Across));
        if (SlideDir || Boost > 0)
        {
            const float Limit = T.TopSpeed * (Boost > 0 ? 1.22f : .99f);
            const float Power = T.Power / (T.Mass * Speed);
            const float Pull = (Boost > 0 && In.Brake < .01f ? 10.f : FMath::Min(8.f, Power + 2.f * FMath::Clamp(Arc * 2.f, 0.f, 1.f)) * In.Throttle) * FMath::Clamp((Limit - Speed) / 6.f, 0.f, 1.f);
            const float Drive = Traction * (Pull - 12.f * In.Brake) - 9.81f * Roll / Grounded;
            Force += Along * (T.Mass * Drive - FVector::DotProduct(Force - Gravity, Along));
        }
        // A single impulse never pays the drag of sustained contact.
        if (ContactTime > .12f && RubTime > .12f)
        {
            const float Rub = FMath::Clamp((RubTime - .12f) / .45f, 0.f, 1.f);
            Force -= Along * (T.Mass * Rub * FMath::Clamp((Speed - 20.f) * 1.8f, 0.f, 12.f));
        }
    }
    void FKartSim::Step(float Dt, const FKartInput& In, const FContact (&Contact)[4])
    {
        Last = Pose; Clock += Dt;
        const FVector Fwd = Pose.Q.GetForwardVector(), Right = Pose.Q.GetRightVector(), Up = Pose.Q.GetUpVector();
        const FVector Local = Pose.Q.UnrotateVector(V);
        const float Speed = float(FMath::Abs(Local.X));
        FVector Force(0, 0, -9.81 * T.Mass), Torque = FVector::ZeroVector;

        // Steering lock narrows with speed, and a mild assist leans toward the direction of travel in a slide.
        const float Reach = T.Lock / (1.f + FMath::Square(Speed / 15.5f) * 1.35f) + .016f;
        float Target = FMath::Clamp(In.Steer, -1.f, 1.f) * Reach;
        if (Local.X > 4. && SpinOut <= 0) Target += FMath::Clamp(float(FMath::Atan2(Local.Y, Local.X)), -.45f, .45f) * T.Assist * .78f;
        Target = FMath::Clamp(Target, -T.Lock, T.Lock);
        SteerAngle += FMath::Clamp(Target - SteerAngle, -4.2f * Dt, 4.2f * Dt);

        // A spin from a hit is steered: whole turns that end with the nose down the course, so nobody is left facing a wall.
        if (SpinOut > 0)
        {
            const FVector Axis = Pose.Q.GetUpVector(); const double Rate = FMath::Clamp(SpinLeft / FMath::Max(SpinOut, .12f), -12.f, 12.f), Is = FVector::DotProduct(W, Axis);
            W += Axis * (Rate - Is) * FMath::Min(1., Dt * 16.); SpinLeft -= float(FVector::DotProduct(W, Axis)) * Dt;
        }
        SpinOut = FMath::Max(0.f, SpinOut - Dt); Boost = FMath::Max(0.f, Boost - Dt);
        float RearLoad = 0; int32 Grounded = 0;
        FVector Point[4], WF[4], WR[4], N[4]; float Vx[4]{}, Vy[4]{}, Mu[4]{}; 
        for (int32 I = 0; I < 4; ++I)
        {
            auto& X = Wheel[I]; const bool F = I < 2; const float R = F ? T.RadiusF : T.RadiusR;
            const FVector M = Pose.P + Pose.Q.RotateVector(Mount(I) + FVector(0, 0, .10));
            const auto& C = Contact[I];
            X.Load = 0; X.bGround = false; X.Slip = X.Side = 0; X.Drop = -.02f;
            const double Cos = FVector::DotProduct(C.Normal, Up);
            if (!C.bHit || Cos < .25) continue;
            const float Bump = GripOf(C.Surface).Rough * float(FMath::Sin((M.X * 7.3 + M.Y * 5.1) * 2.1) + FMath::Sin((M.X * 3.7 - M.Y * 9.2) * 1.7)) * FMath::Min(1.f, Speed / 6.f);
            const float Reach2 = float(FVector::DotProduct(C.Normal, M - C.Point) / Cos) - Bump;
            const float Press = .10f + R + .008f - Reach2;
            X.Drop = FMath::Clamp(Press - .008f, -.025f, .05f);
            if (Press <= 0) continue;
            Point[I] = M - Up * Reach2;
            const FVector VP = V + FVector::CrossProduct(W, Point[I] - Pose.P);
            const float Rate = float(-FVector::DotProduct(VP, C.Normal));
            const float Travel = T.bArcade ? FMath::Min(Press, .05f) : Press;
            float Fz = T.Spring * Travel + T.Damper * Rate + (Travel > .045f ? 140000.f * (Travel - .045f) : 0.f);
            Fz = FMath::Clamp(Fz, 0.f, T.Mass * 9.81f * 5.f);
            X.Load = Fz; X.bGround = true; X.Surface = C.Surface; ++Grounded;
            N[I] = C.Normal;
            float A = 0;
            if (F) { const float Inner = (SteerAngle > 0) == ((I & 1) == 1) ? 1.10f : .92f; A = SteerAngle * Inner; }
            X.Steer = A;
            FVector D = Fwd * FMath::Cos(A) + Right * FMath::Sin(A);
            D = (D - C.Normal * FVector::DotProduct(D, C.Normal)).GetSafeNormal();
            WF[I] = D; WR[I] = FVector::CrossProduct(C.Normal, D);
            Vx[I] = float(FVector::DotProduct(VP, D)); Vy[I] = float(FVector::DotProduct(VP, WR[I]));
            // Tires lose efficiency as load rises, which is what makes weight transfer matter.
            const float Nominal = T.Mass * 9.81f * .25f;
            Mu[I] = GripOf(C.Surface).Mu * T.Grip * (1.08f - .085f * FMath::Clamp(Fz / Nominal, .2f, 3.2f));
            if (!F) Mu[I] *= 1.045f;
            if (SpinOut > 0) Mu[I] *= F ? .55f : .22f;
            if (!F) RearLoad += Fz;
            Force += C.Normal * Fz; Torque += FVector::CrossProduct(Point[I] - Pose.P, C.Normal * Fz);
        }
        // Drive: a clutch-limited pull at low speed, then constant power up to the gear limit.
        const float Vr = (Wheel[2].bGround || Wheel[3].bGround) ? (Vx[2] + Vx[3]) / FMath::Max(1, int32(Wheel[2].bGround) + int32(Wheel[3].bGround)) : RearSpin * T.RadiusR;
        const float AxleV = FMath::Abs(RearSpin * T.RadiusR);
        const float Top = T.TopSpeed * (Boost > 0 ? 1.24f : 1.f);
        float Push = 0;
        if (In.Throttle > .01f)
        {
            Push = FMath::Min(T.Tractive * (Boost > 0 ? 1.25f : 1.f), T.Power * (Boost > 0 ? 1.75f : 1.f) / FMath::Max(AxleV, 4.f));
            Push *= FMath::Clamp(In.Throttle, 0.f, 1.f) * FMath::Clamp((Top - AxleV) / 1.6f, 0.f, 1.f);
        }
        else if (AxleV > 1.f) Push = -FMath::Sign(RearSpin) * 85.f;
        bool Reverse = false;
        float Brake = FMath::Clamp(In.Brake, 0.f, 1.f);
        if (Brake > .05f && Local.X < .8 && In.Throttle < .05f) { Reverse = true; Push = -Brake * 620.f * FMath::Clamp((5.5f - Speed) / 1.5f, 0.f, 1.f); Brake = 0; }
        if (T.Assist > 0 && Push > 0 && RearLoad > 0)
        {
            const float Limit = RearLoad * (Mu[2] + Mu[3]) * .5f;
            Push = FMath::Min(Push, FMath::Lerp(Push, Limit * .86f, FMath::Min(1.f, T.Assist * 1.35f)));
        }
        const float R = T.RadiusR, AxleI = .125f;
        const bool HandBrake = In.Hand && (!T.bArcade || (Speed < 4.f && In.Throttle < .01f));
        float BrakeRear = Brake * T.BrakeForce * T.BrakeRear * R + (HandBrake ? 900.f * R : 0.f);
        float BrakeFront = Brake * T.BrakeForce * (1 - T.BrakeRear) * T.RadiusF * .5f;
        if (T.Assist > .2f && !HandBrake && RearLoad > 0) BrakeRear = FMath::Min(BrakeRear, RearLoad * (Mu[2] + Mu[3]) * .5f * R * FMath::Lerp(1.5f, .25f, T.Assist));

        // The rear axle is solid. It is solved implicitly because the tire is far stiffer than the axle is heavy.
        const float Peak = .105f, PeakSide = .125f;
        float Num = RearSpin + Dt / AxleI * (Push * R), Den = 1.f;
        float Shape[4]{}, Vd[4]{};
        for (int32 I = 0; I < 4; ++I)
        {
            if (!Wheel[I].bGround) continue;
            Vd[I] = FMath::Max(FMath::Abs(Vx[I]), 2.6f);
            const float Rad = I < 2 ? T.RadiusF : R;
            const float Spin = I < 2 ? Wheel[I].Spin : RearSpin + .78f * (Vx[I] - Vr) / R;
            const float K = (Spin * Rad - Vx[I]) / Vd[I] / Peak, A = -Vy[I] / Vd[I] / PeakSide;
            const float S = FMath::Sqrt(K * K + A * A);
            Shape[I] = Mu[I] * Wheel[I].Load * (S > 1e-3f ? Curve(S) / S : 1.5f);
            if (I >= 2)
            {
                const float G1 = Shape[I] / (Peak * Vd[I]) * R * Dt / AxleI;
                Num += G1 * Vr; Den += G1 * R;
            }
        }
        RearSpin = Num / Den;
        const float Hold = BrakeRear * Dt / AxleI / Den;
        RearSpin = FMath::Abs(RearSpin) <= Hold ? 0.f : RearSpin - FMath::Sign(RearSpin) * Hold;
        for (int32 I = 0; I < 4; ++I)
        {
            auto& X = Wheel[I]; const float Rad = I < 2 ? T.RadiusF : R;
            if (!X.bGround) { if (I < 2) X.Spin *= 1.f - .3f * Dt; else X.Spin = RearSpin; X.Angle = FMath::Fmod(X.Angle + X.Spin * Dt, 2 * PI); continue; }
            if (I < 2)
            {
                const float Iw = .035f, G1 = Shape[I] / (Peak * Vd[I]) * Rad * Dt / Iw;
                X.Spin = (X.Spin + G1 * Vx[I]) / (1 + G1 * Rad);
                const float H = BrakeFront * Dt / Iw / (1 + G1 * Rad);
                X.Spin = FMath::Abs(X.Spin) <= H ? 0.f : X.Spin - FMath::Sign(X.Spin) * H;
            }
            else X.Spin = RearSpin + .78f * (Vx[I] - Vr) / R;
            X.Angle = FMath::Fmod(X.Angle + X.Spin * Dt, 2 * PI);
            const float K = (X.Spin * Rad - Vx[I]) / Vd[I] / Peak, A = -Vy[I] / Vd[I] / PeakSide;
            const float S = FMath::Sqrt(K * K + A * A), F = Mu[I] * X.Load * (S > 1e-3f ? Curve(S) / S : 1.5f);
            X.Slip = K * Peak; X.Side = -A * PeakSide;
            const float Roll = GripOf(X.Surface).Roll * X.Load * FMath::Clamp(Vx[I] / 1.f, -1.f, 1.f);
            const FVector J = WF[I] * (F * K - Roll) + WR[I] * (F * A);
            Force += J; Torque += FVector::CrossProduct(Point[I] - Pose.P, J);
        }
        if (T.bArcade) Arcade(Dt, In, Grounded, Force, Torque);
        Force -= V * V.Size() * T.Drag * (Boost > 0 ? .8f : 1.f);
        if (SpinOut <= 0 && Grounded > 1 && !(T.bArcade && Local.X >= 4.))
        {
            // Calm yaw that the front tires did not ask for. The handbrake releases it so a slide can be started on purpose.
            const float Ask = Speed * FMath::Tan(SteerAngle) / (T.Front + T.Rear) * float(FMath::Sign(Local.X));
            const float Yaw = float(FVector::DotProduct(W, Up));
            const float Extra = FMath::Abs(Yaw) > FMath::Abs(Ask) || Yaw * Ask < 0 ? Yaw - Ask : 0.f;
            Torque -= Up * Extra * (18.f + 60.f * T.Assist) * (In.Hand ? .25f : 1.f);
        }
        // A kart this low almost never rolls. Past about twenty degrees a righting pull takes over so a bad landing does not end a race.
        if (Up.Z < .94) Torque += FVector::CrossProduct(Up, FVector::UpVector).GetSafeNormal() * FMath::Min(1., (.94 - Up.Z) * 3.) * 900. - (W - Up * FVector::DotProduct(W, Up)) * 30.;
        if (!Grounded) Torque -= W * 6.;   // Settle the kart in the air so it lands on its wheels.
        // Chassis skids when the kart is over on its side.
        const auto& C = Contact[0].bHit ? Contact[0] : Contact[3];
        if (C.bHit) for (const FVector& B : {FVector(.85, 0, .12), FVector(-.75, 0, .15), FVector(0, .68, .1), FVector(0, -.68, .1), FVector(-.2, 0, .82)})
        {
            const FVector X = Pose.P + Pose.Q.RotateVector(B); const double Deep = FVector::DotProduct(C.Normal, C.Point - X);
            if (Deep <= 0) continue;
            const FVector VP = V + FVector::CrossProduct(W, X - Pose.P);
            FVector J = C.Normal * FMath::Max(0., 42000. * Deep - 900. * FVector::DotProduct(VP, C.Normal));
            J -= (VP - C.Normal * FVector::DotProduct(VP, C.Normal)).GetClampedToMaxSize(1.) * J.Size() * .5;
            Force += J; Torque += FVector::CrossProduct(X - Pose.P, J);
        }
        const FVector A = Force / T.Mass;
        G += (Pose.Q.UnrotateVector(A) / 9.81 - G) * FMath::Min(1.f, Dt * 14.f);
        V += A * Dt;
        const FVector LW = Pose.Q.UnrotateVector(W), LT = Pose.Q.UnrotateVector(Torque);
        const FVector Gyro = FVector::CrossProduct(LW, LW * T.Inertia);
        W = Pose.Q.RotateVector(LW + (LT - Gyro) / T.Inertia * Dt);
        W *= 1.f - .25f * Dt; W = W.GetClampedToMaxSize(14.);
        if (Grounded >= 3 && In.Throttle < .02f && Brake < .02f && !Reverse && V.Size() < .35) { V *= FMath::Max(0.f, 1.f - 9.f * Dt); W *= FMath::Max(0.f, 1.f - 9.f * Dt); }
        Pose.P += V * Dt;
        const FQuat D(W.X * Dt * .5, W.Y * Dt * .5, W.Z * Dt * .5, 0);
        FQuat Q = Pose.Q + D * Pose.Q; Q.Normalize(); Pose.Q = Q;
        for (int32 I = 0; I < 4; ++I) Wheel[I].Hub = Pose.P + Pose.Q.RotateVector(Mount(I) + FVector(0, 0, Wheel[I].Drop));
        const float Engine = FMath::Clamp(AxleV / T.TopSpeed, 0.f, 1.3f);
        const float Want = FMath::Max(1900.f + 1500.f * In.Throttle, 2100.f + Engine * 9400.f);
        Rpm += (Want - Rpm) * FMath::Min(1.f, Dt * 9.f);
        Accel = float(FVector::DotProduct(A, Fwd));
    }
}
