#include "CoreMinimal.h"
#include "Modules/ModuleManager.h"
#include "Async/Fundamental/Scheduler.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

class FTayeletRacerModule final : public FDefaultGameModuleImpl
{
public:
    virtual void StartupModule() override
    {
        FDefaultGameModuleImpl::StartupModule();
        // Batch tools share this Mac with other jobs, so they take a small worker pool. The game itself never does.
        if (FParse::Param(FCommandLine::Get(), TEXT("RacerBatch")))
            LowLevelTasks::FScheduler::Get().RestartWorkers(3, 4, FThread::NonForkable, TPri_BelowNormal, TPri_Lowest);
    }
};
IMPLEMENT_PRIMARY_GAME_MODULE(FTayeletRacerModule, TayeletRacer, "TayeletRacer");
