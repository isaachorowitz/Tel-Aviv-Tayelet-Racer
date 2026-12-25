#include "CityWorld.h"
#include "CityKit.h"
#include "JerusalemBlocks.h"
#include "JerusalemSigns.h"
#include <cmath>
#include <algorithm>

#ifndef CITY_OFFLINE
#include "Course.h"
#include "JerusalemStone.h"
#include "RaceEnvironment.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/PostProcessComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "ProceduralMeshComponent.h"
#endif

namespace CityWorld
{
namespace
{
    // Local metres throughout. The same builder drives the offline Blender inspection.
    enum Town { Jerusalem, Haifa, Rothschild, Eilat, DeadSea, Intercity };
    enum Finish { Painted, Lit, Asphalt, Paving, Sea, Masonry, Flagstone, NumFinishes };
    using RGB = unsigned;
    constexpr RGB Limestone = 0xe5c69c, Chalk = 0xfff3d7, Ink = 0x203246, Iron = 0x465462;
    constexpr RGB Gold = 0xffbd41, Aqua = 0x45e8dc, Pink = 0xff447a, Leaf = 0x47744c;
    constexpr double Tau = 6.283185307179586;
    struct V
    {
        double X=0, Y=0, Z=0;
        V operator+(V B) const { return {X+B.X,Y+B.Y,Z+B.Z}; }
        V operator-(V B) const { return {X-B.X,Y-B.Y,Z-B.Z}; }
        V operator*(double K) const { return {X*K,Y*K,Z*K}; }
        V Up(double H) const { return {X,Y,Z+H}; }
    };
    struct Frame
    {
        V P, X{1,0,0}, Y{0,1,0};
        double W=0;
        V At(double A, double B, double Z=0) const { return (P+X*A+Y*B).Up(Z); }
        Frame Move(double A, double B, double Z=0) const { return {At(A,B,Z),X,Y,W}; }
        Frame Rotate(double A) const
        {
            return {P,X*std::cos(A)+Y*std::sin(A),Y*std::cos(A)-X*std::sin(A),W};
        }
    };

    struct Builder
    {
        Town City;
        double Length;
        unsigned Seed = 1234567;
        double Random()
        {
            Seed = Seed*1664525u+1013904223u;
            return double(Seed>>8)/16777216.;
        }
        virtual Frame Sample(double S) const = 0;
        virtual bool Street(double S) const = 0;
        virtual void Emit(Finish M, RGB Color, V A, V B, V C, const V* D) = 0;
        virtual void Flush() = 0;
        virtual ~Builder() = default;

        void Quad(RGB C, V A, V B, V D, V E, Finish M=Painted)
        {
            Emit(M,C,A,B,D,&E);
        }
        void Box(const Frame& F, RGB C, double X, double Y, double Z,
                 double Width, double Depth, double Height, Finish M=Painted)
        {
            const V A=F.At(X-Width/2,Y-Depth/2,Z), B=A+F.X*Width, D=B+F.Y*Depth, E=A+F.Y*Depth;
            const V H{0,0,Height};
            Quad(C,A,B,B+H,A+H,M); Quad(C,B,D,D+H,B+H,M);
            Quad(C,D,E,E+H,D+H,M); Quad(C,E,A,A+H,E+H,M);
            Quad(C,A+H,B+H,D+H,E+H,M); Quad(C,E,D,B,A,M);
        }
        virtual void Stamp(const CityKit::Model& Model, const Frame& F, double Scale=1, double Height=1, RGB Accent=0)
        {
            auto Point = [&](int I)
            {
                const auto& P = Model.P[I];
                return F.At(P.X*Scale*.01,P.Y*Scale*.01,P.Z*Height*Scale*.01);
            };
            for (int I=0; I<Model.Count; ++I)
            {
                const auto& T = Model.F[I];
                const RGB C = Accent && T.RGB==0xe64858 ? Accent : T.RGB;
                Emit(Painted,C,Point(T.A),Point(T.B),Point(T.C),nullptr);
            }
        }
        // All kerbs, markings and retaining walls share the exact road edge at each section.
        double PaverLeft=0, PaverRight=0, PaverStart=0, PaverEnd=0;
        void Section(double S, double End)
        {
            const Frame A=Sample(S), B=Sample(End);
            const bool Road=Street(S), Old=City==Jerusalem, Night=City==Rothschild;
            const bool Quiet=Old && S>=780 && S<970;
            const bool Roof=Old && S>=270 && S<470;
            const int J=int(S);
            if (Old && !Road)
            {
                // Warm dressed limestone instead of the wet promenade shader.
                // Two staggered courses share their edges exactly on the grade.
                const Frame Mid=Sample((S+End)*.5);
                for (int Row=0; Row<2; ++Row)
                {
                    const Frame& L=Row ? Mid : A;
                    const Frame& R=Row ? B : Mid;
                    for (int K=0; K<7+Row; ++K)
                    {
                        const double P=(2.*K-Row)/7.-1;
                        const double U=std::max(-1.,P), T=std::min(1.,P+2./7.);
                        const RGB Slabs[]={0xd1bca1,0xcbb69d,0xcdb9a2,0xcfbba2,0xcbb7a0};
                        const int Grain=(J*17+K*13+Row*11+K*(J%7))%5;
                        const RGB Tile=Slabs[Grain]-(Quiet ? 0 : Roof ? 0x070201 :
                            J>=76 && J<102 ? 0x433728 : J>=167 && J<=248 ? 0x241d19 : J>=1620 ? 0x02060a : 0);
                        PaverLeft=U*6; PaverRight=T*6;
                        PaverStart=S+Row*(End-S)*.5; PaverEnd=S+(Row+1)*(End-S)*.5;
                        Quad(Tile,L.At(0,L.W*U),R.At(0,R.W*U),R.At(0,R.W*T),L.At(0,L.W*T),Paving);
                    }
                }
            }
            else Quad(Road ? 0x55535a : 0xc5ae92,A.At(0,-A.W),B.At(0,-B.W),B.At(0,B.W),A.At(0,A.W),Road ? Asphalt : Paving);
            const bool Split=(Night && J>=320 && J<450) || (City==Intercity && J>=720 && J<960);
            if (Road && (Split || J%10<4))
            {
                const double W=Split ? .46 : .085;
                Quad(Split ? Gold : Chalk,A.At(0,-W,.024),B.At(0,-W,.024),B.At(0,W,.024),A.At(0,W,.024));
            }
            for (int Side : {-1,1})
            {
                auto Strip = [&](double U, double H, double R, double K, RGB C, Finish M=Painted)
                {
                    V P=A.At(0,Side*(A.W+U),H), Q=B.At(0,Side*(B.W+U),H);
                    V T=B.At(0,Side*(B.W+R),K), L=A.At(0,Side*(A.W+R),K);
                    if (Side>0) Quad(C,P,Q,T,L,M); else Quad(C,L,T,Q,P,M);
                };
                const bool Bazaar=Old && S>=58 && S<266;
                const double Top=Bazaar ? .09 : Quiet ? 1.12 : Old ? .67 : .53;
                const RGB Base=Old ? 0xbe9876 : Night ? 0x393556 : City==DeadSea ? 0xd2ba92 : 0x84909a;
                const RGB Trim=Quiet ? Limestone : Old ? Chalk : Night ? (Side<0 ? Pink : Aqua) :
                               J%12<6 ? Chalk : City==Eilat ? 0x079cac : 0xd64c3a;
                if (Old && !Road)
                {
                    Strip(-.56,.014,-.31,.014,J%6 ? 0x998773 : 0xac9881);
                    if (J%28==0)
                    {
                        for (int K=0;K<6;++K)
                        {
                            const V P=A.At(K*.115,Side*(A.W-.57),.033);
                            Quad(Iron,P,P+A.X*.065,P+A.X*.065+A.Y*.33,P+A.Y*.33);
                        }
                    }
                }
                Strip(-.31,.023,-.18,.023,Old ? 0xad8057 : Gold);
                if (!Bazaar) Strip(0,-.04,.05,Top-.14,Base);
                Strip(.05,Bazaar ? -.045 : Top-.14,.05,Top,Trim,Night ? Lit : Painted);
                Strip(.05,Top,.46,Top,Trim);
                Strip(.46,Top,.46,-.08,Base);
                const bool Beach=(City==Eilat || City==DeadSea) && Side>0;
                const double Shelf=Roof ? 1. : Beach ? 4. : 9.;
                const RGB Soil=Old ? 0xcab297 : City==Eilat || City==DeadSea ? 0xf4d39a :
                               Night ? 0x746578 : City==Haifa ? 0x789056 : 0x9d9566;
                Strip(.46,-.045,Shelf,-.045,Soil,Old ? Flagstone : Painted);
                if (Old && !Roof && S>=606 && S<780 && Side<0 && J%14==6)
                {
                    const Frame Court=A.Move(0,-A.W-5.3);
                    Box(Court,0xbf9b79,0,0,-1,4.14,3.25,1.4);
                    Box(Court,Chalk,0,0,.4,4.28,3.36,.17);
                    Box(Court,0x758046,0,0,.57,3.65,2.69,.23);
                }
                // An open water side has a sloped beach and a pale salt line. Other
                // courses fall away into planted slopes, or a deep roof parapet.
                if (Beach)
                {
                    V P=A.At(0,A.W+Shelf,-.045), Q=B.At(0,B.W+Shelf,-.045);
                    V T=B.At(0,B.W+14), L=A.At(0,A.W+14);
                    T.Z=L.Z=.28;
                    Quad(Soil,P,Q,T,L);
                    Quad(City==DeadSea ? Chalk : 0xbdeee6,L,T,T+B.Y*3.+V{0,0,-.4},L+A.Y*3.+V{0,0,-.4});
                }
                else
                {
                    if (Roof && (S==270 || S==468))
                    {
                        const Frame& EndCap=S==270 ? A : B;
                        const V Near=EndCap.At(0,Side*(EndCap.W+1),-.045);
                        const V Far=EndCap.At(0,Side*(EndCap.W+15),-.045);
                        Quad(Base,Near,Far,Far.Up(-26),Near.Up(-26));
                        Quad(Base,Far,Near,Near.Up(-26),Far.Up(-26));
                    }
                    Strip(Shelf,-.045,Roof ? Shelf : 15.,Roof ? -20. : -7.,Roof ? Base : Soil);
                    Strip(Roof ? Shelf : 15.,Roof ? -20. : -7.,Roof ? Shelf : 15.,-240.,Base);
                }
            }
        }

