#pragma once
#include "RaceHudPage.h"

namespace Race
{
    inline constexpr int32 LimePortrait = 100;
    // SRaceHud owns its private page type. Infer it at the HUD call site.
    template<class FPage>
    inline void DrawBonus(FPage& P, int32 I, float X, float Y, float Size, float Alpha)
    {
        using namespace HudInk;
        if (Size <= 0 || Alpha <= 0 || I < 11 || (I > 21 && I != LimePortrait)) return;
        const float S = Size / 100.f;
        auto Box = [&](float U, float V, float W, float H, FLinearColor C, float Radius) {
            P.Box(X + U * S, Y + V * S, W * S, H * S, Fade(C, Alpha), Radius * S);
        };
        auto Dot = [&](float U, float V, float R, FLinearColor C) { Box(U - R, V - R, R * 2, R * 2, C, R); };
        auto Stroke = [&](TArray<FVector2f> Points, FLinearColor C, float W) {
            for (auto& V : Points) V = FVector2f(X, Y) + V * S;
            P.Line(Points, Fade(C, Alpha), W * S);
        };
        const FLinearColor Milk = Hex(0xFFFCED), Ice = Hex(0xA9E9FF);
        switch (I)
        {
        case 11: // A turquoise glass hookah with a coiled hose and hot coals.
            Stroke({{39,47},{57,50},{60,69},{68,76},{81,74},{88,61},{85,44},{76,32}}, Ink, 13);
            Stroke({{39,47},{57,50},{60,69},{68,76},{81,74},{88,61},{85,44},{76,32}}, Coral, 6);
            Stroke({{78,35},{68,20}}, Ink, 12);
            Stroke({{78,35},{68,20}}, Sun, 6);
            Box(29, 19, 16, 51, Ink, 6); Box(34, 22, 6, 42, Sun, 3);
            Dot(37, 71, 23, Ink); Dot(37, 71, 18, Lagoon);
            Box(14, 85, 46, 10, Ink, 5); Box(19, 87, 36, 4, Sun, 2);
            Dot(30, 65, 5, Milk); Dot(41, 76, 3, Ice);
            Box(15, 29, 44, 10, Ink, 5); Box(19, 31, 36, 4, Sun, 2);
            Box(21, 10, 32, 17, Ink, 7); Box(26, 14, 22, 8, Coral, 4);
            Dot(32, 10, 5, Sun); Dot(43, 9, 4, Coral);
            break;
        case 12: // Layered smoke, trailing off into two smaller puffs.
        {
            const FLinearColor Shade = Hex(0x807FAE), Mist = Hex(0xD6D9F5);
            for (int Pass = 0; Pass < 2; ++Pass)
            {
                const float Edge = Pass ? 0.f : 5.f;
                const FLinearColor C = Pass ? Shade : Ink;
                Dot(27, 49, 18 + Edge, C); Dot(49, 35, 23 + Edge, C);
                Dot(73, 47, 17 + Edge, C); Dot(56, 58, 20 + Edge, C);
            }
            Dot(27, 45, 14, Mist); Dot(48, 32, 19, Mist); Dot(69, 43, 15, Mist);
            Dot(45, 47, 14, Mist); Dot(39, 25, 6, Milk);
            Dot(27, 78, 11, Ink); Dot(27, 78, 7, Mist);
            Dot(10, 90, 5, Shade);
            break;
        }
        case 13: // Crimped shoko pouch and a bent red straw.
        {
            const FLinearColor Cocoa = Hex(0x72331F), Caramel = Hex(0xD37A3E);
            Stroke({{57,40},{68,13},{87,9}}, Ink, 13);
            Stroke({{57,40},{68,13},{87,9}}, Coral, 7);
            Box(16, 27, 66, 66, Ink, 16); Box(21, 30, 56, 59, Milk, 13);
            Box(15, 24, 68, 11, Ink, 3); Box(19, 27, 60, 5, Caramel, 2);
            Box(15, 84, 68, 11, Ink, 3); Box(19, 87, 60, 5, Caramel, 2);
            Box(22, 58, 54, 26, Cocoa, 9);
            Dot(35, 61, 13, Cocoa); Dot(62, 57, 14, Cocoa); Dot(51, 41, 4, Caramel);
            Dot(33, 57, 4, Caramel); Dot(58, 66, 7, Milk); Dot(44, 74, 3, Milk);
            break;
        }
        case 14: // Blue glass, gold seal and an anise star.
        {
            const FLinearColor Blue = Hex(0x1858AF);
            Box(37, 7, 26, 39, Ink, 6); Box(42, 11, 16, 32, Ice, 4);
            Box(22, 31, 56, 65, Ink, 15); Box(27, 36, 46, 55, Ice, 11);
            Box(34, 4, 32, 14, Ink, 4); Box(38, 7, 24, 7, Sun, 2);
            Box(30, 46, 40, 42, Blue, 7); Box(28, 52, 44, 27, Milk, 4);
            Dot(50, 65, 12, Blue);
            for (int J = 0; J < 4; ++J)
            {
                const FVector2f D(FMath::Cos(J * PI / 4), FMath::Sin(J * PI / 4));
                const FVector2f Center(50, 65);
                Stroke({Center - D * 9.f, Center + D * 9.f}, Sun, 3);
            }
            Box(32, 40, 10, 5, Milk, 2);
            break;
        }
        case 15: // Three curved peanut puffs, one for each pulse.
        {
            const FLinearColor Toast = Hex(0xB55A17);
            auto Puff = [&](TArray<FVector2f> Path) {
                auto Round = [&](FLinearColor C, float W) {
                    Stroke(Path, C, W);
                    for (int J : {0, 3}) Dot(Path[J].X, Path[J].Y, W * .5f, C);
                };
                Round(Ink, 30); Round(Toast, 22);
                for (auto& V : Path) V.Y -= 2;
                Round(Sun, 17);
                for (auto& V : Path) V.Y -= 4;
                Round(Milk, 4);
            };
            Puff({{22,39},{30,26},{43,20},{54,21}});
            Puff({{77,35},{81,46},{77,59},{70,65}});
            Puff({{22,64},{30,75},{43,80},{54,78}});
            Dot(34,28,3,Toast); Dot(43,77,3,Toast); Dot(77,49,3,Toast);
            break;
        }
        case 16: // Triangular flaky pastry with sesame seeds and a wing.
        {
            const FLinearColor Crust = Hex(0xC36421);
            Stroke({{11,27},{36,27},{53,51},{27,47},{15,38},{11,27}}, Ink, 9);
            Stroke({{16,31},{34,31},{43,44},{27,42},{16,31}}, Milk, 8);
            Stroke({{14,60},{36,60}}, Lagoon, 6); Stroke({{7,72},{25,72}}, Ice, 5);
            Stroke({{28,83},{75,19},{90,83},{28,83}}, Ink, 11);
            for (float V = 78; V > 25; V -= 3)
                Stroke({{34+(78-V)*.72f,V},{85-(78-V)*.21f,V}}, Sun, 7);
            Stroke({{34,79},{85,79},{75,29}}, Crust, 6);
            Stroke({{33,78},{71,26}}, Sun, 7);
            Stroke({{44,69},{68,37}}, Milk, 4);
            Dot(63,60,3,Crust); Dot(72,48,3,Crust); Dot(73,67,3,Crust);
            break;
        }
        case 17: // A drop of mango oil spreading into an amber pool.
        {
            const FLinearColor Mango = Hex(0xFF8808);
            Box(5,63,90,29,Ink,15); Box(10,68,80,19,Mango,10);
            Box(18,73,36,6,Sun,3); Box(61,75,20,5,Milk,3);
            Stroke({{50,10},{32,39},{30,51},{70,51},{67,37},{50,10}}, Ink, 10);
            Dot(50,11,5,Ink); Dot(50,48,25,Ink); Dot(50,48,20,Mango);
            Stroke({{50,20},{37,40},{63,40},{50,20}}, Mango, 7);
            Dot(50,22,5,Mango); Dot(50,35,8,Mango); Stroke({{40,50},{40,43},{46,34}}, Milk, 6);
            Dot(82,45,8,Ink); Dot(82,45,4,Sun);
            break;
        }
        case 18: // Navy inspector cap, brass badge and a ticket pad.
        {
            const FLinearColor Navy = Hex(0x2460A0);
            Box(13,56,66,37,Ink,18); Box(18,61,56,27,Lagoon,14);
            Box(27,59,8,29,Sun,3); Box(57,59,8,29,Sun,3);
            Dot(45,43,28,Ink); Dot(45,43,23,Hex(0xF5B17A));
            Box(7,10,76,28,Ink,14); Box(12,15,66,18,Navy,10);
            Box(16,28,60,13,Ink,6); Box(23,30,46,4,Sun,2);
            Dot(45,20,9,Ink); Dot(45,20,6,Sun);
            Dot(36,47,3,Ink); Dot(54,47,3,Ink); Box(37,55,16,4,Ink,2);
            Box(60,48,34,45,Ink,6); Box(65,53,24,35,Milk,3);
            Box(68,57,18,6,Coral,2); Box(68,68,17,4,Ink,2); Box(68,76,10,4,Ink,2);
            break;
        }
        case 19: // Broken elbow joint with a forked fountain.
        {
            const FLinearColor Jet = Hex(0x209CEB);
            for (int Pass = 0; Pass < 2; ++Pass)
            {
                const float W = Pass ? 9.f : 17.f; const FLinearColor C = Pass ? Jet : Ink;
                Stroke({{51,57},{43,29},{32,20},{20,26}}, C, W);
                Stroke({{51,57},{62,29},{73,24},{84,32}}, C, W);
                Stroke({{51,57},{52,12}}, C, W);
            }
            Dot(20,26,5,Jet); Dot(84,32,5,Jet); Dot(52,12,5,Jet);
            Stroke({{51,53},{52,19}}, Ice, 4);
            Stroke({{13,78},{40,78},{51,70},{51,57}}, Ink, 34);
            Stroke({{13,78},{40,78},{51,70},{51,57}}, Lagoon, 23);
            Box(6,58,16,38,Ink,5); Box(10,62,8,30,Ice,3);
            Box(30,50,42,17,Ink,5); Box(35,55,32,7,Ice,3);
            Dot(15,43,6,Jet); Dot(83,52,7,Jet); Dot(74,74,5,Ice);
            break;
        }
        case 20: // A pigeon in profile, with an iridescent neck and barred wing.
        {
            const FLinearColor Feather = Hex(0xAAB5D4);
            Stroke({{39,75},{34,89},{25,89}}, Coral, 6);
            Stroke({{58,75},{53,89},{44,89}}, Coral, 6);
            Stroke({{32,64},{9,44},{15,66},{40,72}}, Ink, 9);
            Stroke({{22,59},{13,49}}, Feather, 6);
            Box(17,36,64,46,Ink,23); Box(22,41,54,36,Feather,18);
            Dot(64,42,20,Lagoon); Dot(68,27,22,Ink); Dot(68,27,17,Feather);
            Stroke({{81,26},{93,32},{80,34}}, Ink, 7); Stroke({{81,29},{91,32},{81,32}}, Sun, 4);
            Dot(71,23,7,Milk); Dot(72,23,4,Ink);
            Box(18,41,46,28,Ink,14); Box(23,46,36,18,Ice,9);
            Stroke({{31,48},{39,62}}, Deep, 5); Stroke({{42,48},{50,62}}, Deep, 5);
            break;
        }
        case 21: // White cab, yellow roof sign, checkered belt and horn rays.
        {
            for (float U : {17.f, 68.f}) Box(U,68,16,24,Ink,6);
            Box(32,8,36,20,Ink,6); Box(37,13,26,10,Sun,3);
            Box(17,22,66,48,Ink,15); Box(22,27,56,32,Ice,10);
            Stroke({{29,46},{42,32}}, Milk, 6);
            Box(7,46,86,37,Ink,11); Box(12,51,76,27,Milk,7);
            for (int J = 0; J < 7; ++J) Box(29+J*6,53+(J%2)*6,6,6,Ink,0);
            Dot(21,63,7,Ink); Dot(21,63,5,Sun); Dot(79,63,7,Ink); Dot(79,63,5,Sun);
            Box(35,69,30,7,Sun,2);
            Stroke({{7,16},{14,25}}, Coral, 6); Stroke({{93,16},{86,25}}, Coral, 6);
            break;
        }
        case LimePortrait:
        {
            const FLinearColor LimeGreen = Hex(0xA7F635);
            for (float U : {19.f, 81.f})
            {
                Dot(U, 76, 15, Ink); Dot(U, 76, 9, Milk); Dot(U, 76, 5, Deep);
            }
            Stroke({{18,74},{29,68},{58,68},{73,52}}, Ink, 14);
            Stroke({{18,74},{29,68},{58,68},{73,52}}, LimeGreen, 7);
            Stroke({{81,76},{61,16}}, Ink, 14);
            Stroke({{79,70},{61,16}}, LimeGreen, 7);
            Box(41, 8, 39, 14, Ink, 7); Box(45, 12, 21, 6, LimeGreen, 3);
            Dot(72, 15, 4, Sun);
            Box(11, 38, 30, 6, Lagoon, 3); Box(23, 49, 27, 6, Lagoon, 3);
            break;
        }
        }
    }
}
