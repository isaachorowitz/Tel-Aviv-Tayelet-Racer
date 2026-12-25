#pragma once
#include "CoreMinimal.h"
#include "Cabinet.h"

namespace Race::Rides
{
    // Body coordinates are in cm. The sim always keeps all four road contacts.
    struct FLayout
    {
        FVector Seat, Control, Foot, Plate;
        double FrontX, RearX, FrontTrack, RearTrack, FrontRadius, RearRadius, FrontWidth, RearWidth;
        float Lock, Power;
        double Rim=1;   // size of the steering wheel, 1 is the kart's
        bool Bars() const { return FrontTrack == 0; }
        bool Banks() const { return RearTrack == 0; }
        bool Wheel(int32 I) const { return !(I & 1) || (I == 1 ? FrontTrack : RearTrack) > 0; }
        FVector Hub(int32 I) const
        {
            const double Side = (I & 1) ? 1. : -1.;
            return I < 2 ? FVector(FrontX, Side * FrontTrack, FrontRadius) : FVector(RearX, Side * RearTrack, RearRadius);
        }
    };

    inline const FLayout& Layout(int32 Racer)
    {
        static const FLayout Data[] = {
            // Seat, steering pivot, ankle (absolute lateral distance), rear tag, axle positions, half tracks, radii, widths, lock & power.
            {{-15,0,82},{35,0,108},{6,14,35},{-80,0,51}, 58,-52,0,0,27,27,6,6, 1.08f,.96f},
            {{-13,0,71},{35,0,99},{22,15,27},{-82,0,45}, 57,-51,0,0,19,20,11,13, 1.04f,.98f},
            {{-1,0,59},{43,0,88},{33,17,30},{-88,0,47}, 68,-53,0,47,18,19,12,15, .97f,1.015f},
            {{-13,0,54},{21,29,73},{30,14,21},{-43,0,35}, 32,-18,30,34,10,23,8,10, 1.10f,.95f},
            {{10,-24,65},{50,-24,94},{54,14,32},{-108,0,48}, 67,-65,48,48,20,20,15,16, .94f,1.03f},
            {{-17,-14,56},{26,-14,84},{28,14,28},{-80,0,42}, 53,-51,44,44,17,18,16,17, 1.02f,.99f}
        };
        // The open cars. The bus keeps the sherut's axles and has a bus driver's wheel.
        static const FLayout Shared={{2,0,84},{44,0,113},{47,14,51},{-120,0,28},67,-65,48,48,20,20,15,16,.94f,1.03f,1.65};
        static const FLayout Open={{0,0,66},{41,0,95},{45,13,37},{-106,0,28},60,-59,50,50,20,20,16,17,1.f,1.f};
        if (Racer==Cabinet::Bus) return Shared;
        return Cabinet::Has(Racer) ? Open : Data[FMath::Clamp(Racer - 10, 0, 5)];
    }

    enum EFinish { Paint, Trim, Black, Alloy, Milk, Tail, Lens, Cloth, Beam, Flare, Amber, FinishCount };
    enum EAssembly { Frame, Steering };

