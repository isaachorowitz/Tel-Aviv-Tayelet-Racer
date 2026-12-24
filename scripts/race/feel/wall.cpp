// People lean on the fence all the time. Held against it for three seconds, with and without the slide key, a kart must scrape along with its nose near the road, keep most of its speed, and come away when asked.
//   clang++ -std=c++17 -O2 -ffp-contract=off -Iscripts/race/feel -Iunreal/Source/TayeletRacer/Race -include KartSim.cpp -include Hands.cpp scripts/race/feel/wall.cpp -o wall && ./wall
#define main Whole
#include "drive.cpp"
#undef main
int main()
{
    int bad=0,all=0;
    for (int from : {0,1}) for (int v : {12,20,28}) for (int side : {-1,1}) for (bool slide : {false,true})
    {
        Drive d; d.X.Half=1e6; d.Reach(v); d.X.Half=6; d.X.P=d.Kart.Pose.P-V(0,1,0)*(side*(6-(from?3.5:1.)));   // one fence near, already leaning or a turn away; the other out of reach
        auto Nose=[&]{ return Deg*Heading(d.Kart.Pose.Q.GetForwardVector())*side; };
        double most=0, at; int met=-1; for (int i=0;i<210;i++) { d.Frame(side,slide); if (d.Touch && met<0) met=i; if (met>=0 && i>met+30) most=max(most,abs(Nose())); }   // half a second to straighten after it arrives
        at=d.Speed(); for (int i=0;i<30;i++) d.Frame(); const double after=Nose();
        const double y=d.Kart.Pose.P.Y*side; for (int i=0;i<48;i++) d.Frame(-side); const double left=y-d.Kart.Pose.P.Y*side;
        const bool good=met>=0 && most<40 && at>.7*v && abs(after)<12 && left>.8; ++all; bad+=!good;
        printf("%s %d m/s %s %-5s  nose at most %4.0f deg, speed kept %3.0f%%, nose .5 s after %4.0f deg, %4.1f m away .8 s later\n",good?"ok  ":"BAD ",v,side>0?"right":"left ",slide?"slide":"",most,100*at/v,after,left);
    }
    printf("%d of %d good\n",all-bad,all); return bad>0;
}