        void FinishLine()
        {
            const Frame F=Sample(Length-26);
            for (int Side : {-1,1})
            {
                Box(F,Ink,0,Side*(F.W+.85),-1,.8,.8,8.7);
                Box(F,Aqua,-.43,Side*(F.W+.85),.5,.08,.42,6.4,Lit);
            }
            Box(F,Ink,0,0,5.8,.85,F.W*2+2.6,1.9);
            for (int I=0; I<20; ++I)
            {
                const double A=I/10.-1, B=(I+1)/10.-1;
                for (int J=0; J<3; ++J)
                {
                    const RGB C=(I+J)%2 ? Ink : Chalk;
                    const Frame L=Sample(Length-26+.56*(J-1)), R=Sample(Length-26+.56*J);
                    Quad(C,L.At(0,A*L.W,.042),R.At(0,A*R.W,.042),R.At(0,B*R.W,.042),L.At(0,B*L.W,.042));
                    if (C==Chalk) Box(F,C,-.45,(A+B)*F.W*.5,5.88+J*.58,.09,F.W*.1,.58,Lit);
                }
            }
        }
        void Lamp(const Frame& F, RGB C)
        {
            Box(F,Iron,0,0,-.42,.15,.15,5.8);
            Box(F,Iron,0,-.59,5.23,.17,1.35,.15);
            Box(F,C,0,-1,5.04,.47,.88,.2,Lit);
        }
        void Pennants(const Frame& F, double Height)
        {
            const double W=F.W+1.2;
            for (int Side : {-1,1}) Box(F,Iron,0,Side*W,-.4,.09,.09,Height+1.);
            for (int I=0; I<14; ++I)
            {
                const double L=W*(I/7.-1), R=L+W/7.;
                auto Cord=[&](double A){ return F.At(0,A,Height+.6*A*A/(W*W)); };
                const V P=Cord(L), Q=Cord(R), T=Cord((L+R)*.5).Up(-.55);
                Quad(Ink,P,Q,Q.Up(.045),P.Up(.045));
                const RGB C=I%3==0 ? Gold : I%3==1 ? Aqua : Pink;
                Emit(Painted,C,P,Q,T,nullptr); Emit(Painted,C,T,Q,P,nullptr);
            }
        }