    // Each model is a small set of instanced, oriented pieces. A separate
    // steering assembly moves with the hands. Build once when changing rides.
    template<class TPart>
    inline void Model(int32 Racer, TPart Part)
    {
        auto B = [&](EFinish C, FVector P, FVector Size, double Pitch = 0.) { Part(Frame,C,P,Size,Pitch); };
        auto H = [&](EFinish C, FVector P, FVector Size, double Pitch = 0.) { Part(Steering,C,P,Size,Pitch); };
        auto Axle = [&](double X, double Z, double W) { B(Black,{X,0,Z},{7,W,7}); };
        const FLayout& L = Layout(Racer);
        if (L.Bars())
        {
            H(Black,{0,0,0},{5,60,5});
            H(Alloy,{0,0,1},{10,15,8},-12);
            H(Black,{-4,0,4},{5,12,4},-12);
            H(Lens,{-5,0,6},{4,9,1},-12);
            for (double S : {-1.,1.})
            {
                H(Trim,{0,S*26,0},{6,12,6});
                H(Alloy,{4,S*24,-3},{2,13,2});
                if (Racer != 10)
                {
                    H(Alloy,{3,S*26,10},{3,3,22},-16);
                    H(Black,{6,S*26,21},{4,14,9});
                    H(Lens,{3.8,S*26,21},{1,11,6});
                }
            }
        }

        if (Racer == 10)
        {
            // Step-through compact e-bike, integrated battery, crank and carrier.
            B(Paint,{7,0,49},{87,8,9},32);
            B(Black,{7,0,48},{40,11,12},32);
            B(Trim,{4,0,54},{28,12,3},32);
            B(Paint,{-6,0,51},{60,7,7},-73);
            B(Alloy,{-14,0,73},{12,5,5},-73);
            B(Black,{-16,0,77},{28,18,7},4);
            B(Trim,{-20,0,74},{20,17,2},4);
            B(Paint,{43,0,78},{62,7,7},-76);
            B(Alloy,{38,0,102},{13,5,5},-76);
            B(Black,{48,0,89},{11,13,10}); B(Milk,{54,0,89},{2,10,7});
            B(Black,{-78,0,55},{3,9,13});
            B(Black,{-54,0,61},{50,20,4}); B(Tail,{-79,0,61},{3,15,5});
            Axle(5,27,30);
            for (double S : {-1.,1.})
            {
                B(Paint,{-24,5*S,27},{59,3,4});
                B(Paint,{-31,5*S,47},{58,3,4},43);
                B(Alloy,{-61,7*S,44},{39,2,2},-62);
                B(Alloy,{53,5*S,47},{43,4,4},-76);
                B(Black,{6,14*S,27},{18,10,4});
                B(Trim,{6,19*S,27},{11,1,2});
            }
        }
        else if (Racer == 11)
        {
            // The insulated delivery case has a wraparound reflective tape,
            // a rolled lid and a two-tone parcel mark on its back.
            B(Black,{-42,0,48},{78,38,16}); B(Paint,{-38,0,53},{83,42,14},-5);
            B(Paint,{-10,0,40},{33,40,38},-14); B(Black,{-15,0,64},{58,39,11},-4);
            B(Black,{17,0,18},{60,43,7}); B(Trim,{17,0,15},{57,44,3});
            B(Paint,{41,0,48},{62,40,11},-77); B(Black,{38,0,80},{40,9,9},-82);
            B(Paint,{46,0,77},{18,35,19},-10); B(Milk,{56,0,77},{3,27,11},-10);
            B(Paint,{56,0,43},{38,19,6},-5);
            B(Black,{-80,0,46},{4,19,16},5);
            B(Tail,{-82,0,55},{5,35,7}); B(Black,{-66,0,67},{46,48,6});
            B(Trim,{-67,0,89},{45,53,39}); B(Milk,{-67,0,78},{46,54,5});
            B(Black,{-67,0,106},{48,56,5}); B(Trim,{-67,0,110},{46,55,4});
            B(Paint,{-90,0,93},{2,24,16}); B(Milk,{-91.5,0,97},{1,6,8});
            for (double S : {-1.,1.})
            {
                B(Alloy,{51,S*8,34},{34,4,4},-72);
                B(Black,{-31,S*10,24},{48,6,8},10);
                B(Alloy,{-53,S*11,32},{28,5,5},-81);
                B(Paint,{-67,S*27,93},{23,2,16}); B(Milk,{-67,S*28.5,97},{5,1,8});
            }
        }
        else if (Racer == 13)
        {
            // Powered chair with drive wheels, front casters, calf support,
            // split footrests, padded armrests and right-hand joystick.
            Axle(-18,23,68); Axle(32,14,60);
            B(Black,{-10,0,24},{55,48,24}); B(Paint,{-12,0,32},{58,51,14});
            B(Trim,{-13,0,38},{57,52,4}); B(Black,{-12,0,47},{52,51,10});
            B(Black,{-36,0,74},{9,50,60},7); B(Paint,{-41,0,75},{4,45,52},7);
            B(Trim,{-43,0,87},{5,46,6},7);
            H(Black,{0,0,-7},{4,4,13}); H(Trim,{0,0,0},{8,8,7});
            for (double S : {-1.,1.})
            {
                B(Alloy,{-14,S*27,54},{23,6,5},-75); B(Black,{-7,S*29,64},{49,9,7});
                B(Paint,{11,S*29,61},{18,10,6}); B(Trim,{-38,S*22,99},{23,5,5});
                B(Alloy,{18,S*20,27},{34,4,4},-65); B(Black,{33,S*14,12},{30,23,4});
                B(Paint,{32,S*24,15},{6,5,15}); B(Alloy,{26,S*24,23},{21,5,4},-10); B(Tail,{-42,S*18,55},{5,7,8});
            }
            B(Black,{21,29,62},{15,12,8});
        }
        else
        {
            const bool Tuk = Racer == 12, Bus = Racer == 14;
            const double Back = Bus ? -106 : Tuk ? -87 : -79, Width = Bus ? 113 : Tuk ? 106 : 103;
            const double Roof = Bus ? 171 : Tuk ? 169 : 157;
            Axle(L.RearX,L.RearRadius,L.RearTrack*2);
            if (!Tuk) Axle(L.FrontX,L.FrontRadius,L.FrontTrack*2);
            B(Black,{Tuk ? -19. : 0.,0,17},{Bus ? 200. : Tuk ? 126. : 157.,74,9});
            B(Black,{L.Seat.X,0,(L.Seat.Z+10)*.5},{32,Tuk ? 38. : 74.,L.Seat.Z-30});
            B(Paint,{Back+23,0,44},{46,Bus ? Width-2 : Width,28});
            if (!Bus) B(Trim,{Back+22,0,38},{46,Width+1,6});
            B(Black,{Back,0,29},{7,Width+2,7});
            B(Black,{L.Seat.X,0,L.Seat.Z-7},{41,Tuk ? 47. : 87.,11});
            B(Black,{L.Seat.X-22,0,L.Seat.Z+12},{9,Tuk ? 47. : 87.,36},8);
            B(Trim,{L.Seat.X-25,0,L.Seat.Z+27},{9,Tuk ? 48. : 88.,6},8);
            for (double S : {-1.,1.})
            {
                B(Tail,{Back-1,S*(Width*.5-10),48},{4,11,14});
                B(Milk,{Back-1,S*(Width*.5-10),41},{5,11,3});
                B(Alloy,{Tuk ? 3. : 0.,S*(Width*.5-5),21},{Bus ? 83. : Tuk ? 70. : 65.,12,6});
            }
            if (Tuk)
            {
                B(Paint,{50,0,64},{17,77,44},-10); B(Trim,{60,0,66},{3,76,9},-10);
                B(Black,{62,0,69},{11,23,20},-10); B(Milk,{68,0,69},{3,17,14},-10);
                B(Paint,{69,0,42},{40,22,7},-6); B(Black,{45,0,85},{8,9,14});
                B(Black,{-63,0,65},{42,93,14}); B(Trim,{-81,0,85},{9,96,43});
                B(Trim,{-88,0,96},{3,99,5});
                B(Black,{-84,0,131},{5,100,55}); B(Lens,{-87,0,124},{2,75,28});
                B(Black,{-17,0,Roof-6},{149,112,12}); B(Trim,{-17,0,Roof},{142,108,5});
                for (double S : {-1.,1.})
                {
                    B(Alloy,{62,S*9,33},{35,5,5},-67);
                    B(Black,{45,S*37,122},{84,4,5},-80);
                    B(Paint,{-81,S*50,109},{6,6,106});
                    B(Paint,{-60,S*51,69},{54,6,38}); B(Trim,{-60,S*51,86},{58,8,5});
                    B(Trim,{57,S*32,56},{8,12,8});
                }
            }
            else if (Bus)
            {
                // Sherut: open windshield for the driver's view, glazed rear
                // saloon, route light, black sills and two continuous stripes.
                B(Paint,{82,0,55},{45,Width,43}); B(Black,{104,0,33},{9,116,9});
                B(Black,{59,0,79},{18,96,11},-8);
                B(Black,{105,0,54},{4,57,21});
                for (double Z : {47.,54.,61.}) B(Alloy,{108,0,Z},{3,54,2});
                B(Paint,{Back+4,0,111},{8,Width,111});
                B(Black,{Back-1,0,118},{3,100,64}); B(Lens,{Back-3,0,118},{2,94,57});
                B(Black,{Back-5,0,118},{3,4,59});
                B(Paint,{-11,0,Roof-7},{192,116,13}); B(Milk,{-11,0,Roof},{185,111,4});
                B(Black,{63,0,Roof+6},{22,68,11}); B(Trim,{75,0,Roof+6},{3,62,8});
                B(Black,{Back-5,0,150},{5,31,8}); B(Tail,{Back-8,0,150},{2,26,4});
                B(Trim,{Back-1,0,69},{4,Width,14}); B(Tail,{Back-1,0,61},{5,Width,4});
                for (double S : {-1.,1.})
                {
                    B(Paint,{-1,53*S,58},{205,8,41}); B(Trim,{-1,57*S,69},{208,3,14});
                    B(Tail,{-1,57*S,61},{208,4,4}); B(Black,{-35,53*S,120},{131,7.5,86});
                    for (double X : {-68.,-4.}) B(Lens,{X,57*S,120},{57,2,68});
                    B(Paint,{88,53*S,119},{92,7,7},-76);
                    B(Black,{82,58*S,100},{28,8,5},-13); B(Black,{71,65*S,102},{10,13,19});
                    B(Black,{105,42*S,57},{4,25,21}); B(Milk,{108,42*S,59},{3,21,13});
                    B(Trim,{108,42*S,49},{3,21,5});
                }
            }
            else
            {
                B(Paint,{60,0,45},{47,Width,23},-7); B(Trim,{62,0,39},{48,Width+1,6},-7);
                B(Black,{41,0,57},{14,91,12},-8);
                B(Black,{83,0,29},{7,Width+1,7});
                B(Milk,{-4,0,Roof},{155,112,7}); B(Trim,{-4,0,Roof-5},{158,115,4});
                B(Black,{-73,0,85},{4,81,4});
                B(Black,{-66,0,61},{29,86,7});
                for (double S : {-1.,1.})
                {
                    B(Black,{-59,45*S,104},{5,5,103}); B(Alloy,{54,45*S,104},{105,4,4},-83);
                    B(Milk,{83,35*S,45},{4,19,9},-7); B(Black,{-75,39*S,73},{4,4,25});
                    B(Alloy,{-62,39*S,85},{30,4,4});
                }
            }
        }
    }
}
