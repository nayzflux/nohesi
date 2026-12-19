using UnrealBuildTool;

public class Rives : ModuleRules
{
    public Rives(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PublicDependencyModuleNames.AddRange(new[] {
            "Core", "CoreUObject", "Engine", "InputCore", "ProceduralMeshComponent",
            "Json", "ImageWrapper", "ImageCore", "MeshDescription", "StaticMeshDescription",
            "SlateCore", "Slate", "ApplicationCore", "RenderCore", "RHI", "AudioMixer", "AudioExtensions", "PCG", "Foliage"
        });
    }
}
