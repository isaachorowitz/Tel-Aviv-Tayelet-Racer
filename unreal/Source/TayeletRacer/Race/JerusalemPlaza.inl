// Included by Builder. The offline exporter sees the same rest pose as Unreal.
virtual void BeginMotion(V, bool) { Flush(); }
virtual void EndMotion() { Flush(); }

void PrayerGroups(const Frame& Plaza)
{
    // Each loose row shares a waist line, so one transform animates several
    // people. The shoes stay on the plaza. Leave the divider and shade posts clear.
    struct Group { double X,Y; int Count; };
    constexpr Group Rows[]={
        {21.3,-57,7},{21.24,-45,4},{21.31,-37,9},{21.26,-24,5},{21.3,-13,8},
        {19.68,-51,5},{19.5,-39,6},{19.74,-28,3},{19.63,-18,7},{19.6,-8,4},
        {17.48,-54,3},{17.82,-35,5},{17.65,-15,4},{15.34,-32,3},{14.7,-12,4},
        {-4.2,-29,5},{-6.5,-32,3},{-10.8,-17,4},{-14.8,-21,3},{-18.4,-14,5}
    };
    const CityKit::Model* Clothes[]={&CityKit::PrayerCoat,&CityKit::PrayerShawl,&CityKit::PrayerCap};
    for (int Pass=0;Pass<2;++Pass)
    {
        int I=0;
        for (const Group& Row : Rows)
        {
            const Frame Start=Plaza.Move(Row.X,Row.Y,.034);
            if (Pass) BeginMotion(Start.P.Up(.91),false);
            for (int J=0;J<Row.Count;++J,++I)
            {
                const int Key=(I*173+J*37+I*I*13)%263;
                const Frame Body=Start.Move((Key%9-4)*.019,J*1.07+(Key%13)*.016).Rotate((Key%15-7)*.016+(Row.X<0 ? -.24 : 0.));
                const double Scale=.935+(Key%12)*.011;
                Stamp(Pass ? *Clothes[Key%5<2 ? 0 : Key%5<4 ? 1 : 2] : CityKit::PrayerLegs,Body,Scale);
            }
            if (Pass) EndMotion();
            else if (Row.X<18)
            {
                // Sloping bookstands and a low shelf.
                const Frame Stand=Start.Move(.74,1.08);
                Box(Stand,0x694638,0,0,0,.35,.55,.07);
                Box(Stand,0x734932,0,0,.07,.09,.12,.91);
                Box(Stand,0x9e6a43,0,0,.95,.44,.64,.08);
                Box(Stand,0x613624,0,0,1.03,.26,.39,.054);
            }
        }
    }
}

// The rooftop flag is an addition to the fictional circuit. Author both
// faces on one folded surface, including the two outlined triangles.
void RooftopFlag(const Frame& Base)
{
    Box(Base,0xb09c70,0,0,-.6,.27,.27,15.9);
    BeginMotion(Base.P,true);
    const Frame Cloth=Base.Rotate(1.04);
    constexpr RGB Blue=0x003caa;
    auto Point=[&](double U,double Z,double Lift=0.)
    {
        return Cloth.At(U,.53*std::sin(.53*U)+.023*U*std::sin(.99*U)+Lift,Z-.039*U);
    };
    auto Both=[&](RGB C,V A,V B,V D,V E)
    {
        Quad(C,A,B,D,E); Quad(C,E,D,B,A);
    };
    const double Levels[]={3,3.96,5.43,12.57,14.04,15};
    for (int I=0;I<33;++I)
        for (int J=0;J<5;++J)
        {
            const double U=.5*I, Z=Levels[J], T=Levels[J+1];
            Both(J%2 ? Blue : 0xffffff,Point(U,Z),Point(U+.5,Z),Point(U+.5,T),Point(U,T));
        }
    for (int Sign : {-1,1})
        for (int Edge=0;Edge<3;++Edge)
        {
            auto Star=[&](int I,double R,double T,double Lift)
            {
                const double A=I*Tau/3, B=A+Tau/3;
                return Point(8.25+R*((1-T)*std::sin(A)+T*std::sin(B)),
                             9+Sign*R*((1-T)*std::cos(A)+T*std::cos(B)),Lift);
            };
            for (double Lift : {-.06,.06})
                for (int I=0;I<14;++I)
                {
                    const double A=I/14., B=(I+1)/14.;
                    Both(Blue,Star(Edge,3.17,A,Lift),Star(Edge,3.17,B,Lift),
                         Star(Edge,2.23,B,Lift),Star(Edge,2.23,A,Lift));
                }
        }
    EndMotion();
}
