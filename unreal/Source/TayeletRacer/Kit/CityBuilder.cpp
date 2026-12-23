#include "CityBuilder.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInterface.h"
#include "PhysicsEngine/BodySetup.h"
#if WITH_EDITOR
#include "MeshDescription.h"
#include "StaticMeshAttributes.h"
#include "StaticMeshCompiler.h"
#include "AssetRegistry/AssetRegistryModule.h"
#include "UObject/SavePackage.h"
#include "UObject/StrongObjectPtr.h"
#include "Misc/PackageName.h"
#include "Misc/FileHelper.h"

namespace {
struct FSurveyFace
{
    FVector3f P[3];
    FVector2f UV[3];
    uint8 Paint[3][4];
    int32 Slot;
};
static_assert(sizeof(FSurveyFace)==76);
bool bBatching=false;
TArray<TStrongObjectPtr<UStaticMesh>> Batched;
bool Finish(UStaticMesh* Mesh)
{
    FStaticMeshCompilingManager::Get().FinishCompilation({Mesh});
    if(UBodySetup* Body=Mesh->GetBodySetup(); Body&&Body->CollisionTraceFlag==CTF_UseComplexAsSimple) Body->CreatePhysicsMeshes();
    Mesh->MarkPackageDirty();
    FSavePackageArgs Save;
    Save.TopLevelFlags=RF_Public|RF_Standalone;
    Save.SaveFlags=SAVE_NoError;
    UPackage* Package=Mesh->GetOutermost();
    const FString File=FPackageName::LongPackageNameToFilename(Package->GetName(),FPackageName::GetAssetPackageExtension());
    return UPackage::SavePackage(Package,Mesh,*File,Save);
}
}
#endif

bool UCityBuilder::SetHorizon(AActor* Actor, bool bSet)
{
#if WITH_EDITOR
    if(Actor && Actor->GetActorLabel().StartsWith(TEXT("TLV_B")) &&
        (Actor->GetActorLabel().EndsWith(TEXT("_Horizon")) || Actor->GetActorLabel().EndsWith(TEXT("_Sea"))))
    {
        if(bSet && Actor->GetIsSpatiallyLoaded())
        {
            Actor->Modify();
            Actor->SetIsSpatiallyLoaded(false);
            Actor->MarkPackageDirty();
        }
        return !Actor->GetIsSpatiallyLoaded();
    }
#endif
    return false;
}

float UCityBuilder::LightingFieldScale(UStaticMesh* Mesh)
{
#if WITH_EDITOR
    if (Mesh&&Mesh->GetNumSourceModels()>0) return Mesh->GetSourceModel(0).BuildSettings.DistanceFieldResolutionScale;
#endif
    return -1.f;
}

void UCityBuilder::OpenSurveyBatch()
{
#if WITH_EDITOR
    bBatching=true;
#endif
}

TArray<FString> UCityBuilder::CloseSurveyBatch()
{
    TArray<FString> Failed;
#if WITH_EDITOR
    bBatching=false;
    TArray<UStaticMesh*> All;
    for(auto& M:Batched) All.Add(M.Get());
    if(All.Num()) UStaticMesh::BatchBuild(All,true);
    for(UStaticMesh* M:All) if(!Finish(M)) Failed.Add(M->GetPathName());
    Batched.Reset();
#endif
    return Failed;
}

