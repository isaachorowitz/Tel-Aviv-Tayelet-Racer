// Included in Runtime. Group existing cooked models by mesh, so spectators
// and trees cost one component per pose or species, not one per placement.
TMap<FString,TArray<FTransform>> StreetLife;
void Instance(const TCHAR* Path,V Point,double Yaw,FVector Scale)
{
    const FVector P(Point.X,Point.Y,Point.Z);
    StreetLife.FindOrAdd(Path).Emplace(FRotator(0,Yaw,0),(P-Origin)*100.,Scale);
}
void Cypress(const Frame& F,double H) override
{
    if (City!=Jerusalem) return Builder::Cypress(F,H);
    const double Radius=FMath::Clamp(H/9.,.25,1.08);
    const int K=int(std::abs(F.P.X*79+F.P.Y*71));
    Instance(K%2 ? TEXT("City/Meshes/Cypress0") : TEXT("City/Meshes/Cypress1"),
             F.P,K%360,FVector(Radius,Radius,H/11.1));
}
void Stamp(const CityKit::Model& Model,const Frame& F,double Scale=1,double Height=1,RGB Accent=0) override
{
    if (City!=Jerusalem || &Model!=&CityKit::Fig)
        return Builder::Stamp(Model,F,Scale,Height,Accent);
    const int K=int(std::abs(F.P.Y*23+F.P.X*67));
    Instance(K%2 ? TEXT("City/Meshes/Citrus0") : TEXT("City/Meshes/Citrus1"),
             F.P,K%360,FVector(Scale*.73,Scale*.73,Scale*.92*Height));
}
void Populate()
{
    constexpr const TCHAR* Crowd[]={
        TEXT("Race/Dress/Fan_Linen_Clap"),TEXT("Race/Beach/P_ArmsFolded"),
        TEXT("Race/Dress/Fan_Retiree_Film"),TEXT("Race/Beach/P_IceCream"),
        TEXT("Race/Dress/Fan_Tourist_Cheer"),TEXT("Race/Beach/P_Falafel"),
        TEXT("Race/Dress/Fan_Jogger_Fist"),TEXT("Race/Beach/P_HandsBack"),
        TEXT("Race/Beach/P_PhoneWalk"),TEXT("Race/Dress/Fan_Tourist_Film")};
    for (int S=5;S<Length-5;S+=5)
    {
        const bool Shuk=S>=150 && S<=260, Cardo=S>=495 && S<=600;
        const bool Open=S<48 || (S>=105 && S<150) || (S>=610 && S<=720) || (S>=1060 && S<=1550) || S>=1630;
        if (!Open && !Shuk && !Cardo) continue;
        for (int Side : {-1,1})
        {
            const unsigned Key=JerusalemStone::Hash(S,Side+1);
            if (S>=105 && S<150 && Side>0) continue;
            if (Cardo && Side>0 && (S-505)%25==0) continue;
            if (S>=1060 && S<=1550 && Side<0) continue;
            if (S>=610 && S<=720 && Side<0) continue;
            if (S>=2005 && S<=2080 && Side>0) continue;
            if (Shuk && Side<0 && S<=155) continue;
            if (Shuk && Key%4==1) continue;
            if (Open && S>=150 && S<2020 && Key%5>1) continue;
            if (Open && (S%20==0 || S%35==0 || (S>=1060 && S<=1550 && S%65==0))) continue;
            const int Count=Shuk ? 1 : 1+int((Key>>8)%3);
            for (int I=0;I<Count;++I)
            {
                const Frame F=Sample(S+(Cardo ? 2.5 : 0.)+(I-(Count-1)*.5)*1.06);
                const int Bay=(S-95)/5;
                const int ShopKey=Bay*17+(Side<0 ? 31 : 5)+(Bay*Bay*7)%13;
                const double Door=Shuk ? Side*(ShopKey%2 ? 1.36 : -1.36) : 0.;
                const V P=F.At(Door,Side*(F.W+(Shuk ? .56 : 1.01+(Key>>12)%24*.01)),Shuk ? .175 : -.045);
                const int Model=Shuk ? int(1+2*((Key>>10)%4)) : int((Key+3*I)%10);
                const double Yaw=std::atan2(-Side*F.Y.Y,-Side*F.Y.X)*360/Tau-Side*16+int((Key>>I)%29)-14;
                Instance(Crowd[Model],P,Yaw,FVector(.93+((Key>>I)%13)*.01));
            }
        }
    }
    for (int S=622; S<780; S+=14)
    {
        const Frame F=Sample(S);
        Instance(S%4==2 ? TEXT("City/Meshes/Carob1") : TEXT("City/Meshes/Cypress1"),
                 F.At(0,-F.W-5.3,.61),S%360,FVector(.52+(S%9)*.035));
    }
    for (int S=1058;S<1555;S+=11)
    {
        if (PromenadeOpening(S)) continue;
        const Frame F=Sample(S);
        Instance(S%2 ? TEXT("City/Meshes/Carob0") : TEXT("City/Meshes/Carob1"),
                 F.At(0,-F.W-6.6,-.12),S%360,FVector(.8+(S%13)*.034));
    }
    const Frame Cart=Sample(112);
    Instance(Crowd[5],Cart.At(1.64,Cart.W+.76),-115,FVector(.97));
    // Quiet, standing visitors on the far side of the partition.
    for (int I=0;I<26;++I)
    {
        const unsigned Key=JerusalemStone::Hash(I,19);
        Instance(Crowd[I%2 ? 7 : 1],{623.96-(I%3)*1.83,Sample(0).P.Y+81+I*1.21+(Key%8)*.08,13.03},
                 int(Key%13)-6,FVector(.9+(Key%9)*.01));
    }
    int32 Count=0;
    for (const auto& Pair : StreetLife)
    {
        const FString Name=FPaths::GetCleanFilename(Pair.Key);
        UStaticMesh* Model=LoadObject<UStaticMesh>(nullptr,*FString::Printf(TEXT("/Game/%s.%s"),*Pair.Key,*Name));
        if (!Model) continue;
        auto* Mesh=NewObject<UInstancedStaticMeshComponent>(&World);
        Mesh->ComponentTags.Add(TEXT("OldCityLife"));
        Mesh->SetupAttachment(World.GetRootComponent());
        Mesh->SetRelativeLocation(Origin*100.);
        Mesh->SetStaticMesh(Model);
        Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Mesh->SetCanEverAffectNavigation(false);
        Mesh->SetCullDistances(0,Pair.Key.StartsWith(TEXT("City/")) ? 32000 : 15500);
        Mesh->AddInstances(Pair.Value,false,false,false);
        Mesh->RegisterComponent();
        Count+=Pair.Value.Num();
    }
    UE_LOG(LogTemp,Display,TEXT("OLD_CITY instances=%d batches=%d"),Count,StreetLife.Num());
}
