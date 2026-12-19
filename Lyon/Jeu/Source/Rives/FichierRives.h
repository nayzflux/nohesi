#pragma once
#include "CoreMinimal.h"
#include "Dom/JsonObject.h"

class UMaterialInterface;
class UTexture2D;
class UStaticMesh;
class IImageWrapperModule;

namespace Lyon
{
    // Monde logique en mètres. Seule la frontière avec les composants du moteur utilise des cm.
    inline FVector Position(double Est, double Nord, double H) { return { Est-843000.,6519000.-Nord,H-160. }; }
    inline FVector Modele(FVector V) { return {V.X,-V.Y,V.Z}; }
    using FDocument = TSharedPtr<FJsonObject>;
    using FValeurs = TArray<TSharedPtr<FJsonValue>>;
    RIVES_API FString Chemin(const FString& Relatif);
    RIVES_API FDocument Document(const FString& Nom);
    RIVES_API FValeurs Liste(const FString& Nom);
    RIVES_API FVector Triplet(const FValeurs& Valeurs, int32 Offset=0);
    TArray<FVector> Trajet(const FString& Nom);
    struct FLot
    {
        FString Fichier, Matiere, Role, Groupe, Modele, Couche, Atlas;
        TArray<FString> SourcesLOD;
        FBox Limites;
        int32 Triangles = 0;
        FString IdentitePhoto,ParentPhoto;
        int32 NiveauPhoto=0,NbEnfants=0;
        double Portee = 0;
    };
    RIVES_API void Catalogue(const FString& Nom, TArray<FLot>& Sortie);

    struct FSommet
    {
        float X,Y,Z,U,V;
        int8 Nx,Ny,Nz,Nw, Tx,Ty,Tz,Tw;
        uint8 R,G,B,A;
        FVector3f Point() const { return {X,Y,Z}; }
    };
    static_assert(sizeof(FSommet)==32);
    struct RIVES_API FPaquet
    {
        TArray<uint8> Bloc;
        int32 NV=0, NI=0, Largeur=0, Hauteur=0;
        TArray<TArray64<uint8>> Mips;
        const FSommet* Sommets() const { return reinterpret_cast<const FSommet*>(Bloc.GetData()+16); }
        const uint32* Indices() const { return reinterpret_cast<const uint32*>(Sommets()+NV); }
        bool Lire(const FString& Fichier,IImageWrapperModule* Images,int32 TailleMax=4096);
        void Fractionner(double Pas,TArray<FPaquet>& Sections)const;
        UTexture2D* Texture() const;
        UStaticMesh* Maillage(UMaterialInterface* Material, const FVector& Pivot=FVector::ZeroVector) const;
    };
}
