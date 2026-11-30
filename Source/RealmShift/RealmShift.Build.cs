using UnrealBuildTool;

public class RealmShift : ModuleRules
{
    public RealmShift(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PublicDependencyModuleNames.AddRange(new[] {
            "Core", "CoreUObject", "Engine", "InputCore", "EnhancedInput", "UMG", "Slate", "SlateCore", "Niagara"
        });
        PrivateDependencyModuleNames.AddRange(new[] { "RHI", "RenderCore" });
        if (Target.bBuildEditor)
        {
            PrivateIncludePaths.Add(System.IO.Path.Combine(EngineDirectory, "Plugins/FX/Niagara/Source/Niagara/Internal"));
            PrivateIncludePaths.Add(System.IO.Path.Combine(EngineDirectory, "Plugins/FX/Niagara/Source/NiagaraShader/Internal"));
            PrivateDependencyModuleNames.AddRange(new[] { "UnrealEd", "Kismet", "BlueprintGraph", "NiagaraShader" });
        }
    }
}
