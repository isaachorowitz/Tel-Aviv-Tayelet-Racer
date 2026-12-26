#pragma once

namespace Race
{
    // Dialogue changes playback gain only. The pause menu always edits the player's level.
    struct FDialogueMix
    {
        float Left = 0;
        void Speak(float Seconds) { if (Seconds > Left) Left = Seconds; }
        void Step(float Dt) { Left = Left > Dt ? Left - Dt : 0; }
        float Gain(float Level) const { return Left > 0 ? Level * .22f : Level; }
    };
}
