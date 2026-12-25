// Original commemorative panels in the Cardo, not additional race pickups.
// Portraits are layered ceramic silhouettes on a blue and ochre ground.
void CardoGallery(const Frame& F,int Portrait)
{
    constexpr RGB Teal[]={0x14595f,0x84452e,0x314565,0x446555};
    const RGB Copper=0xc0884f, Bronze=0x6c4127, Glaze=0xefd496;
    Box(F,0x633d2d,0,0,-.16,2.28,.33,3.65);
    Box(F,Glaze,0,-.19,.15,2.2,.06,3.28);
    Box(F,Teal[Portrait],0,-.24,.22,2.09,.06,3.15);
    auto Disc=[&](double X,double Z,double W,double H,double D,RGB C)
    {
        auto Rim=[&](int K){return F.At(X+W*std::cos(K*Tau/18),-D,Z+H*std::sin(K*Tau/18));};
        for (int I=0;I<18;++I) Emit(Painted,C,F.At(X,-D,Z),Rim(I),Rim(I+1),nullptr);
    };
    Disc(0,2.18,.934,1.04,.3,Glaze);
    Disc(0,2.18,.88,.985,.31,0x393635);
    Disc(.04,1.56,.666,.303,.33,Copper);
    Disc(.09,2.33,.405,.553,.35,Copper);
    Disc(-.02,2.45,.332,.391,.36,Glaze);
    Emit(Painted,Glaze,F.At(-.26,-.39,2.55),F.At(-.478,-.39,2.276),F.At(-.24,-.39,2.296),nullptr);
    Disc(-.187,2.48,.054,.033,.411,Bronze);
    const RGB Hair=Portrait==2 ? 0xeaddbd : Portrait==0 ? 0x90482c : Bronze;
    for (int K=0;K<7;++K)
    {
        const double T=(K-2)*.464;
        Disc(.074+.343*std::cos(T),2.381+.432*std::sin(T),.14,.133,.42+.002*K,Hair);
    }
    if (Portrait!=1)
        for (int K=-3;K<=3;++K) Disc(-.059+K*.085,2.065,.094,.368-.018*K*K,.45+.004*K,Hair);
    if (Portrait<=1)
    {
        Box(F,Gold,.08,-.49,2.72,.93,.064,.094);
        for (int K=-2;K<=2;++K)
        {
            const V P=F.At(.08+.18*K,-.52,2.802);
            Emit(Painted,Gold,P-F.X*.092,P+F.X*.092,P.Up(.213-.034*std::abs(K)),nullptr);
        }
    }
    if (Portrait==0)
        for (int K=0;K<6;++K) Box(F,Gold,.39+.067*K,-.56,1.52,.028,.04,.29+.062*K);
    if (Portrait>=2)
    {
        Disc(-.187,2.48,.133,.103,.49,Bronze);
        Disc(-.187,2.48,.103,.076,.5,Glaze);
        Disc(-.21,2.48,.034,.023,.52,Bronze);
        Box(F,Bronze,.023,-.51,2.494,.218,.022,.026);
    }
    const Frame Legend=F.Move(0,-.34,.673);
    using namespace JerusalemSigns;
    if (Portrait==0) TileLetters(Legend,King,144,46,1.67,.613,Chalk);
    if (Portrait==1) TileLetters(Legend,Herod,144,46,1.53,.613,Chalk);
    if (Portrait==2) TileLetters(Legend,Buber,166,46,1.97,.613,Chalk);
    if (Portrait==3) TileLetters(Legend,BenYehuda,218,46,2.04,.553,Chalk);
}

