#include "CityBuilder.h"
#include "Animation/AnimSequence.h"
#include "Engine/SkeletalMesh.h"
#if WITH_EDITOR
#include "Animation/AnimData/IAnimationDataController.h"
#include "AssetRegistry/AssetRegistryModule.h"
#include "Misc/Paths.h"
#include "Misc/FileHelper.h"
#include "Misc/PackageName.h"
#include "UObject/Package.h"
#include "UObject/SavePackage.h"
#include "Serialization/MemoryReader.h"
#endif

UAnimSequence* UCityBuilder::ImportAction(const FString& PackagePath,const FString& SourceFile,USkeletalMesh* Ref)
{
#if WITH_EDITOR
    if(!Ref||!Ref->GetSkeleton()||!PackagePath.StartsWith(TEXT("/Game/City/Actions/A_"))||
        !FPackageName::IsValidLongPackageName(PackagePath))return nullptr;
    TArray<uint8> Bytes;
    if(!FFileHelper::LoadFileToArray(Bytes,*SourceFile)||Bytes.Num()<20||Bytes.Num()>8*1024*1024)return nullptr;
    FMemoryReader In(Bytes);
    int32 Magic,Count,Fps,Rows;
    In<<Magic<<Count<<Fps<<Rows;
    const FReferenceSkeleton& Rig=Ref->GetRefSkeleton();
    if(Magic!=0x31435442||Rows<2||Rows>360||Fps<10||Fps>60||Rig.GetRawBoneNum()!=Count||
        Bytes.Num()!=16+Count*Rows*28)return nullptr;
    struct FRigChannel {TArray<FVector3f> P,S;TArray<FQuat4f> Q;};
    TArray<FRigChannel> Keys;
    Keys.SetNum(Count);
    for(int I=0;I<Count;++I)
    {
        auto& K=Keys[I];
        const auto& Rest=Rig.GetRawRefBonePose()[I];
        for(int Frame=0;Frame<Rows;++Frame)
        {
            FVector3f Loc;FQuat4f Rot;
            In<<Loc.X<<Loc.Y<<Loc.Z<<Rot.X<<Rot.Y<<Rot.Z<<Rot.W;
            if(In.IsError()||!Rot.IsNormalized()||Loc.ContainsNaN()||Loc.Size()>450.f)return nullptr;
            K.P.Add(Loc);K.Q.Add(Rot);K.S.Add(FVector3f(Rest.GetScale3D()));
        }
    }
    if(!In.AtEnd())return nullptr;
    UPackage* Package=CreatePackage(*PackagePath);Package->FullyLoad();
    const FName Name(*FPackageName::GetLongPackageAssetName(PackagePath));
    auto* Anim=FindObjectFast<UAnimSequence>(Package,Name);
    const bool Fresh=Anim==nullptr;
    if(Fresh)Anim=NewObject<UAnimSequence>(Package,Name,RF_Public|RF_Standalone|RF_Transactional);
    Anim->SetSkeleton(Ref->GetSkeleton());
    Anim->SetPreviewMesh(Ref);
    auto& Controller=Anim->GetController();
    {
        IAnimationDataController::FScopedBracket Bracket(Controller,FText::FromString(TEXT("Balagan movement")),false);
        Controller.InitializeModel();
        Controller.RemoveAllBoneTracks(false);
        Controller.SetFrameRate(FFrameRate(Fps,1),false);
        Controller.SetNumberOfFrames(FFrameNumber(Rows-1),false);
        for(int I=0;I<Count;++I)
        {
            const FName Bone=Rig.GetBoneName(I);
            if(!Controller.AddBoneCurve(Bone,false)||!Controller.SetBoneTrackKeys(Bone,Keys[I].P,Keys[I].Q,Keys[I].S,false))
            {
                UE_LOG(LogTemp,Error,TEXT("Could not bind action curve %s on %s"),*Bone.ToString(),*PackagePath);return nullptr;
            }
        }
        Controller.NotifyPopulated();
    }
    if(Fresh)FAssetRegistryModule::AssetCreated(Anim);
    Anim->MarkPackageDirty();
    FSavePackageArgs Args;Args.TopLevelFlags=RF_Public|RF_Standalone;
    FString File=FPackageName::LongPackageNameToFilename(PackagePath,FPackageName::GetAssetPackageExtension());
    return UPackage::SavePackage(Package,Anim,*File,Args)?Anim:nullptr;
#else
    return nullptr;
#endif
}
