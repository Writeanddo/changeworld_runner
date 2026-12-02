// Shipping route diagnostic. Read the installed LOD from the GPU without retaining CPU mesh data during play.
#include "RealmGame.h"
#include "RealmJourneyCheck.h"
#include "RealmScene.h"
#include "Collision.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/Level.h"
#include "Misc/FileHelper.h"
#include "RHIGPUReadback.h"
#include "RHICommandList.h"
#include "RenderingThread.h"
#include "StaticMeshResources.h"

namespace
{
struct FMeshTriangles
{
    TArray<FVector3f> Vertices;
    TArray<uint32> Indices;
};

bool ReadTriangles(UStaticMesh* Mesh,FMeshTriangles& Out)
{
    Mesh->SetForceMipLevelsToBeResident(30.f);
    Mesh->WaitForStreaming();
    const auto* Data=Mesh->GetRenderData();
    if(!Data || Data->LODResources.IsEmpty())return false;
    const auto& Lod=Data->LODResources[0];
    const auto& Positions=Lod.VertexBuffers.PositionVertexBuffer;
    const uint32 N=Positions.GetNumVertices(), K=Lod.IndexBuffer.GetNumIndices();
    if(!N || !K || Positions.GetStride()!=sizeof(FVector3f))return false;
    bool Read=false;
    ENQUEUE_RENDER_COMMAND(ReadCourseTriangles)([&](FRHICommandListImmediate& Cmd)
    {
        if(!Positions.VertexBufferRHI || !Lod.IndexBuffer.IndexBufferRHI)return;
        FRHIGPUBufferReadback VRead(TEXT("CoursePositions")), IRead(TEXT("CourseIndices"));
        const uint32 VBytes=N*sizeof(FVector3f), IBytes=K*(Lod.IndexBuffer.Is32Bit()?4:2);
        VRead.EnqueueCopy(Cmd,Positions.VertexBufferRHI,VBytes);
        IRead.EnqueueCopy(Cmd,Lod.IndexBuffer.IndexBufferRHI,IBytes);
        Cmd.BlockUntilGPUIdle();
        const void* V=VRead.Lock(VBytes);
        const void* I=IRead.Lock(IBytes);
        if(V && I)
        {
            Out.Vertices.SetNumUninitialized(N);FMemory::Memcpy(Out.Vertices.GetData(),V,VBytes);
            Out.Indices.SetNumUninitialized(K);
            if(Lod.IndexBuffer.Is32Bit())FMemory::Memcpy(Out.Indices.GetData(),I,IBytes);
            else for(uint32 J=0;J<K;++J)Out.Indices[J]=static_cast<const uint16*>(I)[J];
            Read=true;
        }
        if(V)VRead.Unlock();
        if(I)IRead.Unlock();
    });
    FlushRenderingCommands();
    return Read;
}

struct FPassage
{
    FString Name;
    ERealmSide Side;
    FBox Box;
    bool Background=false;
};
}

