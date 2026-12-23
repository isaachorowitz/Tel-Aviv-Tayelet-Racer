#include "CityBuilder.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInterface.h"
#include "Engine/World.h"
#include "WorldPartition/WorldPartition.h"
#if WITH_EDITOR
#include "StaticMeshResources.h"
#include "PhysicsEngine/BodySetup.h"
#include "Chaos/TriangleMeshImplicitObject.h"
#include "Misc/Paths.h"
#include "Misc/FileHelper.h"
#endif

bool UCityBuilder::HasStreaming(UObject* WorldObject)
{
    UWorld* World=WorldObject?WorldObject->GetWorld():nullptr;
    auto* WP=World?World->GetWorldPartition():nullptr;
    return WP&&WP->IsStreamingEnabled();
}

bool UCityBuilder::InspectShell(UStaticMeshComponent* Component)
{
#if WITH_EDITOR
    if(!IsValid(Component)||!Component->GetOwner()||!Component->GetOwner()->GetActorEnableCollision()||
        !Component->IsQueryCollisionEnabled()||!Component->IsPhysicsCollisionEnabled()||
        Component->GetCollisionResponseToChannel(ECC_Pawn)!=ECR_Block||
        Component->GetCollisionResponseToChannel(ECC_Vehicle)!=ECR_Block)return false;
    UStaticMesh* Mesh=Component->GetStaticMesh();
    if(!Mesh||!Mesh->GetName().EndsWith(TEXT("_Shell"))||!Mesh->GetRenderData()||!Mesh->GetRenderData()->LODResources.Num())return false;
    const FStaticMeshLODResources& LOD=Mesh->GetRenderData()->LODResources[0];
    const auto& Position=LOD.VertexBuffers.PositionVertexBuffer;
    auto* Body=Component->GetBodySetup();
    if(!Body||Body->GetCollisionTraceFlag()!=CTF_UseComplexAsSimple||!Mesh->bAllowCPUAccess||
        !LOD.GetNumVertices()||!Position.GetVertexData()||!LOD.GetNumTriangles())return false;
    Body->CreatePhysicsMeshes();
    if(!Body->TriMeshGeometries.Num())return false;
    const int32 Visible=LOD.GetNumTriangles();
    int32 Physical=0;
    for(const auto& Surf:Body->TriMeshGeometries)if(Surf)Physical+=Surf->Elements().GetNumTriangles();
    if(!Physical)return false;
    TArray<uint8> Bytes;
    Bytes.Reserve(8+36*(Visible+Physical));
    Bytes.Append(reinterpret_cast<const uint8*>(&Visible),4);
    Bytes.Append(reinterpret_cast<const uint8*>(&Physical),4);
    const FTransform World=Component->GetComponentTransform();
    const FVector Origin=World.GetTranslation();
    auto Add=[&Bytes,&Origin,&World](const FVector3f& P)
    {
        // Keep the centimeter offset local. The editor independently verifies the absolute actor position.
        const FVector3f WorldOffset(World.TransformPosition(FVector(P))-Origin);
        Bytes.Append(reinterpret_cast<const uint8*>(&WorldOffset),sizeof(FVector3f));
    };
    const auto Indices=LOD.IndexBuffer.GetArrayView();
    if(Indices.Num()!=Visible*3)return false;
    for(int32 I=0;I<Indices.Num();++I)Add(Position.VertexPosition(Indices[I]));
    for(const auto& Surf:Body->TriMeshGeometries)
    {
        if(!Surf)continue;
        auto Take=[&](const auto& Buffer)
        {
            for(const auto& Tri:Buffer)for(int K=0;K<3;++K)Add(FVector3f(Surf->Particles().GetX(Tri[K])));
        };
        const auto& Tris=Surf->Elements();
        if(Tris.RequiresLargeIndices())Take(Tris.GetLargeIndexBuffer());
        else Take(Tris.GetSmallIndexBuffer());
    }
    const FString Dir=FPaths::ProjectSavedDir()/TEXT("Survey/Geometry");
    IFileManager::Get().MakeDirectory(*Dir,true);
    return Bytes.Num()==8+36*(Visible+Physical)&&FFileHelper::SaveArrayToFile(Bytes,*(Dir/(Mesh->GetName()+TEXT(".bin"))));
#else
    return false;
#endif
}

int32 UCityBuilder::CountTriangles(UStaticMeshComponent* Component)
{
#if WITH_EDITOR
    if(!IsValid(Component)||!Component->IsVisible()||!Component->GetOwner())return 0;
    const UStaticMesh* Mesh=Component->GetStaticMesh();
    if(!Mesh||!Mesh->GetRenderData()||!Mesh->GetRenderData()->LODResources.Num())return 0;
    const FStaticMeshLODResources& Lod=Mesh->GetRenderData()->LODResources[0];
    return int32(Lod.GetNumTriangles());
#else
    return 0;
#endif
}

bool UCityBuilder::InspectSurfaces(UStaticMeshComponent* Component, bool bLandmark)
{
#if WITH_EDITOR
    if(!CountTriangles(Component))return false;
    const UStaticMesh* Mesh=Component->GetStaticMesh();
    const FStaticMeshLODResources& Lod=Mesh->GetRenderData()->LODResources[0];
    const auto& Positions=Lod.VertexBuffers.PositionVertexBuffer;
    const auto& UV=Lod.VertexBuffers.StaticMeshVertexBuffer;
    auto Indices=Lod.IndexBuffer.GetArrayView();
    if(!Positions.GetVertexData()||UV.GetNumTexCoords()<1||Indices.Num()<3)return false;
    TArray<uint8> Bytes;
    for(const FStaticMeshSection& Part:Lod.Sections)
    {
        auto* Surface=Component->GetMaterial(Part.MaterialIndex);
        if(!Surface)return false;
        const FString Name=Surface->GetName();
        if(!bLandmark&&Name!=TEXT("M_TrafficLight")&&Name!=TEXT("M_Sign")&&!Name.StartsWith(TEXT("M_Type")))continue;
        for(uint32 I=Part.FirstIndex;I<Part.FirstIndex+Part.NumTriangles*3;++I)
        {
            if(I>=uint32(Indices.Num()))return false;
            const uint32 Index=Indices[I];
            if(Index>=UV.GetNumVertices()||Index>=Positions.GetNumVertices())return false;
            const FVector3f P=Positions.VertexPosition(Index);
            const FVector2f T=UV.GetVertexUV(Index,0);
            const int32 Slot=Part.MaterialIndex;
            Bytes.Append(reinterpret_cast<const uint8*>(&P),sizeof(P));
            Bytes.Append(reinterpret_cast<const uint8*>(&T),sizeof(T));
            Bytes.Append(reinterpret_cast<const uint8*>(&Slot),sizeof(Slot));
        }
    }
    if(Bytes.IsEmpty())return false;
    const FString Dir=FPaths::ProjectSavedDir()/(bLandmark ? TEXT("Survey/Landmarks") : TEXT("Survey/Lettering"));
    IFileManager::Get().MakeDirectory(*Dir,true);
    return FFileHelper::SaveArrayToFile(Bytes,*(Dir/(Mesh->GetName()+TEXT(".bin"))));
#else
    return false;
#endif
}