UStaticMesh* UCityBuilder::ImportSurveyMesh(const FString& PackagePath, const FString& SourceFile,
    const TArray<UMaterialInterface*>& Materials, bool bPhysical, bool bNanite, float FieldScale)
{
#if WITH_EDITOR
    TArray<uint8> Bytes;
    if ((!PackagePath.StartsWith(TEXT("/Game/City/")) && !PackagePath.StartsWith(TEXT("/Game/Race/"))) || !FFileHelper::LoadFileToArray(Bytes,*SourceFile) ||
        Bytes.Num()<8) return nullptr;
    const bool bSmoothed=FMemory::Memcmp(Bytes.GetData(),"TLV2",4)==0;
    if(!bSmoothed&&FMemory::Memcmp(Bytes.GetData(),"TLV1",4))return nullptr;
    int32 N=0;
    FMemory::Memcpy(&N,Bytes.GetData()+4,4);
    if (N<=0 || N>3000000 || Bytes.Num()!=8+int64(N)*(sizeof(FSurveyFace)+(bSmoothed?3*sizeof(FVector3f):0))) return nullptr;
    const FSurveyFace* Faces=reinterpret_cast<const FSurveyFace*>(Bytes.GetData()+8);
    const auto* Smooth=reinterpret_cast<const FVector3f*>(Faces+N);
    UPackage* Package=CreatePackage(*PackagePath);
    Package->FullyLoad();
    const FName AssetName(*FPackageName::GetLongPackageAssetName(PackagePath));
    UStaticMesh* Mesh=FindObjectFast<UStaticMesh>(Package,AssetName);
    bool bNew=!Mesh;
    if (bNew)
    {
        Mesh=NewObject<UStaticMesh>(Package,AssetName,RF_Public|RF_Standalone|RF_Transactional);
        Mesh->InitResources();
        Mesh->SetLightingGuid();
        Mesh->AddSourceModel();
    }
    else
    {
        Mesh->Modify();
        Mesh->GetStaticMaterials().Reset();
    }
    FStaticMeshSourceModel& Source=Mesh->GetSourceModel(0);
    Source.BuildSettings.bRecomputeNormals=false;
    Source.BuildSettings.bRecomputeTangents=false;
    Source.BuildSettings.bGenerateLightmapUVs=false;
    Source.BuildSettings.bRemoveDegenerates=true;
    Source.BuildSettings.bBuildReversedIndexBuffer=false;
    Source.BuildSettings.bUseFullPrecisionUVs=true;
    if(!FMath::IsFinite(FieldScale)||FieldScale<0.f||FieldScale>1.f)return nullptr;
    Source.BuildSettings.DistanceFieldResolutionScale=FieldScale;
    FMeshDescription Desc;
    FStaticMeshAttributes Attr(Desc);
    Attr.Register();
    Desc.ReserveNewVertices(3*N);
    Desc.ReserveNewVertexInstances(3*N);
    Desc.ReserveNewTriangles(N);
    Desc.ReserveNewEdges(N*3);
    auto Points=Attr.GetVertexPositions();
    auto UVs=Attr.GetVertexInstanceUVs();
    UVs.SetNumChannels(1);
    auto Normals=Attr.GetVertexInstanceNormals();
    auto Tangents=Attr.GetVertexInstanceTangents();
    auto Signs=Attr.GetVertexInstanceBinormalSigns();
    auto Colors=Attr.GetVertexInstanceColors();
    auto Slots=Attr.GetPolygonGroupMaterialSlotNames();
    TMap<int32,FPolygonGroupID> Groups;
    TMap<FVector3f,FVertexID> Shared;
    Shared.Reserve(N);
    int32 Dropped=0;
    for(int32 I=0;I<N;++I)
    {
        const FSurveyFace& F=Faces[I];
        if (!Materials.IsValidIndex(F.Slot) || !Materials[F.Slot]) return nullptr;
        FVector3f A=F.P[1]-F.P[0], B=F.P[2]-F.P[0], Normal=A^B;
        if (!Normal.Normalize() || Normal.ContainsNaN()) { ++Dropped; continue; }
        FVector2f U=F.UV[1]-F.UV[0],V=F.UV[2]-F.UV[0];
        float Det=U.X*V.Y-U.Y*V.X;
        FVector3f Tangent=FMath::Abs(Det)>1.e-10f ? (A*V.Y-B*U.Y)/Det : A;
        Tangent-=Normal*(Tangent|Normal);
        if (!Tangent.Normalize() || Tangent.ContainsNaN()) Tangent=A.GetSafeNormal();
        FPolygonGroupID* Found=Groups.Find(F.Slot);
        if(!Found)
        {
            FPolygonGroupID Id=Desc.CreatePolygonGroup();
            FName Name=Materials[F.Slot]->GetFName();
            Mesh->GetStaticMaterials().Add(FStaticMaterial(Materials[F.Slot],Name,Name));
            Slots[Id]=Name;
            Found=&Groups.Add(F.Slot,Id);
        }
        FVertexInstanceID Instances[3];
        // The export uses a mathematical right-hand cross product. Unreal's front faces are clockwise.
        for(int32 J=0;J<3;++J)
        {
            const FVector3f& Pt=F.P[J];
            if(Pt.ContainsNaN()) return nullptr;
            FVertexID* Which=Shared.Find(Pt);
            if(!Which)
            {
                const FVertexID VId=Desc.CreateVertex();
                Points[VId]=Pt;
                Which=&Shared.Add(Pt,VId);
            }
            FVertexInstanceID Inst=Desc.CreateVertexInstance(*Which);
            Instances[J==0?0:3-J]=Inst;
            UVs.Set(Inst,0,F.UV[J]);
            FVector3f PerCorner=bSmoothed?Smooth[3*int32(&F-Faces)+J]:Normal;
            if(PerCorner.ContainsNaN()||!PerCorner.IsNormalized())return nullptr;
            Normals[Inst]=PerCorner;
            FVector3f Ortho=Tangent-(Tangent|PerCorner)*PerCorner;
            Tangents[Inst]=Ortho.GetSafeNormal(UE_SMALL_NUMBER,Tangent);
            Signs[Inst]=Det<0.f?-1.f:1.f;
            const uint8* C=F.Paint[J];
            auto Linear=FLinearColor::FromSRGBColor(FColor(C[0],C[1],C[2],C[3]));
            Colors[Inst]=FVector4f(Linear.R,Linear.G,Linear.B,Linear.A);
        }
        Desc.CreateTriangle(*Found,MakeArrayView(Instances));
    }
    Mesh->CreateMeshDescription(0,MoveTemp(Desc));
    Mesh->CommitMeshDescription(0);
    Mesh->bAllowCPUAccess=bPhysical;
    Mesh->GetNaniteSettings().bEnabled=bNanite;
    if (bNanite)
    {
        Mesh->GetNaniteSettings().FallbackTarget=ENaniteFallbackTarget::PercentTriangles;
        Mesh->GetNaniteSettings().FallbackPercentTriangles=1.f;
        Mesh->GetNaniteSettings().FallbackRelativeError=0.f;
    }
    Mesh->CreateBodySetup();
    UBodySetup* Body=Mesh->GetBodySetup();
    Body->CollisionTraceFlag=bPhysical?CTF_UseComplexAsSimple:CTF_UseSimpleAsComplex;
    Body->bDoubleSidedGeometry=bPhysical;
    Body->DefaultInstance.SetCollisionProfileName(bPhysical?TEXT("BlockAll"):TEXT("NoCollision"));
    Body->InvalidatePhysicsData();
    if(bNew) FAssetRegistryModule::AssetCreated(Mesh);
    UE_LOG(LogTemp,Display,TEXT("TLV_BAKE %s faces=%d degenerate=%d physical=%d nanite=%d"),
           *PackagePath,N,Dropped,bPhysical,bNanite);
    if(bBatching) { Batched.Add(TStrongObjectPtr<UStaticMesh>(Mesh)); return Mesh; }
    Mesh->Build(true);
    if(!Finish(Mesh)) return nullptr;
    return Mesh;
#else
    return nullptr;
#endif
}