// A souvenir display at the square links three skyline studies to the
// places outside the Old City that inspired them.
void Postcards(const Frame& F)
{
    for (int K=0;K<3;++K)
    {
        const Frame T=F.Move((K-1)*1.58,0);
        Box(T,0x674733,0,0,.14,1.56,.2,2.34);
        Box(T,0xf8e8bd,0,-.12,.28,1.48,.08,2.13);
        Box(T,K==1 ? 0xcc8673 : 0x498898,0,-.18,1.03,1.36,.055,1.3);
        for (int I=-2;I<=2;++I)
        {
            const double X=.241*I;
            const double H=K==0 ? (I ? .34 : 1.13) : K==1 ? .41+.07*I : (I==1 ? 1.16 : .64-.09*I);
            Box(T,0xfce5b8,X,-.24,1.04,.22,.07,H);
            if (K==1)
                Emit(Painted,0x8f4033,T.At(X-.13,-.3,1.04+H),T.At(X+.13,-.3,1.04+H),T.At(X,-.3,1.19+H),nullptr);
            for (double Z=1.12;Z<1.02+H;Z+=.12) Box(T,0x554338,X,-.29,Z,.136,.032,.042);
        }
        const Frame Name=T.Move(0,-.19,.647);
        if (K==0) TileLetters(Name,JerusalemSigns::Campus,192,46,1.405,.49,Ink);
        if (K==1) TileLetters(Name,JerusalemSigns::Vegan,144,46,1.35,.48,Ink);
        if (K==2) TileLetters(Name,JerusalemSigns::Holyland,144,46,1.35,.48,Ink);
    }
}

void CityViews()
{
    const double North=Sample(0).P.Y-5;
    const Frame Campus{{645,North-318,78}};
    Box(Campus,0xa38e70,0,0,-123,180,81,122);
    for (int I=-3;I<=3;++I)
    {
        const Frame Hall=Campus.Move(I*23,8*(I%3));
        Box(Hall,Limestone,0,0,-2,22,35,16);
        for (int K=0;K<4;++K)
            Box(Hall,0x494e48,0,17.6,1.3+K*3.3,19,.43,1.76);
    }
    Box(Campus,0xb49d7d,0,6,0,11,12,50);
    for (int I=0;I<10;++I)
        Box(Campus,0x484037,0,12.1,14+3*I,3,.52,1.86);
    Box(Campus,0x403a35,0,6,42,12.2,13.2,8.7);
    for (int I=-1;I<=1;++I) Box(Campus,Iron,I*3,6,50,.21,.21,4+I*2);
    const Frame Ridge{{-218,North+541,52}};
    for (int I=0;I<9;++I)
    {
        const Frame T=Ridge.Move(I*22,I%2*6);
        const double H=I==3 ? 76 : 43-std::abs(I-4)*3;
        Box(T,0xd8c8ac,0,0,-75,18,22,75+H);
        for (double Z=2;Z<H-1;Z+=3.45)
        {
            Box(T,0x665f59,0,-11.1,Z,16,.28,1.73);
            Box(T,0x6b6262,9.1,0,Z,.28,19,1.73);
            Box(T,Chalk,0,0,Z-.52,19.2,23.4,.65);
        }
        if (I!=3) Box(T,Limestone,0,0,H-7,23.7,23,7.31);
    }
    for (int I=0;I<18;++I)
    {
        const Frame T=Ridge.Move(-58+(I%6)*19,-220+(I/6)*36,(I/6)*6-7);
        Box(T,0xc8b195,0,0,-70,17,19,87);
        for (int Side : {-1,1})
        {
            const V L=T.At(-9,Side*10,17),R=T.At(9,Side*10,17);
            const V P=T.At(-9,0,21),Q=T.At(9,0,21);
            Quad(0x9c4933,L,R,Q,P); Quad(0xaa5137,P,Q,R,L);
            for (int K=0;K<4;++K) Box(T,0x665b52,0,Side*9.51,3.6*K+3,15,.27,1.42);
        }
    }
}

void StreetDetails()
{
    const Frame Cart=Sample(112);
    Stamp(CityKit::Kaak,Cart.Move(0,Cart.W+.94).Rotate(-.086),1.14);
    Stamp(CityKit::Kaak,Sample(637).Move(0,Sample(637).W+1.47).Rotate(.41));
    Postcards(Sample(134).Move(0,Sample(134).W+.93));
    for (int S : {68,107,151,613,1011,1040,1586,1610})
    {
        const Frame F=Sample(S);
        const int Side=S==107 || S==613 || S==1586 ? 1 : -1;
        const Frame Pair=F.Move(0,Side*(F.W+1.04),-.03);
        Stamp(CityKit::GuardCap,Pair.Rotate(-Side*1.67),.99);
        Stamp(CityKit::GuardHelmet,Pair.Move(1.04,Side*.128).Rotate(-Side*2.31),1.035);
    }
    for (int K=0;K<4;++K)
    {
        const Frame F=Sample(507.5+K*25);
        CardoGallery(F.Move(0,F.W+1.4,.68).Rotate(-.7),K);
    }
    CityViews();
}
