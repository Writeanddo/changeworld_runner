#if WITH_EDITOR
#include "RealmScene.h"
#include "EdGraph/EdGraph.h"
#include "EdGraphSchema_K2.h"
#include "Engine/Blueprint.h"
#include "HAL/IConsoleManager.h"
#include "K2Node_CallFunction.h"
#include "K2Node_Event.h"
#include "Kismet2/BlueprintEditorUtils.h"
#include "Kismet2/KismetEditorUtilities.h"

namespace
{
void AuthorFeedback()
{
    const TMap<FName,FName> Cues{{"Spider","Metal"},{"Hound","Metal"},{"Lizard","Vent"},{"Lion","Strike"},{"Thorns","Grow"},{"Valve","Metal"},{"Jammer","Denied"}};
    int32 Ready=0;
    for(const auto& Pair:Cues)
    {
        const FString Name=TEXT("BP_")+Pair.Key.ToString();
        const FString Path=TEXT("/Game/City/Blueprints/")+Name+TEXT(".")+Name;
        UBlueprint* Blueprint=LoadObject<UBlueprint>(nullptr,*Path);
        if(!Blueprint)continue;
        UEdGraph* Graph=FBlueprintEditorUtils::FindEventGraph(Blueprint);
        if(!Graph)continue;
        const FName EventName=GET_FUNCTION_NAME_CHECKED(ARealmNode,Countered);
        UK2Node_Event* Event=FBlueprintEditorUtils::FindOverrideForFunction(Blueprint,ARealmNode::StaticClass(),EventName);
        if(!Event)
        {
            int32 Y=420;
            Event=FKismetEditorUtilities::AddDefaultEventNode(Blueprint,Graph,EventName,ARealmNode::StaticClass(),Y);
        }
        if(!Event)continue;
        UEdGraphPin* Then=Event->FindPin(UEdGraphSchema_K2::PN_Then);
        if(!Then)continue;
        if(Then->LinkedTo.IsEmpty())
        {
            FGraphNodeCreator<UK2Node_CallFunction> Creator(*Graph);
            UK2Node_CallFunction* Cue=Creator.CreateNode();
            Cue->SetFromFunction(ARealmNode::StaticClass()->FindFunctionByName(GET_FUNCTION_NAME_CHECKED(ARealmNode,EmitCue)));
            Cue->NodePosX=Event->NodePosX+300;Cue->NodePosY=Event->NodePosY;
            Creator.Finalize();
            const UEdGraphSchema* Schema=Graph->GetSchema();
            UEdGraphPin* Clip=Cue->FindPin(TEXT("Clip"));
            if(!Clip || !Schema->TryCreateConnection(Then,Cue->GetExecPin()))continue;
            Schema->TrySetDefaultValue(*Clip,Pair.Value.ToString());
            Event->SetEnabledState(ENodeEnabledState::Enabled);
            FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(Blueprint);
            FKismetEditorUtilities::CompileBlueprint(Blueprint);
            Blueprint->MarkPackageDirty();
        }
        if(Blueprint->Status!=BS_Error && Then->LinkedTo.Num())++Ready;
    }
    UE_LOG(LogTemp,Display,TEXT("REALM_BLUEPRINT_FEEDBACK %d/%d"),Ready,Cues.Num());
}
FAutoConsoleCommand AuthorFeedbackCommand(TEXT("Realm.AuthorFeedback"),TEXT("Build counter response graphs for the city archetypes."),FConsoleCommandDelegate::CreateStatic(&AuthorFeedback));
}
#endif