        virtual void Cypress(const Frame& F, double H)
        {
            Box(F,0x775137,0,0,-1,.32,.32,3);
            for (int J=0; J<6; ++J)
            {
                const double A=J*Tau/6, B=(J+1)*Tau/6;
                const V K=F.At(std::cos(A),std::sin(A),H*.4), L=F.At(std::cos(B),std::sin(B),H*.4);
                Emit(Painted,J%2 ? Leaf : 0x32583e,K,L,F.P.Up(H),nullptr);
                Emit(Painted,0x305339,L,K,F.P.Up(.65),nullptr);
            }
        }
        // Windows and shading ledges are on the street-facing side, not decals
        // repeated across every wall. The plinth reaches below a downhill street.
        void House(const Frame& F, double W, int Floors, RGB C, bool Neon=false)
        {
            const double H=Floors*3.35;
            const bool Stone=City==Jerusalem;
            const int Style=int(Random()*7);
            const double Foundation=Stone ? std::min(-8.,-F.P.Z-6.) : -8.;
            Box(F,C,0,4,Foundation,W,8,H-Foundation);
            if (Stone)
            {
                // The downhill approach looks onto backs and end walls. Continue
                // the openings below the nominal floor on the distant terraces.
                for (int Side : {-1,1,0})
                {
                    const Frame Face=Side==0 ? F.Move(0,8).Rotate(Tau/2) :
                        F.Move(Side*W*.5,4).Rotate(Side*Tau/4);
                    const int N=Side==0 ? std::max(2,int(W/3.6)) : 2;
                    const double Span=Side==0 ? W : 8.;
                    const int First=Side==0 && W>20 ? -2 : 0;
                    for (int J=First; J<Floors; ++J) for (int K=0; K<N; ++K)
                    {
                        const double X=((K+.5)/N-.5)*Span, Z=J*3.35+.84;
                        const V L=Face.At(X-.6,-.045,Z), R=Face.At(X+.6,-.045,Z);
                        Quad(J%2 ? 0x476573 : 0x536a6b,L,R,R.Up(1.54),L.Up(1.54));
                        Emit(Painted,0x476573,L.Up(1.54),R.Up(1.54),Face.At(X,-.045,Z+2.04),nullptr);
                    }
                }
            }
            Box(F,Chalk,0,4,H-.5,W+.5,8.6,.52);
            if (Stone && Style%2) Stamp(CityKit::Roof,F.Move(0,4,H),1.3);
            else Box(F,0xa98872,W*.18,4,H,W*.35,3,1.04);
            if (Stone)
            {
                // Limestone quoins, staggered by half a stone at the corner.
                for (int K=0; K*1.05<H-.5; ++K)
                {
                    const double Left=-W*.5+.04, Right=Left+(K%2 ? .79 : 1.15);
                    Quad(K%3 ? 0xe3bf94 : 0xc59c75,F.At(Left,-.055,K*1.05),F.At(Right,-.055,K*1.05),
                         F.At(Right,-.055,K*1.05+1.),F.At(Left,-.055,K*1.05+1.));
                }
            }
            const int Windows=std::max(2,int(W/3));
            for (int J=0; J<Floors; ++J)
            {
                const double Z=J*3.35+.76;
                for (int I=0; I<Windows; ++I)
                {
                    const double X=((I+.5)/Windows-.5)*W;
                    const bool Light=Neon && Random()>.57;
                    const RGB Glass=Light ? 0xffb553 : J%2 ? 0x354b5b : 0x366671;
                    Quad(Glass,F.At(X-.78,-.03,Z),F.At(X+.78,-.03,Z),F.At(X+.78,-.03,Z+1.84),F.At(X-.78,-.03,Z+1.84),Light ? Lit : Painted);
                    if (Stone && J<2)
                    {
                        // Project the limestone reveal past the pane to catch a sunlit edge.
                        for (int Side : {-1,1})
                        {
                            V A=F.At(X+Side*.77,-.045,Z), B=F.At(X+Side*.87,-.18,Z);
                            if (Side<0) std::swap(A,B);
                            Quad(Side<0 ? 0xb08c6b : 0xe7ccb0,A,B,B.Up(1.85),A.Up(1.85));
                        }
                        for (double U : {-.38,.0,.38})
                        {
                            const V A=F.At(X+U-.027,-.074,Z), B=A+F.X*.054;
                            Quad(0x253739,A,B,B.Up(1.84),A.Up(1.84));
                        }
                        const V L=F.At(X-.78,-.081,Z+1.38), R=L+F.X*1.56;
                        Quad(Iron,L,R,R.Up(.067),L.Up(.067));
                        Quad(Chalk,F.At(X-.9,-.22,Z-.13),F.At(X+.9,-.22,Z-.13),
                             F.At(X+.9,-.22,Z),F.At(X-.9,-.22,Z));
                    }
                    if (Stone && J==1 && Style%3==1 && I%2==0) Stamp(CityKit::Shutters,F.Move(X,-.04,Z));
                    if (Stone && J==0 && I==Style%Windows)
                    {
                        Box(F,Style%2 ? 0x397674 : 0x915333,X,-.11,-.5,1.61,.22,3.1);
                        Box(F,Gold,X+.57,-.25,1.25,.11,.12,.11);
                    }
                    if (Stone && (Style%2 || J==0))
                    {
                        const V A=F.At(X-.78,-.03,Z+1.84), B=F.At(X+.78,-.03,Z+1.84);
                        Emit(Painted,Glass,A,B,F.At(X,-.03,Z+2.37),nullptr);
                    }
                }
                if (Style%3 || J==0) Box(F,Neon && J==0 ? Pink : Limestone,0,-.16,Z-.26,W+.18,.63,.17,Neon && J==0 ? Lit : Painted);
                if ((Neon || City==Haifa) && J>0 && (J+Style)%3==0)
                {
                    Box(F,Chalk,0,-.94,Z-.31,W*.64,1.95,.24);
                    Box(F,Iron,0,-1.88,Z+.74,W*.64,.1,.08);
                    for (int K=-4; K<=4; ++K) Box(F,Iron,K*W*.077,-1.88,Z-.09,.075,.08,.91);
                }
            }
            if (Neon)
            {
                Box(F,Ink,0,-.17,2.91,W*.75,.41,.89);
                Box(F,Random()<.5 ? Pink : Aqua,0,-.43,3.13,W*.66,.12,.4,Lit);
            }
        }

#include "JerusalemEntrance.inl"
#include "JerusalemMarket.inl"
        // Keep the left promenade open in front of the two exterior signs.
        static bool PromenadeOpening(int S)
        {
            return (S>=1190 && S<=1228) || (S>=1520 && S<=1565);
        }
        void JerusalemStreet(int S, const Frame& F)
        {
            if (S>=70 && S<105) return;
            if (S>=105 && S<150) { GateSquare(S,F); return; }
            if (S>=150 && S<=260) { DavidStreet(S,F); return; }
            const bool Roof=S>=270 && S<472;
            const bool Plaza=S>=745 && S<990, Outside=S>=1050 && S<1580;
            // Shop fronts use local +Y into the building on both sides of the road.
            // Thin insets are front faces only. Silhouettes use solid geometry.
            auto Panel=[&](const Frame& T, RGB Color, double X, double Y, double Z, double W, double H)
            {
                const V A=T.At(X-W*.5,Y,Z), B=T.At(X+W*.5,Y,Z);
                Quad(Color,A,B,B.Up(H),A.Up(H));
            };
            auto Lantern=[&](const Frame& T, double Drop)
            {
                const V Top=T.P.Up(-Drop);
                Box(T,0x51372b,0,0,-Drop,.055,.055,Drop);
                for (int J=0; J<6; ++J)
                {
                    auto Rim=[&](int I){ return T.At(.235*std::cos(I*Tau/6),.235*std::sin(I*Tau/6),-Drop-.22); };
                    const V A=Rim(J), B=Rim(J+1);
                    Emit(Painted,0x71422c,A,B,Top,nullptr);
                    Quad(J%2 ? 0xffc665 : 0xff9639,A.Up(-.39),B.Up(-.39),B,A,Lit);
                    Emit(Painted,0x8d5733,B.Up(-.39),A.Up(-.39),Top.Up(-.85),nullptr);
                }
            };
            auto Clothes=[&](const Frame& T, int Pattern)
            {
                for (int J=-1; J<=1; J+=2) Box(T,Iron,J*2.6,0,-1.95,.068,.068,2);
                Box(T,Ink,0,0,0,5.25,.038,.038);
                const RGB Linen[]={0x963649,0x398698,Chalk,0x244269,0xe3a049};
                for (int J=0; J<5; ++J)
                {
                    const double X=J-2., H=J%2 ? .64 : 1.12;
                    const V A=T.At(X-.4,0,0), B=T.At(X+.4,0,0);
                    const V C=T.At(X+.51,-.18,-H), D=T.At(X-.35,-.18,-H);
                    const RGB Dye=Linen[(J+Pattern)%5];
                    Quad(Dye,A,D,C,B); Quad(Dye,B,C,D,A);
                }
            };
            if (S>=285 && S<=310 && S%5==0)
            {
                // Stacked chevrons follow the actual rise of the ramp.
                for (int Sign : {-1,1})
                {
                    const Frame A=Sample(S-1), B=Sample(S+1), C=Sample(S+1.55), D=Sample(S-.45);
                    const V P=A.At(0,Sign*3.5,.055), Q=B.At(0,0,.055), R=C.At(0,0,.055), T=D.At(0,Sign*3.5,.055);
                    if (Sign>0) Quad(Gold,P,Q,R,T,Lit); else Quad(Gold,T,R,Q,P,Lit);
                }
            }
            for (int Sign : {-1,1})
            {
                auto Side=[&](double Offset, double Z=0)
                {
                    return F.Move(0,Sign*(F.W+Offset),Z).Rotate(Sign<0 ? Tau/2 : 0);
                };
                const int Style=S/5+(Sign<0 ? 5 : 0);
                const RGB Dyes[]={0xad323e,0x137577,0xb46629,0x374d7c,0x873d53,0x327557,0xc18229};
                const RGB Dye=Dyes[(Style*3+S/20)%7];
                const RGB Stone[]={0xcba980,0xdab993,0xe6cda8,0xd1ad88,0xe7cda0};
                if (S>=495 && S<=600)
                {
                    const Frame Col=Side(1.85);
                    Stamp(CityKit::Column,Col,.94);
                    Box(Col,0xb5926c,0,0,6.23,5.45,1.52,.42);
                    Box(Col,Chalk,0,0,6.65,5.48,1.86,.19);
                    if (S%15==0) House(Side(7),15.25,2,0xd0a67d);
                    // Recessed archways behind the freestanding colonnade.
                    Box(Col,Stone[Style%5],0,2.76,6.13,5.35,4.58,.32);
                    Box(Col,Limestone,-2.44,4.49,-1,.66,1.04,7.27);
                    Panel(Col,0x513934,0,4.66,-.48,4.28,4.06);
                    for (int J=0; J<8; ++J)
                    {
                        auto Arc=[&](int I, double R){ return Col.At(R*std::cos(I*Tau/16),3.96,3.57+R*std::sin(I*Tau/16)); };
                        const V L=Arc(J,2.14), R=Arc(J+1,2.14);
                        Quad(Stone[(J+Style)%5],L,Arc(J,2.55),Arc(J+1,2.55),R);
                        Quad(0x9e7d60,L,R,R+Col.Y*.71,L+Col.Y*.71);
                        Emit(Painted,0x523d36,L+Col.Y*.7,R+Col.Y*.7,Col.At(0,4.66,3.57),nullptr);
                    }
                    if (Style%2) Lantern(Col.Move(0,2.7,6.14),1.63);
                    else Stamp(CityKit::Stall,Col.Move(0,2.73),.85,1,Dye);
                }
                else if (Roof)
                {
                    if (S%15==0)
                    {
                        const double Deck=-1.75-(Style%4)*.71;
                        const Frame Terrace=Side(3.3,Deck);
                        House(Terrace.Move(0,0,-6.7),15,2,Stone[Style%5]);
                        Box(Terrace,Limestone,0,0,0,15,.44,.81);
                        Box(Terrace,Chalk,0,0,.81,15.08,.57,.15);
                        if (Style%4==0) Clothes(Terrace.Move(-3,.44,2.75),Style);
                        if (Style%4==1) Stamp(CityKit::Fig,Terrace.Move(-4,2),.83);
                        if (Style%4==2) Stamp(CityKit::Roof,Terrace.Move(-4,3),1.05);
                        // Rooftop solar collectors tilted toward the street.
                        const Frame Solar=Terrace.Move(4.55,1.07);
                        Box(Solar,Iron,0,1,.03,2.36,.17,1.6);
                        Box(Solar,Chalk,0,1,1.49,2.44,.79,.7);
                        for (int J=-1; J<=1; ++J)
                        {
                            const V L=Solar.At(J*.74-.34,-.55,.21), R=L+Solar.X*.68;
                            const V Up=Solar.Y*1.42+V{0,0,1.22};
                            Quad(0x23415a,L,R,R+Up,L+Up);
                        }
                    }
                }
                else if (Outside)
                {
                    if (Sign>0)
                    {
                        const Frame Wall=Side(6);
                        Box(Wall,0xb59171,0,0,-10,6.1,4,22);
                        Box(Wall,Limestone,0,0,11.7,6.1,4.5,.56);
                        for (int J=0; J<18; ++J)
                        {
                            const double Z=J*.675-.5;
                            for (int K=0; K<5; ++K)
                            {
                                const double X=-3.02+K*1.44-(J%2)*.69;
                                const double L=std::max(X,-3.02), R=std::min(X+1.405,3.02);
                                if (R<=L) continue;
                                const RGB Stones[]={0xb99577,0xb69272,0xc09d7e,0xbc997a,0xc19d7d};
                                const RGB C=Stones[(J*13+K*7+J*K+S/5)%5];
                                Quad(C,Wall.At(L,-2.036,Z),Wall.At(R,-2.036,Z),
                                     Wall.At(R,-2.036,Z+.645),Wall.At(L,-2.036,Z+.645));
                            }
                        }
                        if (S%15==0) Box(Wall,Ink,0,-2.08,7,.46,.18,1.7);
                        for (int I=-1; I<=1; ++I) Box(Wall,Limestone,I*1.7,0,12.25,.88,3.8,1.17);
                        if (S%65==0) Box(Wall,0xceaa80,0,0,-4,8,7,20);
                        // Stepped stone buttresses and planting in the wall's shadow.
                        if (S%25==0 && S%65!=0)
                        {
                            Box(Wall,0xc5a27f,0,-2.49,-.85,2.18,1.18,5.44);
                            Box(Wall,Limestone,0,-2.47,4.59,2.42,1.35,.35);
                            Box(Wall,0xcca982,0,-2.32,4.94,1.84,.91,4.31);
                            Box(Wall,Chalk,0,-2.32,9.25,2,.98,.23);
                        }
                        if (Style%5<3 && S%65!=0)
                        {
                            Box(Wall,0xac8669,0,-3.27,-.7,5.28,1.36,1.58);
                            Box(Wall,Limestone,0,-3.27,.88,5.33,1.49,.21);
                            if (Style%5==1) Stamp(CityKit::Fig,Wall.Move(0,-3.44,.4),.79);
                            else for (int J=-1; J<=1; ++J) Cypress(Wall.Move(J*1.54,-3.31,.58),2.2+.54*((Style+J)%4));
                        }
                    }
                    else
                    {
                        if (S%15==0)
                        {
                            const double Height=6+Random()*6;
                            if (!PromenadeOpening(S)) Cypress(Side(5),Height);
                        }
                        if (Style%7==0 && S%15!=0 && !PromenadeOpening(S)) Stamp(CityKit::Fig,Side(3.9),1.3);
                        if (Style%4!=0)
                        {
                            const Frame Bank=Side(2.45);
                            Box(Bank,Stone[Style%5],0,0,-1.4,5.2,1.6,2.43);
                            Box(Bank,Chalk,0,0,1.03,5.26,1.73,.18);
                        }
                    }
                }
                else if (Plaza || (S>600 && S<745))
                {
                    // No objects between the driver's left shoulder and the plaza.
                    if (Sign>0 && S>=685 && S%15==0) House(Side(6),14,2,Limestone);
                    if (Sign>0 && S>=665 && S%25==0) Cypress(Side(2),7);
                }
                else
                {
                    // Include half a frontage at each end of the right-hand citadel vista.
                    if (Sign>0 && S>=2005 && S<=2080) continue;
                    const int GateDistance=std::min({std::abs(S-81),std::abs(S-1025),std::abs(S-1598)});
                    // The landing of each banner is 5 m wide. Keep even its ends out of the gate reserve.
                    if (GateDistance<15) continue;
                    if (GateDistance<=26)
                    {
                        const Frame Approach=Side(2.17);
                        Box(Approach,Stone[Style%5],0,0,-1,4.92,2.3,2.17);
                        Box(Approach,Chalk,0,0,1.17,5,2.42,.22);
                        if (GateDistance>17)
                        {
                            Box(Approach,0x594737,0,0,1.26,.14,.14,4.28);
                            Box(Approach,0x594737,0,-.51,5.47,.16,1.27,.14);
                            Lantern(Approach.Move(0,-1,5.48),.27);
                            Panel(Approach,0xa13d38,0,-.12,2.31,.77,2.48);
                            Panel(Approach,Gold,0,-.13,2.49,.77,.12);
                        }
                        continue;
                    }
                    if (S%15==0)
                    {
                        const Frame Home=Side(4);
                        const int Floors=2+int(Random()*3);
                        House(Home,15,Floors,Stone[Style%5]);
                        const double X=Style%2 ? 3 : -3;
                        // Carved doorway and a shallow stoop in front of the ground-floor ledge.
                        const Frame Door=Home.Move(0,-.58);
                        Box(Door,Stone[(Style+1)%5],0,.13,-.72,2.88,.61,3.81);
                        Panel(Door,0x543e37,0,-.2,.17,1.86,1.85);
                        for (int J=0; J<8; ++J)
                        {
                            auto Fan=[&](int I, double R){ return Door.At(R*std::cos(I*Tau/16),-.21,2+R*std::sin(I*Tau/16)); };
                            const V L=Fan(J,.93), R=Fan(J+1,.93);
                            Quad(Stone[(Style+J)%5],L,Fan(J,1.24),Fan(J+1,1.24),R);
                            Emit(Painted,0x34414a,L,R,Door.At(0,-.21,2),nullptr);
                        }
                        for (int J : {-1,1})
                        {
                            Panel(Door,Dye,J*.45,-.22,.23,.86,1.71);
                            Panel(Door,0x4e392d,J*.45,-.23,.42,.6,1.29);
                            Panel(Door,Dye,J*.45,-.24,.49,.5,1.16);
                            Box(Door,Gold,J*.18,-.26,1.11,.095,.09,.13);
                        }
                        Box(Door,Limestone,0,-.4,-.51,2.66,1.07,.8);
                        if (Style%5==1 || Style%7==0)
                        {
                            // An enclosed projecting bay breaks the run of open balconies.
                            Box(Home,0x896449,X,-.46,3.44,4.7,1.02,2.79);
                            Box(Home,Chalk,X,-.54,6.23,4.99,1.2,.21);
                            for (int J=-2; J<=2; ++J)
                            {
                                Panel(Home,0x31515c,X+J*.86,-.99,4.14,.76,1.71);
                                Panel(Home,Limestone,X+J*.86,-1,5.3,.76,.07);
                                Panel(Home,Dye,X+J*.86,-.99,3.63,.76,.35);
                            }
                        }
                        else
                        {
                            // A projecting stone balcony with iron rails and planted boxes.
                            Box(Home,0x977457,X,-.72,3.34,5.67,1.62,.29);
                            Box(Home,Chalk,X,-.8,3.63,5.88,1.74,.17);
                            Box(Home,Iron,X,-1.62,4.79,5.76,.095,.095);
                            for (int J=-5; J<=5; ++J)
                                Panel(Home,Iron,X+J*.56,-1.62,3.78,.078,1.05);
                            for (int J : {-1,1})
                            {
                                Box(Home,Iron,X+J*2.78,-.84,4.79,.08,1.6,.09);
                                Box(Home,0xaa573e,X+J*1.8,-1.6,4.46,1.36,.43,.36);
                                Box(Home,0x406939,X+J*1.8,-1.63,4.82,1.28,.49,.29);
                                Panel(Home,Style%2 ? 0xe04250 : 0xad3365,X+J*1.8,-1.9,4.93,.94,.18);
                            }
                            if (Style%4==0) Clothes(Home.Move(X,-1.24,5.88),Style);
                            if (Style%4==1) Lantern(Home.Move(X,-1.06,3.35),.35);
                        }
                        if (Style%4==2 && S%35!=0) Stamp(CityKit::Fig,Home.Move(-X,-1.91),.86);
                        for (int J=-2; J<=2; ++J)
                        {
                            if (J*3==X || (Style+J)%3==0) continue;
                            for (int K : {-1,1})
                            {
                                const double U=J*3+K*1.12;
                                Panel(Home,Dye,U,-.32,4.1,.61,1.86);
                                for (double Z : {4.35,5.57}) Panel(Home,0x443e35,U,-.33,Z,.64,.1);
                            }
                        }
                        if (Style%2 && S%35!=0)
                        {
                            const Frame Canopy=Home.Move(-X,0,0);
                            const V A=Canopy.At(-1.7,-2.37,2.48), B=A+Home.X*3.4;
                            const V C=Canopy.At(1.7,-.04,3.11), D=C-Home.X*3.4;
                            Quad(Dye,A,B,C,D); Quad(Dye,D,C,B,A);
                            Panel(Canopy,Dye,0,-2.37,2.24,3.4,.25);
                            Panel(Canopy,Chalk,0,-2.38,2.29,3.4,.047);
                        }
                    }
                    if (S%20==0 && S%35!=0)
                    {
                        const Frame Post=Side(1.43);
                        Box(Post,0x423b37,0,0,-.54,.14,.14,5.41);
                        Box(Post,0x423b37,0,-.51,4.78,.14,1.2,.13);
                        Lantern(Post.Move(0,-.97,4.82),.29);
                    }
                    if (S%35==0) Cypress(Side(2.5),8.5);
                }
            }
        }

#include "JerusalemPlaza.inl"
#include "JerusalemPlaces.inl"
        void OldCity()
        {
            const double North=Sample(0).P.Y-5;
            auto Local=[&](double X, double Y, double Z) { return Frame{{X,North+Y,Z}}; };
            JaffaPassage();
            StreetDetails();
            Stamp(CityKit::DungGate,Sample(1025),1.06);
            Stamp(CityKit::ZionGate,Sample(1598),1.06);
            // Above the rooftops, enlarge the dome and move it toward the
            // line of sight down David Street. Keep its octagonal base visible.
            Stamp(CityKit::Sanctuary,Local(613,-60,38),1.8);
            RooftopFlag(Local(613,-60,102.8));
            Box(Local(613,-60,38),0xcaa883,0,0,-45,112,106,44);
            // A low parapet and cypresses frame the tiled octagon from the west.
            Box(Local(557,-60,37),Limestone,0,0,-43,2,106,44);
            for (int I=0; I<7; ++I)
                Cypress(Local(561,-103+I*14,37),6+(I*7)%5);
            Stamp(CityKit::Minaret,Local(572,-101,37),1.35);
            // A nearer ridge closes the valley below the far skyline. Its
            // foot stays outside the course even on the Dung Gate approach.
            const Frame Valley=Local(264,198,0);
            for (int Ring=0; Ring<2; ++Ring)
            {
                auto Point=[&](int I, bool Top)
                {
                    const double A=Tau*I/112;
                    const double R=490+Ring*175+(Top ? 120 : 0);
                    const double Z=48+Ring*48+14*std::sin(A*5)+11*std::cos(A*7)+4*std::sin(A*18);
                    return Valley.At(R*std::cos(A),R*.83*std::sin(A),Top ? Z : -7);
                };
                for (int I=0; I<112; ++I)
                {
                    const RGB C=Ring ? 0xb69580 : 0xa9a076;
                    Quad(C,Point(I,true),Point(I+1,true),Point(I+1,false),Point(I,false));
                    Hillside(Ring,I,Point(I,true),Point(I,false));
                }
            }
            // Let the racers see the white dome straight out of the colonnade.
            // The course skirts the north side of our widened square.
            Stamp(CityKit::Hurva,Local(367,217,32),1.08);
            Box(Local(367,217,32),Limestone,0,0,-40,98,58,39.8);
            for (int I=0; I<5; ++I)
            {
                Box(Local(365,202,32),Chalk,0,I*1.1,-.2,27,1.12,.26+I*.19);
                Cypress(Local(342+I*11,235,32),9);
            }
            // Sidna Omar and the four turrets of Dormition mark opposite turns.
            Stamp(CityKit::Minaret,Local(346,215,32),.98);
            Stamp(CityKit::Dormition,Local(116,434,34),1.3);
            // Bring the stone terraces down the southern face of the mount.
            for (int I=0; I<8; ++I)
            {
                const Frame Portico=Local(563+I*13,-6,13);
                Box(Portico,0xd9b992,0,0,-19,13.1,5,43);
                Box(Portico,Limestone,0,0,23.6,13.2,5.8,.55);
                for (int K=0; K<3; ++K)
                {
                    const V A=Portico.At(K*4-5.2,2.54,9), B=A+V{2.5,0,0};
                    Quad(0x755845,B,A,A.Up(5.1),B.Up(5.1));
                    Emit(Painted,0x755845,B.Up(5.1),A.Up(5.1),A.Up(6.4)+V{1.25,0,0},nullptr);
                }
            }
            // Step the western retaining face down to the roof street, leaving the
            // overlook and the sightline across the plaza open.
            for (int I=0;I<9;++I)
            {
                const Frame Court=Local(491+I*8,-2+(I%3)*3,15).Rotate(Tau/2);
                const double H=7+(I*5)%9;
                Box(Court,I%2 ? 0xc6a47c : 0xe0c49c,0,0,-21,8.2,12,21+H);
                Box(Court,Chalk,0,0,H,8.42,12.5,.31);
                Box(Court,0xb49777,0,0,H+.25,8.28,12.36,.71);
                if (I%3==0) Stamp(CityKit::Roof,Court.Move(0,.45,H+.95),.95);
                for (int K=-1;K<=1;++K) for (int L=0;L<2;++L)
                {
                    const V A=Court.At(K*2.3-.67,-6.07,H-3.3-L*3.65),B=A+Court.X*1.34;
                    Quad(0x514339,A,B,B.Up(1.81),A.Up(1.81));
                    Emit(Painted,0x514339,A.Up(1.81),B.Up(1.81),(A+B)*.5+V{0,0,2.46},nullptr);
                    Quad(Chalk,A.Up(-.16),B.Up(-.16),B,A);
                }
            }
            const Frame Plaza=Local(603,78,13);
            PrayerGroups(Plaza);
            Box(Plaza,0x86684e,6,3,.04,31,.21,1.48);
            Box(Plaza,0xccad87,6,3,1.52,31,.28,.16);
            Box(Plaza,0xd8c6a8,0,0,-21,79,145,21,Flagstone);
            // A raked forecourt joins the back of the plaza to the overlook.
            for (int I=828; I<966; I+=2)
            {
                const Frame A=Sample(I), B=Sample(I+2);
                const V L=A.At(0,-A.W-1,-.32), R=B.At(0,-B.W-1,-.32);
                const V U{567.,North+7+(I-828),12.95};
                const V T=U+V{0,2,0};
                for (int J=0;J<15;++J)
                {
                    const double A0=J/15., A1=(J+1)/15.;
                    const RGB Pavers[]={0xd9c4a2,0xd6c1a4,0xdac6aa,0xe2c9ac};
                    Quad(Pavers[(J*7+I/2+I*J)%4],L+(U-L)*A0,L+(U-L)*A1,R+(T-R)*A1,R+(T-R)*A0,Flagstone);
                }
            }
            // Seven deep courses with drafted margins, followed by much
            // smaller stones. Taper the wall back without open ends or seams.
            Box(Plaza,0x9c8165,31,0,-8,16,160,30);
            constexpr RGB Blocks[]={0xdabf9e,0xd0b796,0xdec8a8,0xceb598,0xcdb091,0xe1c7a2};
            for (int Row=0; Row<21; ++Row)
            {
                const bool Lower=Row<7;
                const double Z=Lower ? Row*1.65 : 11.55+(Row-7)*.745;
                const double H=Lower ? 1.59 : .69;
                double Y=-80;
                for (int I=0; Y<79.99; ++I)
                {
                    const int Key=Row*37+I*19+I*I*7+Row*I;
                    double R=std::min(80.,Y+(Lower ? 3.2 : 1.2)+(Key%21)*(Lower ? .17 : .082));
                    if (R>79.1) R=80;
                    const double X=22.16+Row*.032+(Key%4)*.022;
                    const V A=Plaza.At(X,R-.04,Z), B=Plaza.At(X,Y,Z);
                    const RGB C=Blocks[Key%6];
                    Quad(C,A,B,B.Up(H),A.Up(H));
                    if (Lower)
                    {
                        const V L=Plaza.At(X-.087,R-.21,Z+.14), D=Plaza.At(X-.087,Y+.17,Z+.14);
                        Quad(Blocks[(Key+1)%6],L,D,D.Up(H-.28),L.Up(H-.28));
                        Quad(0xbda184,A,B,D,L);
                        Quad(0xf1dbba,L.Up(H-.28),D.Up(H-.28),B.Up(H),A.Up(H));
                        Quad(C,A,L,L.Up(H-.28),A.Up(H));
                        Quad(C,D,B,B.Up(H),D.Up(H-.28));
                    }
                    if (Row>2 && Row<16 && Key%19==1)
                    {
                        // Hanging caper plants grow from the joints.
                        for (int K=-1; K<=1; ++K)
                        {
                            const V Root=Plaza.At(X-.22,Y+.52+K*.25,Z+.04);
                            Emit(Painted,K ? 0x718046 : 0x4a6134,Root+V{0,.41,.24},
                                 Root+V{0,-.41,.24},Root+V{-.29,.13*K,-.46-(Key%6)*.13},nullptr);
                        }
                    }
                    Y=R;
                }
            }
            Box(Plaza,0xdec7ab,30.5,0,21.91,17.4,160,.38);
            for (int I=0; I<17; ++I)
            {
                const Frame Grove=Plaza.Move(29+(I*5)%9,I*9-74,22.23);
                if (I%3==1) Cypress(Grove,6+I%5);
                else Stamp(CityKit::Fig,Grove,1.6+.27*(I%4));
            }
            // Shallow tiers, pale paving joints and shade canopies. Keep the
            // central axis of the overlook free of buildings and race props.
            for (int Row=0; Row<4; ++Row)
                Box(Plaza,Chalk,-34+Row*1.9,0,0,2,145,1.5-.35*Row);
            for (int I=-14; I<15; ++I)
                Box(Plaza,0xc6ac8d,-3,I*5,.01,49,.08,.023);
            for (int I=-5; I<5; ++I)
                Box(Plaza,0xc6ac8d,I*5,0,.012,.075,144,.027);
            for (int I : {0,1,6})
            {
                const Frame Shade=Plaza.Move(9,-58+I*8);
                Box(Shade,0x786a5b,0,0,0,.16,.16,4.4);
                for (int J=0; J<4; ++J)
                {
                    const Frame Roof=Shade.Rotate(J*Tau/4);
                    const V A=Roof.At(3.6,-3.6,3.18), B=Roof.At(3.6,3.6,3.18);
                    Emit(Painted,0xf2e6ce,A,B,Roof.At(0,0,4.5),nullptr);
                    Emit(Painted,0xcbb696,B,A,Roof.At(0,0,4.5),nullptr);
                    Quad(0xe6d1b4,A.Up(-.27),B.Up(-.27),B,A);
                }
            }
            // The timber approach at the south end rises to the mount.
            for (int I=0; I<16; ++I)
            {
                const Frame Walk=Plaza.Move(-24+I*2.97,46);
                const double Z=1+I*.93;
                for (int Side : {-1,1})
                {
                    Box(Walk,0x6a4c39,0,Side*2.2,0,.26,.26,Z+3.36);
                    const V A=Walk.At(0,Side*2.19,Z), B=Walk.At(3,Side*2.19,Z+.94);
                    if (Side>0) Quad(0x986b45,B,A,A.Up(1.36),B.Up(1.36));
                    else Quad(0x986b45,A,B,B.Up(1.36),A.Up(1.36));
                }
                const V A=Walk.At(0,-2.55,Z+3.34), B=Walk.At(3,-2.55,Z+4.28);
                const V D=Walk.Y*5.1;
                Quad(0x72675b,A,B,B+D,A+D);
                Quad(0x513f30,A+D,B+D,B,A);
            }
            // Citadel beside the road, seen again from the finish.
            const Frame Tower=Local(-5,37,37);
            Box(Tower,0xb48b65,0,0,-10,31,21,24);
            Box(Tower,Limestone,0,0,14,17,14,8);
            // The two approaches see opposite sides of the citadel. Wrap the
            // cornices and embrasures around the corners of both tiers.
            for (int Tier=0; Tier<2; ++Tier)
            {
                const double W=Tier ? 17 : 31, D=Tier ? 14 : 21, Z=Tier ? 22 : 14;
                Box(Tower,0x977558,0,0,Z-1.06,W+.24,D+.24,.36);
                Box(Tower,0xe6c9a3,0,0,Z-.7,W+.86,D+.86,.76);
                for (int J=0; J<4; ++J)
                {
                    const double Span=J%2 ? D : W;
                    const Frame Wall=Tower.Rotate(J*Tau/4).Move(0,-(J%2 ? W : D)*.5,Z);
                    const int Count=int(Span/3.9);
                    for (int I=0; I<Count; ++I)
                    {
                        const double U=Span*((I+.5)/Count-.5);
                        Box(Wall,0xd5b58c,U,-.14,-1.65,.64,.49,.68);
                        Box(Wall,0x977555,U,-.04,-5.45,1.35,.14,2.63);
                        Box(Wall,0x49382e,U,-.13,-5.31,.76,.1,2.28);
                        Box(Wall,0xe3c8a0,U,-.18,-5.57,1.64,.45,.28);
                        Box(Wall,0xe3c8a0,U,-.18,-3.02,1.59,.45,.34);
                        if (Tier) Box(Wall,0xd4b28b,U,1,.04,1.76,1.75,1.28);
                        else
                        {
                            Box(Wall,0xc09c76,U,-.21,-14,1.01,.64,6.76);
                            Box(Wall,0xdab993,U,-.22,-7.3,1.24,.78,.51);
                            Box(Wall,0x624d3e,U,-.56,-10.8,.25,.12,1.77);
                        }
                    }
                }
            }
            Stamp(CityKit::Minaret,Tower.Move(3,-2,22),1.07);
            for (int Side : {-1,1})
            {
                for (int I=-3; I<=3; ++I) Box(Tower,Limestone,I*4.5,Side*9,14,2.25,2,2.4);
                for (int I=-2; I<=2; ++I) Box(Tower,Limestone,Side*14,I*4,14,2,2.1,2.4);
            }
        }

#include "JerusalemBlocks.inl"

