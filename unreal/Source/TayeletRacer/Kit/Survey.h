#pragma once
#include "CoreMinimal.h"

namespace TLV
{
    inline FVector Position(double East, double South, double Height=0) {
        return FVector(East*100.,South*100.,Height*100.);
    }
    inline FVector FromWgs84(double Longitude, double Latitude, double Altitude) {
        return Position((Longitude-34.77)*94431.22,(32.074-Latitude)*110888.47,Altitude);
    }
}
