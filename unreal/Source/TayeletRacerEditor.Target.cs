using UnrealBuildTool;
public class TayeletRacerEditorTarget : TargetRules
{
    public TayeletRacerEditorTarget(TargetInfo target) : base(target)
    {
        Type = TargetType.Editor;
        DefaultBuildSettings = BuildSettingsVersion.V8;
        IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_9;
        ExtraModuleNames.Add("TayeletRacer");
    }
}