        void TowerBlock(const Frame& F, double W, double H, bool Night)
        {
            Box(F,Night ? 0x272743 : 0x598296,0,0,-18,W,W,H+18);
            for (int I=4; I<H; I+=5)
            {
                const bool Glow=Night && Random()>.56;
                Box(F,Glow ? 0xffb45b : 0xb4c3bb,0,0,I,W+.48,W+.48,Glow ? 1.32 : .46,Glow ? Lit : Painted);
            }
            Box(F,Iron,0,0,H,W*.75,W*.75,3.6);
            Box(F,Night ? Pink : Chalk,0,0,H+3.6,.38,.38,7,Night ? Lit : Painted);
        }

        void Boulevard(int S, const Frame& F)
        {
            for (int Sign : {-1,1})
            {
                const Frame Edge=F.Move(0,Sign*F.W).Rotate(Sign<0 ? Tau/2 : 0);
                if (S%20==0)
                {
                    if ((S/20+Sign)%4==0) Stamp(CityKit::Bauhaus,Edge.Move(0,14),1,1+Random()*.5);
                    else House(Edge.Move(0,8),17,3+int(Random()*4),Random()<.5 ? 0xa190aa : 0xc5afaa,true);
                }
                if (S%30==0) Stamp(CityKit::Fig,Edge.Move(0,3),1.2,1.22);
                if (S%30==15) Lamp(Edge.Move(0,1.7),Sign<0 ? Aqua : Pink);
                if (S%60==10)
                {
                    const Frame Cafe=Edge.Move(0,4);
                    Stamp(CityKit::Stall,Cafe,1,1,0x158890);
                    Box(Cafe,Gold,0,-1.52,2.57,4.6,.06,.11,Lit);
                }
                if (S%120==0) TowerBlock(Edge.Move(0,39),20,38+Random()*68,true);
            }
            if (S%45==0)
            {
                Pennants(F,6);
                for (int I=-5; I<=5; ++I) Box(F,I%2 ? Gold : Pink,0,I,5.86+.014*I*I,.17,.17,.22,Lit);
            }
        }

