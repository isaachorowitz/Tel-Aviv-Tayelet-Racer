#pragma once

class ARaceEnvironment;
namespace Race { struct FCourse; }

namespace CityWorld
{
    /** Call after the environment and Uman lighting have been set, including for legacy courses. */
    void Show(ARaceEnvironment& World, const Race::FCourse& Course);
}
