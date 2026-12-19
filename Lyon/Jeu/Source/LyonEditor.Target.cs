using UnrealBuildTool;
public class LyonEditorTarget : TargetRules
{
    public LyonEditorTarget(TargetInfo Target) : base(Target)
    {
        Type = TargetType.Editor;
        DefaultBuildSettings = BuildSettingsVersion.Latest;
        IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
        ExtraModuleNames.Add("Rives");
        ExtraModuleNames.Add("RivesAtelier");
    }
}
