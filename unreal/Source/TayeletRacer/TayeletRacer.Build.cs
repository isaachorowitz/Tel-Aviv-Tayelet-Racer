using UnrealBuildTool;

public class TayeletRacer : ModuleRules
{
    public TayeletRacer(ReadOnlyTargetRules target) : base(target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        bUseUnity = false;   // every file by itself: several use the same short names
        PublicIncludePaths.AddRange(new string[] { ModuleDirectory + "/Kit", ModuleDirectory + "/Race" });
        PublicDependencyModuleNames.AddRange(new string[] {
            "Core", "CoreUObject", "Engine", "InputCore", "PhysicsCore", "Chaos", "ApplicationCore", "ProceduralMeshComponent",
            "Json", "JsonUtilities", "Slate", "SlateCore", "RenderCore", "RHI", "ImageCore", "ImageWrapper", "Projects", "AudioMixer", "HTTP", "WebSockets"
        });
        if (target.bBuildEditor) {
            PrivateDependencyModuleNames.AddRange(new string[] {
                "UnrealEd", "MeshDescription", "StaticMeshDescription", "AssetRegistry", "AssetTools",
                "SkeletalMeshUtilitiesCommon", "SkeletalMeshDescription", "AnimationCore"
            });
        }
    }
}
