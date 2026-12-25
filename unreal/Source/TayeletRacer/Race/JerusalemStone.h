#pragma once
#include "Engine/Texture2D.h"
#include "Materials/MaterialInstanceDynamic.h"

// All lengths in the mesh are metres. Keep paving aligned to the race line and
// ashlar aligned to gravity. Periodic grain avoids seams across adjacent faces.
namespace JerusalemStone
{
constexpr int Size = 256;
inline unsigned Hash(unsigned X, unsigned Y)
{
    unsigned H=X*0x9e3779b9u + Y*0x85ebca6bu + 0x165667b1u;
    H=(H^(H>>16))*0x7feb352du;
    H=(H^(H>>15))*0x846ca68bu;
    return H^(H>>16);
}

inline UTexture2D* Texture(TArray<FColor>& Data, bool Normal, int Extent=Size)
{
    UTexture2D* Tex=UTexture2D::CreateTransient(Extent,Extent);
    if (!Tex) return nullptr;
    Tex->SRGB=!Normal;
    Tex->NeverStream=true;
    Tex->Filter=TF_Trilinear;
    auto& Mips=Tex->GetPlatformData()->Mips;
    for (int N=Extent; N; N/=2)
    {
        if (N!=Extent) Mips.Add(new FTexture2DMipMap(N,N,1));
        auto& Bulk=Mips.Last().BulkData;
        Bulk.Lock(LOCK_READ_WRITE);
        const int Bytes=N*N*sizeof(FColor);
        FMemory::Memcpy(Bulk.Realloc(Bytes),Data.GetData(),Bytes);
        Bulk.Unlock();
        // Filter down in place so the small joints fade out at racing speed.
        for (int Y=0; Y<N/2; ++Y) for (int X=0; X<N/2; ++X)
        {
            const FColor* P=Data.GetData()+2*(Y*N+X);
            auto Mean=[&](uint8 FColor::*Channel) {
                return uint8((P[0].*Channel+P[1].*Channel+P[N].*Channel+P[N+1].*Channel+2)/4);
            };
            Data[Y*(N/2)+X]=FColor(Mean(&FColor::R),Mean(&FColor::G),Mean(&FColor::B));
        }
    }
    Tex->UpdateResource();
    return Tex;
}

inline UMaterialInterface* Make(UMaterialInterface* Master,UObject* Owner,bool Floor)
{
    if (!Master) return nullptr;
    auto* Mat=UMaterialInstanceDynamic::Create(Master,Owner);
    TArray<FColor> Pixels;
    TArray<float> Relief;
    Pixels.SetNumUninitialized(Size*Size);
    Relief.SetNumUninitialized(Size*Size);
    const int Rows=Floor ? 8 : 10;
    for (int Y=0;Y<Size;++Y) for (int X=0;X<Size;++X)
    {
        const float V=(Y+.5f)*Rows/Size;
        const int Row=int(V);
        const int Count=(Floor ? 5 : 4)+int(Hash(Row,37)%3);
        const float U=(X+.5f)*Count/Size+(Row&1)*.5f+(Hash(Row,98)%18)*.01f;
        const unsigned Block=Hash(int(U)%Count,Row);
        const unsigned Grain=Hash(X,Y);
        const float Fleck=float(Grain&31)-15.5f;
        const float Edge=FMath::Min((.5f-FMath::Abs(U-int(U)-.5f))*Size/Count,
                                   (.5f-FMath::Abs(V-Row-.5f))*Size/Rows);
        const float Bevel=FMath::Clamp((Edge+Fleck*.018f-.16f)*.58f,0.f,1.f);
        const float Pore=Grain%83<2 ? 1.f : 0.f;
        const float Vein=FMath::Sin((X+Y*2)*.024543693f+1.4f*FMath::Sin(Y*.12271846f));
        const float Wear=FMath::Max(0.f,Vein+.64f*FMath::Cos((X*3-Y)*.024543693f));
        const int Shade=int(235+(int(Block%23)-11)+Fleck*.42f-(1-Bevel)*(Floor ? 51 : 47)-Pore*26-Wear*8);
        const int Warm=int((Block>>8)%8);
        Pixels[Y*Size+X]=FColor(FMath::Min(255,Shade+Warm),Shade,Shade-Warm);
        Relief[Y*Size+X]=Bevel*(Floor ? .24f : .41f)+Fleck*.002f-Pore*.085f;
    }
    if (auto* Color=Texture(Pixels,false)) Mat->SetTextureParameterValue(TEXT("Color"),Color);
    auto H=[&](int X,int Y) { return Relief[(Y&(Size-1))*Size+(X&(Size-1))]; };
    for (int Y=0;Y<Size;++Y) for (int X=0;X<Size;++X)
    {
        const FVector3f N=FVector3f(H(X-1,Y)-H(X+1,Y),H(X,Y-1)-H(X,Y+1),1).GetSafeNormal();
        Pixels[Y*Size+X]=FColor(uint8(128+127*N.X),uint8(128+127*N.Y),uint8(128+127*N.Z));
    }
    if (auto* Map=Texture(Pixels,true)) Mat->SetTextureParameterValue(TEXT("Normal"),Map);
    Mat->SetScalarParameterValue(TEXT("Tile"),Floor ? 4.f : 3.6f);
    Mat->SetScalarParameterValue(TEXT("RoughScale"),Floor ? .61f : .93f);
    return Mat;
}
}