        void Carmel(int S, const Frame& F)
        {
            const int Sign=(S<285 || (S>580 && S<1040) || (S>1430 && S<1930)) ? 1 : -1;
            const Frame Hill=F.Move(0,Sign*F.W).Rotate(Sign<0 ? Tau/2 : 0);
            if (S%20==0 && S<2180) House(Hill.Move(0,6),17,2+int(Random()*4),Random()<.55 ? Limestone : 0xe3dccc);
            if (S%15==0) Cypress(Hill.Move(0,2),6+Random()*7);
            if (S%30==0) Lamp(Hill.Move(0,1),Chalk);
            if (S%35==10 && (S<700 || S>860)) Stamp(CityKit::Fig,F.Move(0,-Sign*(F.W+4)),.9);
            if (S%50==0 && S>2170)
            {
                Stamp(CityKit::Crane,F.Move(0,-50,-4).Rotate(1.3),.86);
                for (int I=0; I<5; ++I) Box(Hill,I%2 ? 0xcb5d3e : 0x25767c,I*5,13,-4,4.8,12,7+I%3*2.7);
            }
        }

        void Coast(int S, const Frame& F)
        {
            const Frame Land=F.Move(0,-F.W).Rotate(Tau/2);
            if (City==Eilat)
            {
                if (S%20==0) Stamp(CityKit::Palm,Land.Move(0,2.2).Rotate(Random()*Tau),1,.93+Random()*.46);
                if (S%40==10) Stamp(CityKit::Palm,F.Move(0,F.W+2.6).Rotate(Random()*Tau),1,.84);
                if (S%60==0 && (S<720 || S>1640)) Stamp(CityKit::Hotel,Land.Move(0,23),1,.74+Random()*.78);
                if (S%30==15)
                {
                    Box(Land,Chalk,0,3,-.5,.11,.11,3);
                    for (int J=0; J<10; ++J)
                    {
                        auto Edge=[&](int I) { return Land.At(1.9*std::cos(I*Tau/10),3+1.9*std::sin(I*Tau/10),2.13); };
                        const V A=Edge(J), B=Edge(J+1), Tip=Land.At(0,3,2.86);
                        const RGB C=J%2 ? Chalk : S%60==15 ? 0xf24e55 : 0x0099b3;
                        Emit(Painted,C,A,B,Tip,nullptr); Emit(Painted,C,B,A,Tip,nullptr);
                    }
                }
                if (S%55==0)
                {
                    Frame Boat=F.Move(0,34+Random()*18).Rotate(Random()*Tau);
                    Boat.P.Z=0;
                    Stamp(CityKit::Sloop,Boat,.65+Random()*1.4);
                }
            }
            else
            {
                if (S%40==0 && (S<960 || S>1250))
                {
                    Stamp(S%80==0 ? CityKit::Mesa : CityKit::Crag,Land.Move(0,34,-5).Rotate(Random()*Tau),.75+Random()*.45,.7+Random()*1.4);
                    Stamp(CityKit::Crag,Land.Move(5,72,-17).Rotate(Random()*Tau),1.7,1.2+Random()*.8);
                }
                if (S%65==0 && (S<600 || S>1940)) Stamp(CityKit::Palm,Land.Move(0,4),.83);
                if (S%15==0)
                {
                    Frame Salt=F.Move(0,18+Random()*9).Rotate(Random()*Tau);
                    Salt.P.Z=-.62;
                    for (int I=0; I<4; ++I) Box(Salt,I%2 ? Chalk : 0xe6e7da,Random()*5,Random()*3,0,1+Random()*4,1.6,.8+Random()*1.6);
                    if (S>=955 && S<=1250)
                    {
                        const Frame Reef=Land.Move(0,6,-.25).Rotate(Random()*Tau);
                        for (int I=0; I<6; ++I)
                        {
                            const double R=1+Random()*2;
                            Box(Reef.Rotate(I*.53),I%2 ? Chalk : 0xebdfcd,I*.42,0,-1,R,1.6,1.6+Random()*2.7);
                        }
                    }
                }
            }
        }

