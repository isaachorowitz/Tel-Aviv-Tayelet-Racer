#include <cassert>
#include <cstdio>
#include <cstring>
#include <initializer_list>
using TCHAR = char;
#define TEXT(S) S
#include "RaceSeries.h"

int main(int argc, char** argv)
{
    using namespace Race::Series;
    // A two-day placement on the two outside slots can't leak to another day or track.
    constexpr FBooking Run{4,20800,20801,0x21,"Race Club","Demo",0x53E6CE,true,true};
    assert(Run.Matches(4,20800,0) && Run.Matches(4,20801,5));
    assert(!Run.Matches(4,20799,0) && !Run.Matches(4,20802,5));
    assert(!Run.Matches(3,20800,0) && !Run.Matches(4,20801,4));
    assert(!Run.Matches(4,20800,-1) && !Run.Matches(4,20800,6));
    // Jerusalem's gate, shops and quiet plaza take precedence over bookings.
    assert(!Allowed(true,0) && !Allowed(true,266) && Allowed(true,267));
    assert(!Allowed(true,780) && !Allowed(true,970) && Allowed(true,971));
    assert(Allowed(false,100) && Allowed(false,850));
    assert(Face(0,true)==FFace::Partner && Face(5,true)==FFace::Partner);
    // Supply actual course lengths and interpolated half-widths for the
    // survey check. Use the same station and placement functions as Unreal.
    if (argc==2 && !std::strcmp(argv[1],"--stations")) {
        int course, slot;
        float length, half;
        while (std::scanf("%d%d%f%f",&course,&slot,&length,&half)==4) {
            const float at=length*Station(slot);
            if (Allowed(course==4,at))
                std::printf("%d %d %.6f %d %.6f %.6f\n",course,slot,at,Verge(course,slot),Edge(half),Width);
        }
        return 0;
    }
    // Posts, panel and outer frame all stay past the road edge.
    for (int c=0;c<10;++c) for (int s=0;s<6;++s) for (float w : {2.75f,4.f,8.f}) {
        const int side=Verge(c,s);
        assert(side==1 || side==-1);
        const float center=side*(Edge(w)+Width/2);
        assert(side*center-Width/2>w+.5f);
    }
    constexpr int Lengths[] = {3534,3484,3512,1743,2132,2430,2239,1990,2372,4057};
    for (int Course=0; Course<10; ++Course) {
        int Baba=0, Blank=0;
        for (int Slot=0; Slot<6; ++Slot) {
            if (!Allowed(Course==4,Lengths[Course]*Station(Slot))) continue;
            Baba += Face(Slot,false)==FFace::Baba;
            Blank += Face(Slot,false)==FFace::Blank;
        }
        assert(Baba==(Course==4 ? 2 : 3) && Blank==Baba);
    }
    // The server's ten-point increments unlock styles on the third, fifth and eighth finishes.
    assert(GarageFloor(20)<250 && GarageFloor(30)>=250);
    assert(GarageFloor(40)<500 && GarageFloor(50)>=500);
    assert(GarageFloor(70)<750 && GarageFloor(80)==750);
    assert(GarageFloor(-1)==0 && GarageFloor(2147483647)==750);
    assert(Wing(0,3) && Wing(8,3) && !Wing(9,3) && !Wing(13,3) && !Wing(3,2));
}
