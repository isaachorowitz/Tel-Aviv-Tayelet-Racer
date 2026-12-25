// David Street. Shared edge samples keep the vault closed on curves. The
// first bend is in daylight, followed by a stone arch, roof lights and plaster.
void DavidStreet(int S,const Frame& F)
{
    const int Bay=(S-95)/5;
    const bool Open=S<170 || S==195 || S>=250;
    const bool Slats=(S>=185 && S<195) || (S>=225 && S<250);
    const Frame A=Sample(S-2.5),B=Sample(S+2.5);
    const RGB Dye[]={0x891c32,0x1f5149,0xab542f,0x23466a,0x692848,0x957343,0x2e8885,0x62372c,0xdad0aa};
    auto Panel=[&](const Frame& P,RGB C,double X,double Y,double Z,double W,double H)
    {
        const V L=P.At(X-W*.5,Y,Z), R=L+P.X*W;
        Quad(C,L,R,R.Up(H),L.Up(H));
    };
    auto Wire=[&](const Frame& P,double H,double Dip)
    {
        for (int K=-5;K<5;++K)
        {
            auto At=[&](int I){return P.At(.12*std::sin(I*.6),I*(P.W+.9)/5,H-Dip*(1-I*I*.04));};
            const V L=At(K),R=At(K+1);
            Quad(0x26232a,L,L.Up(.035),R.Up(.035),R);
            Quad(0x26232a,R,R.Up(.035),L.Up(.035),L);
        }
    };
    auto Arch=[](const Frame& T,int J,double Inset)
    {
        const double Angle=(J-8)*Tau/32;
        return T.At(0,(T.W+.55-Inset)*std::sin(Angle),3.42+(2.65-Inset)*std::cos(Angle));
    };
    if (!Open && !Slats)
    {
        const bool Portal=S==170 || S==200;
        for (int J=0;J<16;++J)
        {
            const V L=Arch(A,J,0), R=Arch(A,J+1,0);
            Quad(0x81725f,Arch(B,J,0),Arch(B,J+1,0),R,L);
            Quad(S<185 ? 0xc9b99f : 0x937255,L,R,Arch(B,J+1,0),Arch(B,J,0));
            if (Portal || S==180 || S==220)
            {
                const double D=Portal ? .34 : .16;
                const V U=Arch(A,J,D), W=Arch(A,J+1,D);
                Quad(J%3 ? 0xd8bd95 : 0xc39c71,L,R,W,U);
                Quad(0x917357,U,W,W+A.X*.58,U+A.X*.58);
                if (Portal)
                {
                    const V X=L.Up(9.-(L.Z-A.P.Z)),Y=R.Up(9.-(R.Z-A.P.Z));
                    Quad(0xd1b694,R,L,X,Y);
                    Quad(0xc8a883,Arch(A,J,-.42)-A.X*.045,Arch(A,J+1,-.42)-A.X*.045,R-A.X*.045,L-A.X*.045);
                }
            }
        }
        if (Portal) Box(A,Limestone,0,0,8.99,.67,F.W*2+3,.27);
        if (Bay%2==0)
        {
            Box(F,0x44382d,0,0,5.85,.49,.49,.22);
            Box(F,0xffdb89,0,0,5.7,.38,.38,.16,Lit);
        }
    }
    if (S==170)
    {
        const Frame Tile=A.Move(-.31,-A.W-.92,3.03).Rotate(-Tau/4);
        Box(Tile,0x686533,0,0,-.59,1.76,.21,1.18);
        Box(Tile,0xfff0cf,0,-.13,-.54,1.66,.06,1.08);
        for (double Z : {-.18,.18}) Box(Tile,0xbe9c62,0,-.17,Z,1.65,.01,.015);
        TileLetters(Tile.Move(0,-.194),JerusalemSigns::David,148,96,1.62,1.07,0x242134);
        const Frame Map=A.Move(-.68,1.24,4.51).Rotate(-Tau/4);
        for (int K : {-1,1}) Box(Map,Ink,K*.69,0,.45,.028,.028,2.32);
        Box(Map,0x222932,0,0,-.49,2.52,.09,1.01);
        for (double Z : {-.49,.46}) Box(Map,0x159fae,0,-.06,Z,2.54,.024,.049);
        TileLetters(Map.Move(.19,-.067),JerusalemSigns::Wall,184,75,2.,.86,0xfff9ef);
        const V Arrow=Map.At(-1.,-.07,.02);
        Emit(Painted,Chalk,Arrow+Map.X*.17,Arrow-Map.X*.17,Arrow.Up(.21),nullptr);
        Panel(Map,Chalk,-1.,-.071,-.18,.073,.26);
    }
    if (Slats)
    {
        // Galvanized trusses, translucent openings and corrugated roof panels.
        for (int Side : {-1,1})
        {
            auto Eave=[&](const Frame& T,double Taper)
                { return T.At(0,Side*(T.W+.87)*Taper,6.17-Taper*1.68); };
            const V L=Eave(A,1),R=Eave(B,1),U=Eave(A,.19),W=Eave(B,.19);
            Quad(0x686d65,L,R,W,U); Quad(0x656760,U,W,R,L);
            for (int K=0;K<6;++K)
            {
                const V P=L+(R-L)*(K/6.),Q=U+(W-U)*(K/6.);
                Quad(Iron,P,Q,Q.Up(-.11),P.Up(-.11));
                Quad(Iron,P.Up(-.11),Q.Up(-.11),Q,P);
            }
            Box(F,0x364442,0,Side*.66,5.72,5.21,.12,.25);
        }
        Box(A,0x363d3b,0,0,4.46,.13,2*F.W+1.9,.21);
    }
    if (Open || Bay%4==1) Wire(F,Open ? 6.29 : 4.72,.41+.13*(Bay%4));
    if (S==170 || S==200) Wire(A.Move(-.54,0),5.49,.85);
    for (int Sign : {-1,1})
    {
        const int Key=Bay*17+(Sign<0 ? 31 : 5)+(Bay*Bay*7)%13;
        const Frame Wall=F.Move(0,Sign*(F.W+.17)).Rotate(Sign<0 ? Tau/2 : 0.);
        const bool Bare=Sign<0 && S<=155;
        const double H=Open ? 6.9+(Key%4)*1.32 : 7.5;
        if (Open && S%10==0) House(Wall.Move(0,2.98),10.64,2+Key%2,Limestone);
        if (Bare)
        {
            Box(Wall,0xc9ab86,0,1.88,-.4,5.18,3.18,6.47);
            Box(Wall,Chalk,0,1.82,6.05,5.23,3.3,.23);
            if (S%10==0) Stamp(CityKit::Fig,Wall.Move(-1,1.65,5.8),.72);
        }
        else
        {
            const RGB Canvas=Dye[Key%9];
            const double Front=.08+(Key%5)*.087;
            const Frame Shop=Wall.Move(.04,Front);
            Box(Shop,0x31231e,0,2.16,-.25,5.25,.27,3.83);
            Box(Shop,0xc4ab87,0,1.66,3.28,5.31,2.68,H-3.28);
            Box(Shop,0x665446,0,.89,3.12,4.88,1.86,.19);
            Box(Shop,0xede7ca,0,-.04,3.07,3.47,.08,.073,Lit);
            for (int K=0;K<3;++K)
                Box(Shop,0x97623e,0,1.69,.54+.61*K,4.4,.74,.08);
            if (Open)
            {
                const V L=Shop.At(-2.39,-.12,3.01),R=Shop.At(2.39,-.12,3.01);
                const V T=Shop.Y*1.38+V{0,0,.56};
                Quad(Canvas,L,R,R+T,L+T); Quad(Canvas,L+T,R+T,R,L);
                Panel(Shop,Canvas,0,-.12,2.73,4.79,.29);
                Panel(Shop,0xe5c395,0,-.13,2.8,4.79,.038);
                const Frame Window=Shop.Move(Key%2 ? -.78 : .8,.31,4.36);
                Box(Window,0x3c4d51,0,0,0,1.54,.12,1.89);
                Box(Window,Chalk,0,0,-.13,1.86,.44,.15);
                for (int K=-3;K<=3;++K) Box(Window,0x201e18,K*.207,-.1,0,.034,.036,1.91);
                if (Key%2==0) Stamp(CityKit::Shutters,Window.Move(0,-.15));
            }
            // The thresholds descend in short stone steps beside the smooth cart lane.
            for (int I=0;I<3;++I)
            {
                Box(Wall,I%2 ? 0xd6c4a5 : 0xc8b99f,0,.22+.365*I,-.22,5.08,.37,.305+I*.094);
                Box(Wall,0xf0d9b7,0,.062+.365*I,.065+I*.094,5.08,.08,.046);
            }
            const Frame Counter=Shop.Move(Key%2 ? -.76 : .76,.71);
            Box(Counter,0x604332,0,0,.2,2.58,.87,.65);
            Box(Counter,0xb7915e,0,0,.85,2.66,.98,.076);
            const int Kind=Key%5;
            for (int K=0;K<5;++K)
            {
                const double X=(K-2)*.51;
                if (Kind==1)
                {
                    const RGB Spice[]={0xd75023,0xffb728,0x9e2734,0x849239,0xebc684};
                    const V Tip=Counter.At(X,0,1.34+.072*((K+Key)%3));
                    for (int J=0;J<8;++J)
                    {
                        auto Rim=[&](int I){return Counter.At(X+.246*std::cos(I*Tau/8),.25*std::sin(I*Tau/8),1.04);};
                        const V L=Rim(J),R=Rim(J+1);
                        Quad(0xb78848,L.Up(-.13),R.Up(-.13),R,L);
                        Emit(Painted,Spice[(K+Key)%5],L,R,Tip,nullptr);
                    }
                }
                else if (Kind==3)
                {
                    for (int J=0;J<3;++J)
                    {
                        const Frame Pot=Counter.Move(X,J*.286-.28,.93);
                        Box(Pot,J==1 ? 0x277689 : 0xb36634,0,0,0,.25,.24,.21+K*.024);
                        Box(Pot,Gold,0,0,.19+K*.024,.29,.28,.042);
                        Box(Pot,0x9d693f,0,0,.23+K*.024,.09,.09,.07);
                    }
                }
                else for (int J=0;J<3+(Key+K)%3;++J)
                    Box(Counter,Dye[(Key+K*3+J)%9],X,.015*(J%2),.93+J*.078,.49,.77,.075);
            }
            // Rows of hanging tunics, scarves and embroidered collars.
            for (int K=0;K<7;++K)
            {
                if ((Key%2 && K>=5) || (!(Key%2) && K<=1)) continue;
                const RGB C=Dye[(Key+K*5)%9];
                const double X=(K-3)*.595, Drop=1.24+(Key+K)%4*.125;
                const Frame Hook=Shop.Move(X,Kind==1 ? 1.26 : .33+.078*(K%3),3.06);
                const V L=Hook.At(-.2,0,-.08),R=Hook.At(.2,0,-.08);
                Quad(C,L,Hook.At(-.289,-.06,-Drop),Hook.At(.289,-.06,-Drop),R);
                Panel(Hook,C,0,-.018,-.52,.57,.39);
                const V Neck=Hook.At(0,-.044,-.47);
                Emit(Painted,0xecbe77,L-Hook.Y*.043,Neck,R-Hook.Y*.043,nullptr);
                Emit(Painted,0x472e2e,L-Hook.Y*.06,Neck.Up(.115)-Hook.Y*.018,R-Hook.Y*.06,nullptr);
                Panel(Hook,0xdca753,0,-.07,-Drop+.082,.54,.036);
                Panel(Hook,0xffdc9e,0,-.071,-Drop+.148,.52,.014);
            }
            if (Kind!=1 && Key%3!=0)
            {
                const Frame Rug=Shop.Move(-Sign*1.91,.46).Rotate(-Tau/4);
                Panel(Rug,0x6d2424,0,0,.49,1.07,2.39);
                Panel(Rug,0xe2ad68,0,-.014,.56,.94,2.25);
                Panel(Rug,Canvas,0,-.027,.63,.82,2.11);
                for (int J=0;J<3;++J)
                {
                    const V O=Rug.At(0,-.047,.99+J*.69);
                    Quad(Chalk,O-Rug.X*.324,O.Up(-.31),O+Rug.X*.324,O.Up(.31));
                    const V D=O-Rug.Y*.012;
                    Quad(0x872a31,D-Rug.X*.204,D.Up(-.202),D+Rug.X*.204,D.Up(.202));
                }
                for (int K=-4;K<=4;++K) Panel(Rug,Chalk,K*.112,0,.38,.037,.13);
            }
        }
        const Frame Pier=Wall.Move(-Sign*2.48,.52);
        Box(Pier,0xcfb28b,0,0,-.33,.46,.82,H+.34);
        Box(Pier,0x9c805d,0,-.17,3.13,.63,.77,.26);
        if (Key%3==1)
        {
            Box(Pier,Iron,0,-.49,.04,.093,.12,4.28);
            Box(Pier,0x77756a,0,-.56,3.65,.48,.28,.61);
        }
        if (Key%4==0)
        {
            Box(Wall,0xb3ac98,1.1,.1,3.62,1.11,.54,.73);
            for (int K=-3;K<=3;++K) Panel(Wall,0x4f5552,1.1,-.18,3.92+.075*K,.91,.036);
        }
    }
}