        void Highway(int S, const Frame& F)
        {
            const bool Tunnel=S>=3110 && S<=3270;
            if (Tunnel)
            {
                for (int Sign : {-1,1})
                {
                    Box(F,Iron,0,Sign*(F.W+1.2),-1,6.5,1,9.7);
                    Box(F,Limestone,0,Sign*(F.W+.62),.62,6.4,.1,.46);
                    if (S%10==0) Box(F,Chalk,0,Sign*(F.W-.4),6.8,2,.55,.28,Lit);
                }
                Box(F,0x535362,0,0,7.35,6.5,F.W*2+3.4,1.2);
                return;
            }
            if (S%45==0) Lamp(F.Move(0,F.W+1.4),Gold);
            if (S<440 && S%60==0)
            {
                TowerBlock(F.Move(0,F.W+26),19,40+Random()*63,false);
                TowerBlock(F.Move(0,-F.W-31),21,25+Random()*74,false);
            }
            if (S>=500 && S<1200 && S%35==0)
            {
                Stamp(CityKit::Palm,F.Move(0,F.W+4).Rotate(Random()*Tau),1.22);
                if (S%70==0) Stamp(CityKit::Fig,F.Move(0,-F.W-5),1.34);
            }
            if (S>1200 && S<3850 && S%15==0)
            {
                Cypress(F.Move(0,-F.W-4),4+Random()*9);
                if (S%30==0) Cypress(F.Move(0,F.W+4),5+Random()*6);
            }
            if (S%20==0 && S>=3850)
            {
                House(F.Move(0,-F.W-6).Rotate(Tau/2),18,4+int(Random()*4),Limestone);
                Stamp(CityKit::Fig,F.Move(0,-F.W-2.8),1.25);
            }
            if (S%450==150)
            {
                for (int Sign : {-1,1}) Box(F,Iron,0,Sign*(F.W+1),-1,.3,.3,9);
                Box(F,Iron,0,0,7,.4,F.W*2+2,.4);
                for (int Sign : {-1,1})
                {
                    Box(F,0x1766a0,-.3,Sign*3.25,5.6,.29,6.2,2.6);
                    Box(F,Chalk,-.49,Sign*3.25,6.15,.1,.26,1.47);
                    Emit(Painted,Chalk,F.At(-.56,Sign*3.25,5.8),F.At(-.56,Sign*3.25-.74,6.59),F.At(-.56,Sign*3.25+.74,6.59),nullptr);
                }
            }
        }

