#pragma once

#include "RaceMode.h"
#include "PreviewMode.generated.h"

// Compiled only in the isolated preview project.
UCLASS()
class APreviewMode : public ARaceMode
{
    GENERATED_BODY()

public:
    virtual void StartPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Why) override;

private:
    TSharedPtr<SWidget> Banner;
    FText Message() const;
};