bool ScanNorthBridgeClearance(ARealmGame& G,const FString& File)
{
    TArray<FPassage> Zones;
    for(const auto& N:G.Nodes)
    {
        if(!IsValid(N) || N->Kind!=ERealmKind::RunWall)continue;
        const FVector P=N->Home, E=N->Extent;
        const double Sign=N->Destination.Y, Top=P.Z+E.Z+123., Bottom=P.Z-E.Z-88.;
        const double Y1=P.Y+.25*Sign,Y2=P.Y+180.*Sign;
        Zones.Add({N->Key.ToString(),N->Side,FBox(FVector(P.X-E.X,FMath::Min(Y1,Y2),Bottom),FVector(P.X+E.X,FMath::Max(Y1,Y2),Top))});
        if(N->Key!="GateInduction")
            Zones.Add({N->Key.ToString()+TEXT("_background"),N->Side,
                FBox(FVector(4150,FMath::Min(P.Y-100.*Sign,Y2),Bottom),FVector(6150,FMath::Max(P.Y-100.*Sign,Y2),Top)),true});
    }
    for(auto Side:{ERealmSide::Iron,ERealmSide::Cloud})
        Zones.Add({Side==ERealmSide::Iron ? TEXT("LookoutIron") : TEXT("LookoutCloud"),Side,
            FBox(FVector(14200,-208,887.5),FVector(15050,628,1096))});
    TMap<UStaticMesh*,FMeshTriangles> Cache;
    TArray<FString> Hits,Errors,ZoneResults;
    TArray<int32> Candidates;Candidates.SetNumZeroed(Zones.Num());
    TArray<int32> FloorFaces;FloorFaces.SetNumZeroed(Zones.Num());
    int32 Instances=0,Batches=0;
    int64 Tested=0;
    for(const auto& B:G.Batches)
    {
        if(!IsValid(B) || !B->GetLevel()->GetOutermost()->GetName().EndsWith(TEXT("NorthBridge")) ||
            B->ActorHasTag(TEXT("ProbeShell")))continue;
        auto* Pieces=B->Pieces.Get();
        UStaticMesh* Mesh=Pieces->GetStaticMesh();
        if(!Mesh){Errors.Add(TEXT("\"Missing batch mesh\""));continue;}
        ++Batches;
        const FString Name=Mesh->GetName();
        for(int32 J=0;J<Pieces->GetInstanceCount();++J)
        {
            ++Instances;
            FTransform Transform;
            if(!Pieces->GetInstanceTransform(J,Transform,true)){Errors.Add(TEXT("\"Missing instance transform\""));continue;}
            const FBox Bounds=Mesh->GetBoundingBox().TransformBy(Transform);
            for(int32 Z=0;Z<Zones.Num();++Z)
            {
                const auto& Zone=Zones[Z];
                if(!InRealm(B->Side,Zone.Side) || !Bounds.Intersect(Zone.Box))continue;
                if(Zone.Background && !B->ActorHasTag(TEXT("BridgeVista")))continue;
                ++Candidates[Z];
                auto* Geometry=Cache.Find(Mesh);
                if(!Geometry)
                {
                    Geometry=&Cache.Add(Mesh);
                    if(!ReadTriangles(Mesh,*Geometry))
                    {Errors.Add(FString::Printf(TEXT("\"Unreadable LOD0: %s\""),*Name));continue;}
                }
                const auto& Ind=Geometry->Indices;
                // The two walkable joins occupy part of the old wall-to-void scan. Keep checking
                // their cooked tread above the walking plane and past the physical edge of the deck.
                const bool IronJoin=Zone.Name==TEXT("WestInduction") && Name==TEXT("GravityLanding");
                const bool CloudJoin=Zone.Name==TEXT("EastEaves") && (Name==TEXT("CloudFlagging") ||
                    Name==TEXT("CloudFlaggingTurn") || Name==TEXT("CloudFlaggingRepair"));
                FBox AboveFloor=Zone.Box,PastLip=Zone.Box;
                if(IronJoin){AboveFloor.Min.Z=147.5;PastLip.Min.X=4450.25;}
                if(CloudJoin){AboveFloor.Min.Z=207.5;PastLip.Max.X=5839.75;}
                TArray<FVector> Tri;Tri.SetNumUninitialized(3);
                int32 Count=0;
                FVector Witness=FVector::ZeroVector;
                for(int32 K=0;K+2<Ind.Num();K+=3)
                {
                    for(int V=0;V<3;++V)Tri[V]=Transform.TransformPosition(FVector(Geometry->Vertices[Ind[K+V]]));
                    const FBox Face(Tri);
                    ++Tested;
                    if(!Face.Intersect(Zone.Box))continue;
                    // The observation console is a solid interactive fixture. The arch is passable below 125 cm.
                    if(Zone.Name.StartsWith(TEXT("Lookout")))
                    {
                        if((Name==TEXT("CloudB07Reader") || Name==TEXT("GravityB07Reader")) &&
                            Face.Min.X>14530 && Face.Max.X<14760 && Face.Min.Y> -205 && Face.Max.Y< -35)continue;
                        if(Name==TEXT("SpringLookoutLintel") && Face.Min.Z>=1009.9)continue;
                    }
                    auto Touches=[&](const FBox& Volume)
                    {
                        return Face.Intersect(Volume) && FSeparatingAxisPointCheck(Tri,Volume.GetCenter(),Volume.GetExtent(),false).bHit;
                    };
                    if(!Touches(Zone.Box))continue;
                    if((IronJoin || CloudJoin) && !Touches(AboveFloor) && !Touches(PastLip))
                    {++FloorFaces[Z];continue;}
                    if(!Count)Witness=Face.GetCenter();
                    ++Count;
                }
                if(Count)Hits.Add(FString::Printf(TEXT("{\"zone\":\"%s\",\"mesh\":\"%s\",\"instance\":%d,\"triangles\":%d,\"witness_cm\":[%.1f,%.1f,%.1f]}"),
                    *Zone.Name,*Name,J,Count,Witness.X,Witness.Y,Witness.Z));
            }
        }
    }
    if(Zones.Num()!=7 || !Instances)Errors.Add(TEXT("\"Incomplete NorthBridge inventory\""));
    for(int I=0;I<Zones.Num();++I)
    {
        const auto& Z=Zones[I];
        if(!Candidates[I])Errors.Add(FString::Printf(TEXT("\"Empty zone: %s\""),*Z.Name));
        ZoneResults.Add(FString::Printf(TEXT("{\"name\":\"%s\",\"min_cm\":[%.2f,%.2f,%.2f],\"max_cm\":[%.2f,%.2f,%.2f],\"candidate_instances\":%d,\"walkable_join_faces\":%d}"),
            *Z.Name,Z.Box.Min.X,Z.Box.Min.Y,Z.Box.Min.Z,Z.Box.Max.X,Z.Box.Max.Y,Z.Box.Max.Z,Candidates[I],FloorFaces[I]));
    }
    const FString Json=FString::Printf(TEXT("{\n  \"method\":\"Shipping D3D12 LOD0 vertex and index readback, per-instance triangle / AABB SAT\",\n  \"batches\":%d,\"instances\":%d,\"mesh_buffers\":%d,\"triangle_zone_tests\":%lld,\n  \"zones\":[%s],\n  \"illegal_instances\":%d,\"intersections\":[%s],\n  \"errors\":[%s]\n}\n"),
        Batches,Instances,Cache.Num(),Tested,*FString::Join(ZoneResults,TEXT(",\n")),Hits.Num(),*FString::Join(Hits,TEXT(",\n")),*FString::Join(Errors,TEXT(",")));
    return FFileHelper::SaveStringToFile(Json,*File,FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM) && Errors.IsEmpty() && Hits.IsEmpty();
}
