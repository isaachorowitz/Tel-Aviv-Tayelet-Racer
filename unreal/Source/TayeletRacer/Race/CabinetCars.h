#pragma once
#include "Cabinet.h"
#include "CabinetCrew.h"
#include "CabinetName.h"
#include "RideModels.h"

namespace Race::Rides
{
    // Six open cars, so that whoever is driving can be seen from every side.
    // Nothing between the chase camera and the driver's shoulders rises above
    // z 115 on the centre line. Tall things stand at the corners.
    inline constexpr double CabinetWheelTilt=-38.;

    /** Bennett's six loose parts: where each one sits until it leaves. */
    inline FVector DefectorHome(int I)
    {
        static const FVector Home[]={{104,0,38},{74,0,66},{62,-56,50},{62,56,50},{-74,0,67},{-88,0,98}};
        return Home[I];
    }

    template<class FPart, class FFinish>
    void CabinetCar(AKart& K,FPart Part,FFinish Finish)
    {
        const int Id=K.Racer;
        const bool Bus=Id==Cabinet::Bus;
        const FLayout& L=Layout(Id);
        const double End=Bus ? 112. : 98., Deck=Bus ? -86. : -46., Cowl=Bus ? 72. : 52.;
        auto B=[&](EFinish C,FVector P,FVector Size,double Pitch=0.) {
            Part(K.Body.Get(),Finish(C),P,Size,Pitch);
        };
        auto Accessory=[&]() {
            auto* Root=NewObject<USceneComponent>(&K);
            Root->SetupAttachment(K.Body.Get());
            Root->ComponentTags.Add(TEXT("RidePart"));
            Root->SetMobility(EComponentMobility::Movable);
            Root->RegisterComponent();
            K.Accessories.Add(Root);
            return Root;
        };
        // The tub: floor, nose, tail and two low sides around an open cockpit.
        B(Black,{0,0,24},{End*2-8,84,12});
        B(Black,{(Deck+Cowl)*.5,0,30},{Cowl-Deck,90,3});
        B(Paint,{(Cowl+End)*.5,0,49},{End-Cowl,104,26});
        B(Paint,{(Deck-End)*.5,0,50},{End+Deck,104,28});
        for (double S:{-1.,1.}) {
            B(Paint,{(Deck+Cowl)*.5,S*48,47},{Cowl-Deck,8,26});
            B(Trim,{(Deck+Cowl)*.5,S*48,61.5},{Cowl-Deck,10,3});
            B(Black,{S*End,0,27},{10,110,11});
            B(Alloy,{S*(End+5),0,29},{3,102,4});
            B(Milk,{End+1,S*39,52},{4,20,12});
            B(Tail,{-End-1,S*39,37},{5,24,7});
            B(Alloy,{0,S*52,30},{74,10,5});
            for (double X:{L.FrontX,L.RearX}) B(Black,{X,S*51,38},{48,5,9});
            B(Alloy,{Cowl-1,S*44,72},{4,4,20});
        }
        B(Trim,{0,0,36},{End*2+1,105,3});
        B(Black,{End+1,0,50},{4,50,18});
        for (int J=0;J<3;++J) B(Alloy,{End+3,0,44.+J*6},{3,46,2});
        B(Alloy,{Cowl-1,0,82},{4,92,3});
        // Seat, dashboard and the column under the wheel the driver holds.
        const FVector Sit=L.Seat, Hold=L.Control;
        B(Black,{Sit.X,0,(Sit.Z+18)*.5},{32,38,Sit.Z-42});
        B(Black,{Sit.X-1,0,Sit.Z-13},{40,46,10});
        B(Black,{Sit.X-24,0,Sit.Z+10},{8,46,36},8);
        B(Trim,{Sit.X-27,0,Sit.Z+27},{8,47,5},8);
        B(Black,{Cowl-3,0,60},{12,90,9});
        B(Black,{Hold.X+8,0,Hold.Z-13},{34,5,5},-52);
        NamePlates(K,-End-3.2,Bus ? 58.2 : 53.6,Id==Cabinet::Defectors ? -13. : Bus ? -3. : 0.,51.);

        if (Bus) {
            // An open minibus. Two partners sit beside the driver, two lean in from the
            // second row, and every one of them has a hand on the only steering wheel.
            for (double S:{-1.,1.}) {
                B(Black,{1,S*37,58},{34,28,12}); B(Black,{-20,S*37,74},{6,28,34},8);
                B(Black,{-54,S*32,50},{34,32,10}); B(Black,{-77,S*32,68},{7,36,30},6);
                B(Paint,{-3,S*53.5,51},{88,8,20}); B(Milk,{-7,S*52,66},{154,13,10});
            }
            const FQuat Column=FRotator(CabinetWheelTilt,0,0).Quaternion();
            for (int I=0;I<Crew::Count;++I) {
                auto* Seat=Accessory();
                const auto& Who=Crew::Partner(I);
                Seat->SetRelativeLocation(Who.Seat);
                auto* Mesh=LoadObject<USkeletalMesh>(nullptr,*FString::Printf(TEXT("/Game/Race/Cast/%s/SK_%s.SK_%s"),Who.Cast,Who.Cast,Who.Cast),nullptr,LOAD_NoWarn|LOAD_Quiet);
                if (!Mesh) continue;
                auto* Person=NewObject<UPoseableMeshComponent>(&K);
                Person->ComponentTags.Add(TEXT("RidePart"));
                Person->SetupAttachment(Seat);
                Person->SetCollisionEnabled(ECollisionEnabled::NoCollision);
                Person->RegisterComponent();
                Person->SetSkinnedAssetAndUpdate(Mesh,true);
                Crew::Sit(*Person,Who,Hold,Column,14.5*L.Rim);
            }
        } else if (Id==Cabinet::Podium) {
            // A state convertible: folded hood, chrome, and on the back deck the
            // runner-up's step and the trophy that was not for him.
            B(Black,{-50,0,69},{16,90,12}); B(Alloy,{0,0,64},{8,3,3});
            B(Alloy,{End-20,0,64},{44,4,3});
            B(Trim,{-74,-27,78},{34,42,28}); B(Milk,{-92,-27,78},{2,38,25});
            for (int J=0;J<3;++J) B(Black,{-93.5,-27,69.+9*J},{2,17,4});
            B(Black,{-93.5,-20.5,82},{2,4,9}); B(Black,{-93.5,-33.5,74},{2,4,9});
            B(Black,{-74,29,68},{26,32,8}); B(Trim,{-74,29,78},{8,8,14});
            B(Trim,{-74,29,90},{18,20,12}); B(Trim,{-74,29,102},{26,30,13});
            for (double S:{-1.,1.}) {
                B(Trim,{-74,29+S*19,105},{6,10,4}); B(Trim,{-74,29+S*23,98},{6,4,16});
                B(Trim,{-74,29+S*16,91},{6,14,4});
                // Little flags on the front wings.
                B(Alloy,{84,S*46,78},{2,2,34}); B(Milk,{76,S*46,88},{16,2,12}); B(Beam,{76,S*46,92.5},{16,2.6,2}); B(Beam,{76,S*46,83.5},{16,2.6,2});
            }
        } else if (Id==Cabinet::Defectors) {
            // Bare frame under six bright panels. Each panel is its own piece and leaves on its own.
            B(Black,{74,0,60},{44,88,6});
            for (double S:{-1.,1.}) { B(Alloy,{-88,S*34,80},{4,4,34}); B(Alloy,{74,S*20,64},{36,4,3}); }
            const FVector Size[]={{12,112,16},{44,94,6},{50,10,22},{50,10,22},{46,94,7},{22,112,6}};
            for (int I=0;I<6;++I) {
                auto* A=Accessory();
                A->SetRelativeLocation(DefectorHome(I));
                const FVector Z=Size[I];
                Part(A,Finish(Trim),{0,0,0},Z,0);
                Part(A,Finish(Black),{0,0,0},{Z.X*.62,Z.Y+.8,Z.Z*.28},0);
                Part(A,Finish(Milk),{0,0,0},{Z.X+.8,Z.Y*.16,Z.Z+.8},0);
                if (I==5) for (double S:{-1.,1.}) Part(A,Finish(Trim),{0,S*56,2},{26,4,18},0);
            }
        } else if (Id==Cabinet::Solo) {
            // A snow plough where it never snows, wide enough for the whole lane.
            for (double S:{-1.,1.}) {
                B(Black,{End+8,S*28,32},{26,8,8});
                B(Trim,{End+3,S*65,42},{24,4,56}); B(Black,{End+3,S*65,42},{9,5,56});
                B(Alloy,{End+17,S*65,88},{4,4,40}); B(Tail,{End+10,S*65,102},{18,3,14});
                B(Paint,{-72,S*48,70},{50,8,14}); B(Trim,{-72,S*48,78},{52,10,3});
                // Cones from the last lane he closed.
                const double Y=S*25;
                B(Black,{-72,Y,66},{22,22,4}); B(Amber,{-72,Y,73},{15,15,11}); B(Milk,{-72,Y,82},{12,12,7});
                B(Amber,{-72,Y,89},{8,8,8}); B(Amber,{-72,Y,96},{5,5,7});
            }
            B(Trim,{End+18,0,42},{8,134,62}); B(Trim,{End+15,0,76},{14,134,7},-28);
            for (int J=-3;J<=3;++J) { B(Black,{End+22.5,J*19.,42},{2,9,62}); B(Black,{End+13.5,J*19.,42},{2,9,62}); }
            B(Alloy,{End+19,0,12},{10,134,4});
        } else if (Id==Cabinet::Patrol) {
            // Patrol buggy. The light bar rides on a hoop above the driver's head.
            for (double S:{-1.,1.}) {
                B(Black,{-34,S*47,114},{6,6,106}); B(Black,{-56,S*47,84},{52,5,5},48);
                B(Milk,{3,S*48,63},{98,11,4});
            }
            B(Black,{-34,0,168},{10,100,7}); B(Black,{-34,0,175},{18,88,6});
            B(Tail,{-34,-24,184},{16,38,13}); B(Paint,{-34,24,184},{16,38,13}); B(Milk,{-34,0,184},{17,9,13});
            // A printer on the back deck that never stops.
            B(Black,{-76,0,74},{26,56,20}); B(Milk,{-86,0,86},{10,36,8}); B(Alloy,{-90,0,79},{4,44,3});
            Part(Accessory(),Finish(Flare),{0,0,0},{17,39,14},0);
            Part(Accessory(),Finish(Beam),{0,0,0},{17,39,14},0);
            for (int I=0;I<4;++I) {
                auto* Paper=Accessory();
                Part(Paper,Finish(Milk),{0,0,0},{1.5,30,40},0);
                Part(Paper,Finish(Beam),{0,0,15},{2.5,30,9},0);
                for (int J=0;J<3;++J) Part(Paper,Finish(J==2?Tail:Black),{0,J==2?0.:-2.,5.-J*8},{2.5,J==2?20.:22.,J==2?6.:3.},0);
            }
        } else {
            // A jeep with a siren on the front wing and, on the back one, an arrow that cannot decide.
            B(Black,{-70,44,100},{6,6,76});
            B(Black,{78,-42,64},{26,26,6});
            B(Black,{70,0,66},{30,70,5});
            auto* Siren=Accessory();
            for (double S:{-1.,1.}) Part(Siren,Finish(S<0?Flare:Beam),{0,S*7,0},{26,14,24},0);
            Part(Siren,Finish(Black),{0,0,13},{14,14,3},0);
            auto* Arrow=Accessory();
            // Black behind, amber in front: an arrow with an outline from both sides.
            for (int J=0;J<2;++J) {
                const EFinish C=J?Amber:Black; const double W=J?0.:3.5, D=J?7.:4.;
                Part(Arrow,Finish(C),{0,-8,0},{D,40+W*2,13+W*2},0);
                for (int N=0;N<5;++N) Part(Arrow,Finish(C),{0,14.+N*5,0},{D,5.2+W*(N==4?1.6:1),38.-N*8+W*2},0);
            }
            Part(Arrow,Finish(Milk),{0,0,0},{9,7,7},0);
        }
    }