        void Horizon()
        {
            const Frame Center{Sample(Length*.5).P};
            const bool Water=City==Eilat || City==DeadSea || City==Haifa;
            Frame Base=Center;
            Base.P.Z=Water ? 0 : -4;
            Quad(Water ? 0x23a5b7 : 0x958463,Base.At(-3800,-2800),Base.At(3800,-2800),
                 Base.At(3800,2800),Base.At(-3800,2800),Water ? Sea : Painted);
            if (City==Eilat || City==DeadSea)
            {
                // The mainland is north of this coast. Trace the boundary in
                // world north rather than letting the outside of a bend fold.
                for (int S=0; S<Length; S+=5)
                {
                    const V A=Sample(S).P, B=Sample(std::min(S+5.,Length)).P;
                    const V P{A.X,A.Y,.42}, Q{B.X,B.Y,.42};
                    const V R{B.X,Center.P.Y-1600,.42}, T{A.X,Center.P.Y-1600,.42};
                    Quad(0xe5b679,T,R,Q,P);
                }
            }
            if (City==Haifa)
            {
                const double Y=Sample(0).P.Y;
                Quad(0x779154,{-1300,Y-850,.1},{1750,Y-850,.1},{1750,Y+380,223},{-1300,Y+380,223});
            }
            for (int Ring=0; Ring<2; ++Ring)
            {
                const double R=Ring ? 2400 : 1650;
                auto Ridge=[&](int I)
                {
                    const double A=Tau*I/96;
                    const double H=(City==Eilat ? 295 : City==DeadSea ? 230 : 155)+Ring*116;
                    return Base.At(R*std::cos(A)*(City==Intercity ? 1.65 : 1),R*std::sin(A),
                                   H*(1+.26*std::sin(A*11)+.13*std::sin(A*35)+.15*std::cos(A*7)));
                };
                for (int I=0; I<96; ++I)
                {
                    const V A=Ridge(I), B=Ridge(I+1);
                    const RGB C=City==Eilat || City==DeadSea ? (Ring ? 0xc48979 : 0xbd7351) :
                                City==Jerusalem ? 0xb29577 : 0x648072;
                    const V P=(A-Base.P)*.78, Q=(B-Base.P)*.78;
                    const V U=Base.At(P.X,P.Y,-10), L=Base.At(Q.X,Q.Y,-10);
                    // The camera is inside the ring. Its outward winding was
                    // visible in two-sided previews but culled by the game.
                    Quad(C,A,B,L,U);
                }
            }
            if (City==Jerusalem) OldCity();
            if (City==Haifa)
            {
                // Descending terraces across the Carmel bend.
                const Frame Garden=Sample(865).Move(0,-51,1).Rotate(.45);
                for (int I=0; I<8; ++I)
                {
                    Box(Garden,0xe1c19c,I*6,-6,-55,6.1,56,55-I*2.3);
                    Box(Garden,Leaf,I*6,-6,-I*2.3,6,53,.35);
                    Box(Garden,Chalk,I*6,-6,-I*2.3,6,4,.42);
                    for (int Sign : {-1,1}) Cypress(Garden.Move(I*6,-6+Sign*8,-I*2.3),6);
                }
                Stamp(CityKit::Shrine,Garden.Move(0,-6,0),1.14);
            }
            if (City==Intercity)
            {
                const Frame Airport=Sample(855).Move(0,-58);
                Box(Airport,Limestone,0,0,-38,9,9,65);
                Box(Airport,Iron,0,0,27,17,17,1);
                Box(Airport,0x3a6474,0,0,28,15,15,5);
                Box(Airport,Chalk,0,0,33,17,17,1);
                Box(Airport,Ink,0,0,34,.34,.34,9);
                Box(Airport,0xbdc8cb,90,-30,-40,135,50,48);
                Box(Airport,0x305a77,90,-30,8,135,50,5);
                Box(Airport,Chalk,90,-30,13,138,53,1);
                Stamp(CityKit::Strings,Sample(3940).Move(0,7,6));
            }
            if (City==DeadSea)
            {
                // The salt-encrusted "dead tree" on its own white island.
                // Overscale it for the view from the long, open salt-flat bend.
                Frame Island=Sample(1105).Move(0,38);
                Island.P.Z=1.24;
                for (int I=0; I<12; ++I)
                    Box(Island.Rotate(I*Tau/12),I%2 ? Chalk : 0xf2eddc,4,0,-2,12.7,4,2.4+.12*(I%3)+.008*I);
                auto Branch=[&](V A, V B, double Width)
                {
                    for (int I=0; I<6; ++I)
                    {
                        const V U{std::cos(I*Tau/6)*Width,std::sin(I*Tau/6)*Width,0};
                        const V T{std::cos((I+1)*Tau/6)*Width,std::sin((I+1)*Tau/6)*Width,0};
                        Quad(0x82624b,A+U,A+T,B+T*.58,B+U*.58);
                    }
                };
                const V Fork=Island.At(1,0,5);
                Branch(Island.P,Fork,.72);
                for (int I=0; I<5; ++I)
                {
                    const Frame Arm=Island.Rotate(I*2.4);
                    const V Elbow=Arm.At(2.7,0,7+I%3), Tip=Arm.At(5,.9,9+I%4);
                    Branch(Fork,Elbow,.36);
                    Branch(Elbow,Tip,.21);
                    Branch(Elbow,Arm.At(3,-1,11+I%3),.16);
                    Branch(Tip,Arm.At(6,-.25,11+I%4),.105);
                }
                const Frame Fortress=Sample(1440).Move(0,-111,-15);
                Stamp(CityKit::Mesa,Fortress,2.6,1.25);
                for (int I=-2; I<3; ++I) Box(Fortress,Limestone,I*8,0,110,7,19,9+I*2);
            }
            Flush();
        }

        void Build(Town Name, double Distance)
        {
            City=Name; Length=Distance;
            Horizon();
            if (Name==Jerusalem) MappedQuarters();
            for (int I=0; I<Length; ++I)
            {
                if (I%2==0)
                {
                    // Follow the launch lip at the survey resolution.
                    if (Name==Jerusalem && I>=278 && I<344)
                    {
                        Section(I,I+1.);
                        Section(I+1.,I+2.);
                    }
                    else Section(I,std::min(I+2.,Length));
                }
                if (I%5==0)
                {
                    const Frame F=Sample(I);
                    switch (City)
                    {
                        case Jerusalem: JerusalemStreet(I,F); break;
                        case Haifa: Carmel(I,F); break;
                        case Rothschild: Boulevard(I,F); break;
                        case Eilat: case DeadSea: Coast(I,F); break;
                        case Intercity: Highway(I,F); break;
                    }
                }
                if (I%160==159) Flush();
            }
            FinishLine();
            Flush();
        }
    };

#ifndef CITY_OFFLINE
    class Runtime final : public Builder
    {
        ARaceEnvironment& World;
        const Race::FCourse& Course;
        FVector Origin;
        bool Moving=false, Banner=false;
        void BeginMotion(V Pivot,bool Flag) override
        {
            Flush();
            Origin=FVector(Pivot.X,Pivot.Y,Pivot.Z);
            Moving=true;
            Banner=Flag;
        }
        void EndMotion() override
        {
            Flush();
            Origin=Course.C[0];
            Moving=false;
        }
        FProcMeshSection Sections[NumFinishes];
        UMaterialInterface* Materials[NumFinishes]{};
        uint8 Linear[256]{};
        FName CourseTag;
#include "JerusalemLife.inl"

