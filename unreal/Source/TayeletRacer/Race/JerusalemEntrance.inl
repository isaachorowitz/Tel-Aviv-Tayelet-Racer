// Faces read left to right when looking along the frame's positive Y axis.
template <unsigned N>
void TileLetters(const Frame& Center, const JerusalemSigns::InkRun (&Runs)[N],
                 int W,int H,double Width,double Height,RGB Color)
{
    for (const auto& Run : Runs)
    {
        const V A=Center.At((.5-(Run.X+Run.W)/double(W))*Width,0,(Run.Z/double(H)-.5)*Height);
        const V B=A+Center.X*(Width*Run.W/W);
        Quad(Color,A,B,B.Up(Height/H),A.Up(Height/H));
    }
}

// The pedestrian gate turns left inside the rampart. Fit the chamber to
// the bend so the roof, niches and the two leaves stay outside the race line.
void JaffaPassage()
{
    Stamp(CityKit::Gate,Sample(76),1.06);
    for (int S=78;S<102;S+=2)
    {
        const Frame A=Sample(S),B=Sample(S+2);
        auto Vault=[](const Frame& F,int J,double Rim)
        {
            const double T=(J-8)*Tau/32;
            return F.At(0,(F.W+.65-Rim)*std::sin(T),3.95+(2.6-Rim)*std::cos(T));
        };
        for (int J=0;J<16;++J)
        {
            const V L=Vault(A,J,0),R=Vault(A,J+1,0);
            Quad(0x785f49,L,R,Vault(B,J+1,0),Vault(B,J,0));
            Quad(0x9b8369,Vault(B,J,0),Vault(B,J+1,0),R,L);
            if (S==86 || S==96 || S==100)
            {
                const V U=Vault(A,J,.39),W=Vault(A,J+1,.39);
                Quad(J%3 ? 0xb29875 : 0x9d835f,L,R,W,U);
                Quad(0x755c47,U,W,W+A.X*.64,U+A.X*.64);
                if (S==100)
                {
                    const V P=Vault(B,J,0),Q=Vault(B,J+1,0);
                    Quad(0xd5bb94,P,Q,Q.Up(10.5+B.P.Z-Q.Z),P.Up(10.5+B.P.Z-P.Z));
                }
            }
        }
        for (int Side : {-1,1})
        {
            const Frame F=Sample(S+1);
            const bool Niche=Side>0 && S>=88 && S<94;
            const Frame T=F.Move(0,Side*(F.W+.65)).Rotate(Side<0 ? Tau/2 : 0);
            const double Recess=Niche ? 1.26 : 0;
            Box(T,S%6 ? 0xad9272 : 0xb19975,0,2.1+Recess,-.38,2.81,4.2,10.9);
            if (Niche)
            {
                Box(T,0x907457,0,.69,-.18,2.71,1.68,1.08);
                Box(T,0xc0a17c,0,.69,.89,2.71,1.91,.17);
                Box(T,0xa28969,0,.6,3.84,2.71,1.65,6.71);
            }
            if (S==86 || S==94 || S==100)
            {
                Box(T,0xb69a78,0,.31,-.17,.86,1.42,4.25);
                Box(T,0xceaf86,0,.29,3.77,1.08,1.68,.22);
            }
            if (S==82)
            {
                Box(T,0x48413a,0,-.19,.06,4.62,.18,4.89);
                for (int K=-3;K<=3;++K) Box(T,0x29292b,K*.634,-.294,.09,.041,.045,4.83);
                for (int J=0;J<6;++J)
                {
                    Box(T,0x282728,0,-.303,.26+J*.884,4.64,.053,.092);
                    for (int K=-3;K<=3;++K) Box(T,0x827261,K*.634,-.34,.28+J*.884,.064,.04,.064);
                }
            }
        }
    }
    const Frame F=Sample(91);
    const Frame N=F.Move(0,F.W+.5);
    Box(N,0x817055,0,.82,1.05,3.96,.23,2.78);
    Box(N,0x231f1e,0,.69,1.07,.125,.08,2.04);
    for (int J=0;J<16;++J)
    {
        auto Arc=[&](int K,double R){return N.At(R*std::cos(Tau*K/32),-.04,2.41+R*.85*std::sin(Tau*K/32));};
        const V A=Arc(J,1.72),B=Arc(J+1,1.72),C=Arc(J+1,2.08),D=Arc(J,2.08);
        Quad(J%2 ? 0xb19a7a : 0xbaa080,B,A,D,C);
        Quad(0x74604c,A,B,B+N.Y*.84,A+N.Y*.84);
        Quad(0xae9372,C,D,D.Up(4.35+N.P.Z-D.Z),C.Up(4.35+N.P.Z-C.Z));
    }
    for (int Sign : {-1,1}) Box(N,0xb29773,Sign*1.91,.4,1.04,.39,.91,1.39);
    // Two brass lamps lead the eye toward daylight without covering the slit.
    for (int S : {93,98})
    {
        const Frame Bend=Sample(S);
        const Frame Lamp=Bend.Move(0,Bend.W+.18,3.08);
        Box(Lamp,Iron,0,.07,.62,.065,.62,.06);
        Box(Lamp,Iron,0,-.15,.39,.034,.034,.27);
        Box(Lamp,0xffcb69,0,-.15,0,.24,.24,.39,Lit);
        for (double Z : {-.04,.39}) Box(Lamp,0x66462b,0,-.15,Z,.32,.32,.055);
        for (int J : {-1,1}) Box(Lamp,Iron,J*.116,-.28,0,.024,.024,.39);
    }
    // Iron crowd rail beside the exit and the visitor map on the opposite wall.
    const Frame Rail=Sample(97).Move(0,Sample(97).W+.3);
    for (int J=-5;J<=5;++J) Box(Rail,0x46443f,J*.26,0,.14,.034,.04,1.08);
    for (double Z : {.12,1.04,1.2}) Box(Rail,0x534e41,0,0,Z,2.64,.045,.047);
    for (int J : {-1,1}) Box(Rail,Iron,J*1.16,0,.02,.05,.38,.12);
    const Frame Board=Sample(97).Move(0,-Sample(97).W-.47);
    Box(Board,Ink,0,0,.63,1.62,.21,2.34);
    Box(Board,0xe0d3b9,0,.13,.74,1.43,.045,1.92);
    for (int J=0;J<6;++J) Box(Board,0xb99d74,.21*(J-2),.16,1.06+.105*(J%3),.154,.026,.6+.14*(J%4));
    Box(Board,0x495463,0,.16,2.46,1.32,.03,.13);
}

