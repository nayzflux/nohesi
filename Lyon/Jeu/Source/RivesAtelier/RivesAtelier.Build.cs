using UnrealBuildTool;

public class RivesAtelier : ModuleRules
{
    public RivesAtelier(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PublicDependencyModuleNames.AddRange(new[] { "Core", "CoreUObject", "Engine", "Rives" });
        PrivateDependencyModuleNames.AddRange(new[] {
            "Json", "UnrealEd", "AssetRegistry", "AssetTools", "MeshDescription", "StaticMeshDescription",
            "RenderCore", "RHI", "Landscape", "LandscapeEditor", "Foliage", "PhysicsCore", "Projects"
        });
    }
}
