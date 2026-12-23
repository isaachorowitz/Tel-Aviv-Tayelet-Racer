using UnrealBuildTool;
public class TayeletRacerTarget : TargetRules
{
    public TayeletRacerTarget(TargetInfo target) : base(target)
    {
        Type = TargetType.Game;
        DefaultBuildSettings = BuildSettingsVersion.V8;
        IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_9;
        ExtraModuleNames.Add("TayeletRacer");
    }
}