void GateSquare(int S,const Frame& F)
{
    const Frame Wall=F.Move(0,F.W+1.54);
    Box(Wall,0xc6ac8e,0,1.84,-2,5.69,3.65,12.4);
    Box(Wall,0xdac399,0,1.85,10.38,5.87,3.92,.34);
    if (S%15==0) Box(Wall,0x463d34,0,-.05,5.7,.23,.25,1.92);
    if (S%10==0 && S!=130)
    {
        Box(Wall,0x72665b,0,-.71,0,.28,.28,.89);
        Box(Wall,0xa69783,0,-.71,.89,.33,.33,.11);
    }
    // The hotel has a deep colonnade, balconies and a long balustraded roof.
    const Frame Hotel=F.Move(0,-F.W-3.7).Rotate(Tau/2);
    Box(Hotel,0xceb38d,0,3.33,-1,5.76,7.,14.81);
    Box(Hotel,0x493829,0,-.22,0,4.54,.21,3.48);
    for (int I=-1;I<=1;++I)
    {
        Box(Hotel,0x304449,I*1.36,-.38,.2,1.21,.15,2.96);
        Box(Hotel,0xe0c29c,I*1.36,-.48,2.48,1.31,.09,.089);
    }
    for (int Level=0;Level<3;++Level)
    {
        const double Z=4.06+Level*4.26;
        Box(Hotel,Limestone,0,-.55,Z,5.48,2.51,.31);
        Box(Hotel,0xa48a64,0,-.55,Z-.16,5.43,2.23,.16);
        for (int J=-8;J<=8;++J) Box(Hotel,0x302e29,J*.295,-1.69,Z+.31,.038,.044,.97);
        for (double H : {.45,1.03,1.24}) Box(Hotel,0x332d28,0,-1.69,Z+H,5.19,.065,.051);
        if (Level==2) continue;
        for (int K : {-1,1})
        {
            Box(Hotel,0x887052,K*1.17,-.27,Z+.33,1.8,.24,2.86);
            Box(Hotel,0x304147,K*1.17,-.41,Z+.33,1.51,.11,2.68);
            Box(Hotel,0x957d60,K*1.17,-.49,Z+.33,.076,.076,2.68);
            Box(Hotel,Chalk,K*1.17,-.32,Z+3.19,1.99,.62,.17);
            if ((S/5+K+Level)%3==0)
            {
                Box(Hotel,0x915837,K*1.17,-1.8,Z+.86,.97,.32,.28);
                Box(Hotel,Leaf,K*1.17,-1.8,Z+1.14,.94,.29,.29);
            }
        }
    }
    if (S==120)
    {
        const Frame Name=Hotel.Move(0,-1.9,7.81);
        Box(Name,0xe4c69c,0,0,-.29,5.07,.18,.58);
        TileLetters(Name.Move(0,-.11),JerusalemSigns::Hotel,240,22,4.96,.5,0x28282c);
    }
    Box(Hotel,0xceaf84,2.34,-1.32,-.12,.53,.56,4.05);
    Box(Hotel,Chalk,2.34,-1.32,3.48,.78,.73,.31);
    if (S%15!=0)
    {
        const RGB Canopy=S%10 ? 0x293d59 : 0xa58745;
        Box(Hotel,Canopy,0,-1.69,2.89,3.87,2.08,.16);
        Box(Hotel,Canopy,0,-2.72,2.61,3.87,.09,.32);
        Box(Hotel,0xd5ac6e,0,-2.78,2.67,3.87,.05,.046);
    }
}
