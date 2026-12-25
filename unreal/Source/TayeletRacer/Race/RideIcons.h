#pragma once
#include "RaceHudPage.h"
#include "Cabinet.h"

namespace Race
{
    // Side profiles, centered in the same square at every menu scale.
    template<class FPage>
    inline void DrawRide(FPage& P, int32 Racer, float CenterX, float CenterY, float Size, float Alpha)
    {
        using namespace HudInk;
        if (Racer < 9 || Racer >= Cabinet::Count || Size <= 0 || Alpha <= 0) return;
        const float S = Size * .01f, X = CenterX - .5f * Size, Y = CenterY - .5f * Size;
        auto Box = [&](float U, float V, float W, float H, FLinearColor C, float Radius) {
            P.Box(X + U * S, Y + V * S, W * S, H * S, Fade(C, Alpha), Radius * S);
        };
        auto Line = [&](TArray<FVector2f> Points, FLinearColor C, float Width) {
            for (auto& Pt : Points) Pt = FVector2f(X, Y) + Pt * S;
            P.Line(Points, Fade(C, Alpha), S * Width);
        };
        const auto Cream = Hex(0xFFFAE4), Glass = Hex(0xA3E9F6), Green = Hex(0x9DF428);
        auto Dot = [&](float U, float V, float R, FLinearColor C) { Box(U-R,V-R,2*R,2*R,C,R); };
        auto Wheel = [&](float U, float V, float R) {
            Dot(U,V,R,Ink); Dot(U,V,R*.56f,Cream); Dot(U,V,R*.24f,Deep);
        };
        if (Cabinet::Has(Racer)) {
            static constexpr unsigned Swatches[]={0x16C0E4,0x6367BC,0x36D672,0xB581FF,0x3289FF,0xFF603D}; const auto Color=Hex(Swatches[Racer-Cabinet::Bus]);
            const bool Bus=Racer==Cabinet::Bus;
            Box(3,46,94,31,Ink,9); Box(7,50,86,22,Color,7);
            Box(Bus?3:17,Bus?20:30,Bus?88:61,28,Ink,8);
            Box(Bus?9:23,Bus?25:35,Bus?77:49,Bus?21:13,Glass,4);
            Box(43,24,6,28,Ink,1);
            if (Bus) for(float U:{19.f,39.f,59.f,79.f}) Dot(U,20,7,Sun);
            if (Racer==Cabinet::Podium) { Box(41,12,9,22,Sun,2); Box(30,6,31,15,Sun,6); }
            if (Racer==Cabinet::Defectors) for(float U:{25.f,44.f,63.f}) Box(U,14,15,14,Green,2);
            if (Racer==Cabinet::Solo) { Box(5,19,28,32,Sun,4); Box(10,30,18,8,Ink,1); }
            if (Racer>=Cabinet::Patrol) { Box(29,16,18,14,Coral,4); Box(47,16,18,14,Glass,4); }
            Box(9,56,80,6,Cream,1); Wheel(24,74,14); Wheel(75,74,14);
            return;
        }
        switch (Racer)
        {
        case 9:
            Wheel(17,77,12); Wheel(83,77,12);
            Line({{17,73},{61,73},{76,56},{83,77}},Ink,11);
            Line({{17,73},{61,73},{76,56}},Green,6);
            Line({{77,59},{66,17}},Ink,12); Line({{77,59},{66,17}},Green,6);
            Box(51,11,29,10,Ink,5); Box(66,24,12,8,Cream,3);
            break;
        case 10:
            for (float U : {22.f,78.f}) { Dot(U,66,21,Ink); Dot(U,66,15,Glass); }
            Line({{22,66},{46,66},{66,39},{37,39},{22,66},{46,66},{33,28}},Ink,7);
            Line({{78,66},{62,23},{74,23}},Ink,8);
            Line({{22,66},{46,66},{66,39},{37,39},{22,66}},Hex(0x248FEE),4);
            Box(21,23,22,8,Ink,4); Dot(46,66,7,Ink);
            Line({{56,42},{49,53},{57,53},{49,63}},Sun,5);
            break;
        case 11:
            Wheel(22,73,14); Wheel(80,73,14);
            Line({{23,62},{55,65},{72,46},{80,71}},Ink,14);
            Line({{23,62},{55,65},{72,46},{80,71}},Coral,7);
            Line({{69,50},{66,29},{55,29}},Ink,8);
            Box(64,25,17,12,Ink,5); Box(72,28,8,6,Sun,3);
            Box(9,48,39,18,Coral,8); Box(13,43,37,8,Ink,4);
            Box(4,13,34,31,Ink,5); Box(8,17,26,23,Sun,3);
            Box(18,17,6,10,Cream,1); Box(8,29,26,4,Coral,1);
            break;
        case 12:
            Line({{14,56},{14,23},{65,23},{79,52},{83,72}},Ink,8);
            Box(8,15,64,15,Ink,7); Box(13,18,53,6,Sun,3);
            Box(8,42,34,17,Ink,5); Box(7,50,57,21,Ink,5); Box(10,53,51,14,Sun,3);
            Box(61,43,22,20,Lagoon,6); Box(75,47,11,8,Cream,4);
            Wheel(25,73,14); Wheel(82,74,12);
            break;
        case 13:
            Line({{21,18},{29,57},{61,57},{71,74},{85,74}},Ink,11);
            Line({{21,18},{29,57},{61,57}},Hex(0xBA8CFF),6);
            Box(27,35,42,9,Ink,4); Box(58,25,6,13,Ink,3); Dot(61,24,6,Coral);
            Wheel(33,66,23); Dot(33,66,12,Hex(0x9857EA)); Dot(33,66,5,Cream);
            Wheel(72,79,10);
            break;
        case 14:
            Box(3,23,94,52,Ink,11); Box(7,27,86,43,Cream,8);
            Box(35,15,31,12,Ink,4); Box(39,18,23,6,Sun,2);
            for (float U : {11.f,31.f,51.f,71.f}) Box(U,32,17,18,Deep,3);
            Line({{76,44},{82,37}},Glass,4);
            Box(7,53,86,11,Sun,2); Box(7,60,86,5,Coral,1); Box(86,55,8,6,Cream,2);
            Wheel(23,74,13); Wheel(76,74,13);
            break;
        case 15:
            Line({{17,58},{17,23},{68,23},{79,57}},Ink,6);
            Box(6,14,75,13,Ink,6); Box(10,17,67,6,Cream,3);
            Line({{23,38},{30,54},{43,54}},Ink,10);
            Line({{68,59},{59,44}},Ink,6); Line({{51,49},{66,39}},Ink,6);
            Box(6,54,43,17,Ink,5); Box(9,57,37,11,Lagoon,3);
            Box(60,51,34,20,Ink,6); Box(63,54,28,14,Lagoon,4);
            Box(19,65,63,8,Ink,3); Box(82,56,9,6,Sun,2);
            Wheel(23,74,14); Wheel(77,74,14);
            break;
        }
    }
}
