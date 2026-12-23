#include "StreetInstances.h"
#include "Components/InstancedStaticMeshComponent.h"

AStreetInstances::AStreetInstances()
{
    Pieces=CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("Pieces"));
    SetRootComponent(Pieces);
    Pieces->SetMobility(EComponentMobility::Static);
    Pieces->SetCanEverAffectNavigation(false);
}
void AStreetInstances::Populate(UStaticMesh* Mesh,const TArray<FTransform>& Locations,bool bPhysical,int32 CullDistance)
{
    Modify();
    Pieces->Modify();
    Pieces->ClearInstances();
    Pieces->SetStaticMesh(Mesh);
    Pieces->SetCollisionProfileName(bPhysical?TEXT("BlockAll"):TEXT("NoCollision"));
    Pieces->SetCullDistances(int32(CullDistance*.9f),CullDistance);
    Pieces->AddInstances(Locations,false,true,false);
    MarkPackageDirty();
}