    inline void AnimateCabinet(AKart& K,float Time)
    {
        for(int I=0;I<K.Accessories.Num();++I) {
            auto* A=K.Accessories[I].Get();
            FVector P=A->GetRelativeLocation(); FRotator R=FRotator::ZeroRotator;
            bool Visible=true;
            if (K.Racer==Cabinet::Bus) {
                // Everybody pulls their own way. One transform each, and nobody moves in the quiet zone.
                if (!K.bSanctuary) { R.Yaw=3.2*FMath::Sin(5.1*Time+I*1.9); R.Roll=2.2*FMath::Sin(3.7*Time+I*2.6); }
            } else if (K.Racer==Cabinet::Defectors) {
                const double T=K.RouteLength>0 ? FMath::Clamp((K.Best/K.RouteLength-Cabinet::DropAt(I))/.012f,0.f,1.f) : 0.;
                const int S=I%2 ? 1 : -1;
                Visible=T<1 && !(K.bSanctuary && T>0);
                P=DefectorHome(I)+FVector(-330*T,S*320*T,400*T-440*T*T);
                R.Pitch=260*T; R.Roll=140*S*T; R.Yaw=70*S*T;
            } else if (K.Racer==Cabinet::Patrol && I<2) {
                // Red, blue, red, blue. Dark in the quiet zone.
                P=FVector(-34,I?24:-24,184);
                Visible=!K.bSanctuary && (FMath::FloorToInt(Time*5)&1)==I;
            } else if (K.Racer==Cabinet::Patrol) {
                const double T=FMath::Frac(Time*.55f+(I-2)*.25f);
                Visible=!K.bSanctuary && K.Sim.Forward()>12;
                P=FVector(-90-330*T,(I&1?1:-1)*(14+125*T)+10*FMath::Sin(T*8+I),96+170*T-150*T*T);
                R.Pitch=28*FMath::Sin(T*9+I); R.Roll=22*FMath::Sin(T*7+I*2); R.Yaw=30*FMath::Sin(T*6+I);
            } else if (I==0) {
                P=FVector(78,-42,80); R.Yaw=K.bSanctuary ? 0 : 420*Time;
            } else {
                P=FVector(-78,44,138); R.Roll=K.bSanctuary ? 0 : 150*FMath::Sin(Time*2.1)+25*FMath::Sin(Time*5.3);
            }
            if(A->IsVisible()!=Visible) A->SetVisibility(Visible,true);
            if(Visible) A->SetRelativeLocationAndRotation(P,R);
        }
    }
}
