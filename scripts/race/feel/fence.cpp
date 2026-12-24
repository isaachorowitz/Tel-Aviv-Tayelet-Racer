// Same 40 m of road at the same entry speed. On the outside line the fence does the turning.
// Build like wall.cpp, replacing wall.cpp with fence.cpp.
#define main Whole
#include "drive.cpp"
#undef main

struct Result { double Time, Speed, Contact; };
Result Bend(double radius, int side, bool ride)
{
    Drive d;
    d.Reach(28);
    const double half = 4.5, offset = ride ? half - .65 : 0.;
    const V center = d.Kart.Pose.P * V(1,1,0) + V(0,side*(radius+offset),0);
    d.X.Half = half;
    int touches = 0;
    for (int i=0;i<300;i++)
    {
        V radial = (d.Kart.Pose.P-center).GetSafeNormal2D();
        d.X.P = center + radial * radius;
        d.X.Right = radial * -side;
        d.X.Dir = V(d.X.Right.Y,-d.X.Right.X,0);
        if (side*Heading(d.X.Dir)*radius >= 40.) return {i*Dt,d.Speed(),touches*Dt};

        // Look ahead on the center line and tap the same keys a player has.
        const V target = d.X.P + d.X.Dir*12. + d.X.Right*(side*72./radius);
        const double error = Turn(d.Kart.V,target-d.Kart.Pose.P) - .16*d.Kart.W.Z;
        d.Frame(ride || abs(error)<.025 ? 0 : FMath::Sign(error));
        touches += d.Touch;
    }
    return {0,0,0};
}
int main()
{
    int passed=0;
    for (int side : {-1,1}) for (int radius : {55,80,120})
    {
        auto clean=Bend(radius,side,false), ride=Bend(radius,side,true);
        bool good=clean.Time>0 && !clean.Contact && ride.Contact>.5 && ride.Time>clean.Time*1.05 && ride.Speed<clean.Speed*.9;
        passed+=good;
        printf("%s %s R%d clean %.3f s %.2f m/s, fence %.3f s %.2f m/s (%.2f s contact)\n",
               good?"ok":"BAD",side>0?"right":"left",radius,clean.Time,clean.Speed,ride.Time,ride.Speed,ride.Contact);
    }
    printf("%d of 6 good\n",passed);
    return passed!=6;
}
