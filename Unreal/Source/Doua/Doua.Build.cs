using UnrealBuildTool;

public class Doua : ModuleRules
{
    public Doua(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PublicDependencyModuleNames.AddRange(new[] {
            "Core", "CoreUObject", "Engine", "InputCore", "ProceduralMeshComponent",
            "HTTP", "Json", "SlateCore", "ApplicationCore"
        });
    }
}
