#include "CityBuilder.h"
#include "Engine/SkeletalMesh.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"

bool UCityBuilder::WriteReference(USkeletalMesh* Mesh)
{
#if WITH_EDITOR
    if(!IsValid(Mesh))return false;
    const FReferenceSkeleton& Skeleton=Mesh->GetRefSkeleton();
    const FString Folder=FPaths::ProjectSavedDir()/TEXT("Rigs");
    IFileManager::Get().MakeDirectory(*Folder,true);
    FString Data=TEXT("index,name,parent,x,y,z,qx,qy,qz,qw,sx,sy,sz\n");
    for(int32 I=0;I<Skeleton.GetRawBoneNum();++I)
    {
        const FTransform Bone(Mesh->GetComposedRefPoseMatrix(I));
        const FVector P=Bone.GetTranslation(),S=Bone.GetScale3D();
        const FQuat Q=Bone.GetRotation();
        Data+=FString::Printf(TEXT("%d,%s,%d,%.9f,%.9f,%.9f,%.10f,%.10f,%.10f,%.10f,%.9f,%.9f,%.9f\n"),
            I,*Skeleton.GetBoneName(I).ToString(),Skeleton.GetParentIndex(I),P.X,P.Y,P.Z,Q.X,Q.Y,Q.Z,Q.W,S.X,S.Y,S.Z);
    }
    return FFileHelper::SaveStringToFile(Data,*(Folder/(Mesh->GetName()+TEXT(".csv"))),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
#else
    return false;
#endif
}

#if WITH_EDITOR
#include "MeshDescription.h"
#include "SkeletalMeshAttributes.h"
#include "StaticToSkeletalMeshConverter.h"
#include "SkinnedAssetCompiler.h"
#include "Materials/MaterialInterface.h"
#include "AssetRegistry/AssetRegistryModule.h"
#include "Misc/PackageName.h"
#include "UObject/SavePackage.h"
#include "PhysicsEngine/PhysicsAsset.h"

namespace {
struct FStreetVertex {
    FVector3f Position,Normal;
    uint16 Joints[4];
    float Weights[4];
};
struct FStreetFace {
    int32 Corners[3];
    FVector2f Texels[3];
    int32 Cloth;
};
static_assert(sizeof(FStreetVertex)==48&&sizeof(FStreetFace)==40);
}
#endif

USkeletalMesh* UCityBuilder::ImportActorSkin(const FString& PackagePath,const FString& SourceFile,
    const TArray<UMaterialInterface*>& Materials,USkeletalMesh* Reference)
{
#if WITH_EDITOR
    if(!IsValid(Reference)||!PackagePath.StartsWith(TEXT("/Game/City/Cast/"))||
        !FPackageName::IsValidLongPackageName(PackagePath)||Materials.IsEmpty())return nullptr;
    TArray<uint8> Data;
    if(!FFileHelper::LoadFileToArray(Data,*SourceFile)||Data.Num()<12||FMemory::Memcmp(Data.GetData(),"TLVS",4))return nullptr;
    int32 Count=0,N=0;
    FMemory::Memcpy(&Count,Data.GetData()+4,4);FMemory::Memcpy(&N,Data.GetData()+8,4);
    if(Count<1||Count>300000||N<1||N>500000||Data.Num()!=12+Count*48+N*40)return nullptr;
    const auto* Vertices=reinterpret_cast<const FStreetVertex*>(Data.GetData()+12);
    const auto* Faces=reinterpret_cast<const FStreetFace*>(Data.GetData()+12+Count*48);
    const auto& Rig=Reference->GetRefSkeleton();
    FMeshDescription Desc;
    FSkeletalMeshAttributes Attr(Desc);Attr.Register();
    auto Points=Attr.GetVertexPositions();
    auto Skin=Attr.GetVertexSkinWeights();
    auto UV=Attr.GetVertexInstanceUVs();UV.SetNumChannels(1);
    auto Normals=Attr.GetVertexInstanceNormals();
    auto Colors=Attr.GetVertexInstanceColors();
    auto Slots=Attr.GetPolygonGroupMaterialSlotNames();
    TArray<FPolygonGroupID> Groups;
    TArray<FSkeletalMaterial> Surface;
    for(UMaterialInterface* M:Materials)
    {
        if(!IsValid(M))return nullptr;
        FPolygonGroupID Group=Desc.CreatePolygonGroup();
        Groups.Add(Group);Slots[Group]=M->GetFName();
        Surface.Emplace(M,true,false,M->GetFName(),M->GetFName());
    }
    Desc.ReserveNewVertices(Count);Desc.ReserveNewTriangles(N);Desc.ReserveNewVertexInstances(N*3);
    using FWeight=UE::AnimationCore::FBoneWeight;
    for(int32 I=0;I<Count;++I)
    {
        const auto& V=Vertices[I];
        if(V.Position.ContainsNaN()||V.Position.GetAbsMax()>1000||!V.Normal.IsNormalized())return nullptr;
        auto Id=Desc.CreateVertex();
        Points[Id]=V.Position;
        FWeight Influence[4];
        int32 Size=0;
        for(int32 J=0;J<4;++J)
        {
            if(V.Joints[J]>=Rig.GetRawBoneNum()||!FMath::IsFinite(V.Weights[J])||V.Weights[J]<0||V.Weights[J]>1)return nullptr;
            if(V.Weights[J]>0.f)Influence[Size++]=FWeight(V.Joints[J],V.Weights[J]);
        }
        if(!Size)return nullptr;
        Skin.Set(Id,TArrayView<const FWeight>(Influence,Size));
    }
    for(int32 I=0;I<N;++I)
    {
        const auto& F=Faces[I]; if(!Groups.IsValidIndex(F.Cloth))return nullptr;
        FVertexInstanceID Inst[3];
        for(int32 J=0;J<3;++J)
        {
            int32 K=F.Corners[J];if(K<0||K>=Count||F.Texels[J].ContainsNaN())return nullptr;
            Inst[J]=Desc.CreateVertexInstance(FVertexID(K));
            Normals[Inst[J]]=Vertices[K].Normal;
            UV.Set(Inst[J],0,F.Texels[J]);Colors[Inst[J]]=FVector4f(1,1,1,1);
        }
        Desc.CreateTriangle(Groups[F.Cloth],MakeArrayView(Inst));
    }
    UPackage* Package=CreatePackage(*PackagePath);
    Package->FullyLoad();
    FName Name(*FPackageName::GetLongPackageAssetName(PackagePath));
    if(FindObjectFast<USkeletalMesh>(Package,Name))return nullptr;
    auto* Mesh=NewObject<USkeletalMesh>(Package,Name,RF_Public|RF_Standalone|RF_Transactional);
    Mesh->SetSkeleton(Reference->GetSkeleton());
    Mesh->SetPhysicsAsset(Reference->GetPhysicsAsset());
    FStaticToSkeletalMeshConverter::FInitializationParams Params;
    Params.Materials=Surface;
    const FMeshDescription* Parts[]={&Desc};
    if(!FStaticToSkeletalMeshConverter::InitializeSkeletalMeshFromMeshDescriptions(Mesh,MakeArrayView(Parts),Rig,Params))return nullptr;
    FSkinnedAssetCompilingManager::Get().FinishCompilation({Mesh});
    FAssetRegistryModule::AssetCreated(Mesh);
    Mesh->MarkPackageDirty();
    FSavePackageArgs Save;
    Save.TopLevelFlags=RF_Public|RF_Standalone;
    Save.SaveFlags=SAVE_NoError;
    FString File=FPackageName::LongPackageNameToFilename(PackagePath,FPackageName::GetAssetPackageExtension());
    if(!UPackage::SavePackage(Package,Mesh,*File,Save))return nullptr;
    UE_LOG(LogTemp,Display,TEXT("TLV_CAST %s vertices=%d faces=%d sections=%d"),*PackagePath,Count,N,Surface.Num());
    return Mesh;
#else
    return nullptr;
#endif
}

#if WITH_EDITOR
#include "PhysicsEngine/SkeletalBodySetup.h"
#include "PhysicsEngine/BoxElem.h"
#endif

UPhysicsAsset* UCityBuilder::BuildChassis(const FString& PackagePath,const TArray<FVector>& Centers,
    const TArray<FVector>& Dimensions)
{
#if WITH_EDITOR
    if(!PackagePath.StartsWith(TEXT("/Game/City/Fleet/"))||!FPackageName::IsValidLongPackageName(PackagePath)||
        Centers.Num()!=Dimensions.Num()||Centers.IsEmpty()||Centers.Num()>12)return nullptr;
    UPackage* Package=CreatePackage(*PackagePath);Package->FullyLoad();
    const FName Name(*FPackageName::GetLongPackageAssetName(PackagePath));
    UPhysicsAsset* Asset=FindObjectFast<UPhysicsAsset>(Package,Name);
    bool bNew=Asset==nullptr;
    if(bNew)Asset=NewObject<UPhysicsAsset>(Package,Name,RF_Public|RF_Standalone|RF_Transactional);
    if(!Asset)return nullptr;
    USkeletalBodySetup* Root;
    if(bNew)
    {
        Root=NewObject<USkeletalBodySetup>(Asset,NAME_None,RF_Transactional);
        Root->BoneName=TEXT("Root");
        Root->PhysicsType=PhysType_Simulated;
        Root->CollisionTraceFlag=CTF_UseSimpleAsComplex;
        Root->DefaultInstance.SetCollisionProfileName(TEXT("Vehicle"));
        Asset->SkeletalBodySetups.Add(Root);
    }
    else
    {
        if(Asset->SkeletalBodySetups.Num()!=1)return nullptr;
        Root=Asset->SkeletalBodySetups[0];Root->Modify();
        Root->AggGeom.EmptyElements();
    }
    for(int32 I=0;I<Centers.Num();++I)
    {
        FVector C=Centers[I],D=Dimensions[I];
        if(C.ContainsNaN()||D.ContainsNaN()||C.GetAbsMax()>2500.||D.GetMin()<=0||D.GetMax()>2500.)return nullptr;
        auto& Shape=Root->AggGeom.BoxElems.AddDefaulted_GetRef();
        Shape.Center=C;Shape.X=D.X;Shape.Y=D.Y;Shape.Z=D.Z;
    }
    Root->InvalidatePhysicsData();Root->CreatePhysicsMeshes();
    Asset->UpdateBodySetupIndexMap();
    Asset->UpdateBoundsBodiesArray();
    if(bNew)FAssetRegistryModule::AssetCreated(Asset);
    Asset->MarkPackageDirty();
    FSavePackageArgs Args;
    Args.TopLevelFlags=RF_Public|RF_Standalone;
    FString File=FPackageName::LongPackageNameToFilename(PackagePath,FPackageName::GetAssetPackageExtension());
    return UPackage::SavePackage(Package,Asset,*File,Args)?Asset:nullptr;
#else
    return nullptr;
#endif
}