        Frame Sample(double S) const override
        {
            const Race::FSpot F=Course.At(float(S));
            return {{F.P.X,F.P.Y,F.P.Z},{F.Right.Y,-F.Right.X,0},{F.Right.X,F.Right.Y,0},F.Half};
        }
        bool Street(double S) const override { return Course.Street(float(S)); }
        void Emit(Finish M, RGB Color, V A, V B, V C, const V* D) override
        {
            const FVector P(A.X,A.Y,A.Z), Q(B.X,B.Y,B.Z), R(C.X,C.Y,C.Z);
            const FVector N=FVector::CrossProduct(Q-P,R-P).GetSafeNormal();
            if (N.IsNearlyZero()) return;
            const bool Old=City==Jerusalem;
            const int Red=(Color>>16)&255, Green=(Color>>8)&255, Blue=Color&255;
            // Only large, warm stone faces receive block joints. Preserve trim,
            // flags, glazing, painted shop signs and the gold tile roof.
            if (Old && M==Painted && Red>=172 && Red>=Green && Green>=Blue &&
                // Keep the large individually drafted Kotel blocks at their true scale.
                !(A.X>622 && A.X<627 && A.Y-Origin.Y>-16 && A.Y-Origin.Y<160) &&
                Red-Blue>=16 && Red-Blue<110 && Blue>=96 && FMath::Abs(N.Z)<.72 &&
                FVector::CrossProduct(Q-P,R-P).SizeSquared()>.32 && (Q-P).SizeSquared()<10000.)
                M=Masonry;
            FProcMeshSection& Part=Sections[M];
            const FVector Along=FVector(-N.Y,N.X,0).GetSafeNormal();
            const bool Slab=Old && M==Paving;
            const FVector Across=FVector::CrossProduct(N,(Q-P).GetSafeNormal());
            const FProcMeshTangent Tangent(M==Masonry ? Along : Slab ? Across : (Q-P).GetSafeNormal(),M==Masonry || Slab);
            const FColor Tint(Linear[(Color>>16)&255],Linear[(Color>>8)&255],Linear[Color&255],255);
            auto Add=[&](const FVector& Point, double U, double T)
            {
                if (M==Flagstone) { U=Point.X*1.33; T=(Point.Y-Origin.Y)*1.33; }
                if (M==Masonry)
                {
                    U=FVector::DotProduct(Along,Point-Origin);
                    T=-Point.Z;
                }
                FProcMeshVertex& Vertex=Part.ProcVertexBuffer.AddDefaulted_GetRef();
                Vertex.Position=(Point-Origin)*100.;
                Vertex.Normal=N; Vertex.Tangent=Tangent; Vertex.Color=Tint; Vertex.UV0=FVector2D(U,T);
                Part.SectionLocalBox+=Vertex.Position;
            };
            const uint32 Start=Part.ProcVertexBuffer.Num();
            const double W=D ? (FVector(D->X,D->Y,D->Z)-P).Size()*.5 : .5;
            const double T=(Q-P).Size();
            const double L=Slab ? PaverLeft : -W, H=Slab ? PaverRight : W;
            const double StartV=Slab ? PaverStart : RoadDistance, EndV=Slab ? PaverEnd : RoadDistance+T;
            Add(P,L,StartV); Add(Q,L,EndV); Add(R,H,EndV);
            // Blender and the authoring coordinates use positive cross products.
            // Unreal's procedural mesh front faces use the opposite index order.
            Part.ProcIndexBuffer.Append({Start,Start+2,Start+1});
            if (D)
            {
                Add(FVector(D->X,D->Y,D->Z),H,StartV);
                Part.ProcIndexBuffer.Append({Start,Start+3,Start+2});
            }
            if (M==Asphalt || (M==Paving && City!=Jerusalem)) RoadDistance+=T;
        }
        double RoadDistance=0;
        void Flush() override
        {
            UProceduralMeshComponent* Mesh=nullptr;
            int32 Slot=0;
            for (int I=0; I<NumFinishes; ++I)
            {
                auto& Part=Sections[I];
                if (Part.ProcVertexBuffer.IsEmpty()) continue;
                if (!Mesh)
                {
                    Mesh=NewObject<UProceduralMeshComponent>(&World);
                    Mesh->ComponentTags.Add(TEXT("CityWorld"));
                    Mesh->ComponentTags.Add(CourseTag);
                    Mesh->SetupAttachment(World.GetRootComponent());
                    Mesh->SetRelativeLocation(Origin*100.);
                    Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
                    Mesh->SetCanEverAffectNavigation(false);
                }
                Part.bEnableCollision=false;
                Mesh->SetProcMeshSection(Slot,Part);
                Mesh->SetMaterial(Slot++,Materials[I]);
                Part.Reset();
            }
            if (Mesh)
            {
                Mesh->RegisterComponent();
                if (Moving && Banner) World.RooftopBanner=Mesh;
                else if (Moving) World.PrayerRows.Add(Mesh);
            }
        }
    public:
        Runtime(ARaceEnvironment& E, const Race::FCourse& C, Town Name)
            : World(E), Course(C), Origin(C.C[0]), CourseTag(*C.Id)
        {
            for (int I=0; I<256; ++I)
                Linear[I]=FLinearColor::FromSRGBColor(FColor(I,I,I)).ToFColor(false).R;
            auto Load=[](const TCHAR* Asset)
            {
                return LoadObject<UMaterialInterface>(nullptr,*FString::Printf(TEXT("/Game/Race/Materials/%s.%s"),Asset,Asset));
            };
            Materials[Painted]=Load(TEXT("M_Building"));
            Materials[Asphalt]=Load(TEXT("M_Road"));
            if (Name==Jerusalem)
            {
                Materials[Paving]=JerusalemStone::Make(Materials[Painted],&World,true);
                Materials[Flagstone]=Materials[Paving];
                Materials[Masonry]=JerusalemStone::Make(Materials[Painted],&World,false);
            }
            else Materials[Paving]=Load(TEXT("M_PromTrack"));
            Materials[Sea]=Load(TEXT("M_Pool"));
            Materials[Lit]=Materials[Painted];
            if (Materials[Painted])
            {
                auto* Glow=UMaterialInstanceDynamic::Create(Materials[Painted],&World);
                Glow->SetScalarParameterValue(TEXT("Glow"),Name==Rothschild ? 2800.f : 9600.f);
                Materials[Lit]=Glow;
            }
            Build(Name,C.Length);
            if (Name==Jerusalem) Populate();
        }
    };
#endif
}

#ifndef CITY_OFFLINE
void Show(ARaceEnvironment& World, const Race::FCourse& Course)
{
    static const TCHAR* const Ids[]={TEXT("jerusalem"),TEXT("haifa"),TEXT("rothschild"),TEXT("eilat"),TEXT("deadsea"),TEXT("intercity")};
    int32 Index=INDEX_NONE;
    for (int32 I=0; I<UE_ARRAY_COUNT(Ids); ++I) if (Course.Id==Ids[I]) Index=I;
    TInlineComponentArray<UProceduralMeshComponent*> Components(&World);
    bool bPresent=false;
    for (auto* Mesh : Components)
    {
        if (!Mesh->ComponentHasTag(TEXT("CityWorld"))) continue;
        if (Index!=INDEX_NONE && Mesh->ComponentHasTag(FName(*Course.Id))) bPresent=true;
        else
        {
            // Release the CPU mesh even if GC is deferred during fast menu cycling.
            Mesh->UnregisterComponent();
            Mesh->ClearAllMeshSections();
            Mesh->DestroyComponent();
        }
    }
    if (Index!=Jerusalem || !bPresent)
    {
        World.PrayerRows.Reset();
        World.RooftopBanner.Reset();
        TInlineComponentArray<UInstancedStaticMeshComponent*> Life(&World);
        for (auto* Mesh : Life)
            if (Mesh->ComponentHasTag(TEXT("OldCityLife"))) Mesh->DestroyComponent();
    }
    if (Index==INDEX_NONE || Course.C.IsEmpty()) return;
    const Town City=static_cast<Town>(Index);
    if (City==Jerusalem)
    {
        World.Haze->SetFogDensity(.0085f);
        World.Haze->SetStartDistance(6500.f);
        World.Haze->SetFogInscatteringColor(FLinearColor(.74f,.78f,.88f)*2600.f);
    }
    if (City==Rothschild)
    {
        World.Set(true);
        World.Sun->SetIntensity(1400.f);
        World.Sun->SetLightColor(FLinearColor(.48f,.42f,.95f));
        World.Sky->SetIntensity(560.f);
        World.Haze->SetFogInscatteringColor(FLinearColor(.29f,.19f,.48f)*95.f);
        World.Grade->Settings.AutoExposureMinBrightness=9.2f;
        World.Grade->Settings.AutoExposureBias=-.58f;
        World.Grade->Settings.BloomIntensity=.65f;
    }
    FVector Center=Course.At(Course.Length*.5f).P*100.;
    Center.Z=-2000;
    World.Dome->SetWorldLocation(Center);
    if (!bPresent) Runtime Scene(World,Course,City);
}
#endif
}
