using UnrealBuildTool;
/** The browser's game: the same as unreal/Source/TayeletRacer.Target.cs without the engine plugins this game never uses. */
public class TayeletRacerTarget : TargetRules
{
    public TayeletRacerTarget(TargetInfo target) : base(target)
    {
        Type = TargetType.Game;
        DefaultBuildSettings = BuildSettingsVersion.V8;
        IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_9;
        ExtraModuleNames.Add("TayeletRacer");
        // Epic's list for small web games. On the installed engine it switches plugins off and leaves the engine's own switches alone.
        ApplyTrimProfile("WebMinimal");
        // Each file is compiled by itself: glued together, two files that use the same short name for different things do not compile.
        bUseUnityBuild = false;
    }
}
