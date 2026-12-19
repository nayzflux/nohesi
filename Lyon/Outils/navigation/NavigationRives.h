#pragma once
#include "CoreMinimal.h"

namespace Lyon
{
// Repère du jeu en mètres. X est, Y sud, Z = altitude IGN69 moins 160 m.
struct FRouteNav
{
    FString Nom, Commune, Identifiant, Classe;
    int32 Premier=0, Nombre=0, Vitesse=0, Voies=0, Importance=0, Niveau=0;
    int32 Debut=0, Fin=0;
    float Largeur=0.f;
    double Longueur=0.;
    bool SensUnique=false, Pont=false, Tunnel=false, VitesseConnue=false, Accessible=false;
    bool Peage=false, Privee=false, Chemin=false, DesaccordSens=false, ZoneLimitee=false;
};

struct FDepartNav
{
    FString Nom, Commune;
    FVector Position=FVector::ZeroVector;
    double Cap=0., CapRadians=0.; // Cap en degrés pour Unreal, CapRadians pour FConduite.
    int32 Route=-1;
    bool Quartier=false;
};

struct FPositionNav
{
    int32 Route=-1, Segment=-1; // Indice local. Le premier sommet est Points[Routes[Route].Premier + Segment].
    FVector Position=FVector::ZeroVector, Direction=FVector::ZeroVector;
    double Distance=0., Abscisse=0.; // Distance 3D à l'axe et longueur 3D depuis son premier point.
};

struct RIVES_API FNavigation
{
    // Éviter les copies. Les requêtes après chargement sont en lecture seule.
    TArray<FRouteNav> Routes;
    TArray<FVector> Points;
    TArray<FDepartNav> Departs;
    bool Charger();
    bool EstPrete() const { return bCharge; }

    // Distance XY aux polylignes, sans suppression des routes superposées.
    void Proches(FVector Centre, double Rayon, TArray<int32>& Sortie) const;
    // Projection 3D. Direction suit la numérisation déjà orientée des sens uniques.
    bool Localiser(FVector Point, FPositionNav& Sortie, double Rayon=60.) const;
    // Direction facultative de départ en coordonnées du jeu. Le tracé part de la chaussée accessible proche.
    bool Itineraire(FVector Debut, FVector Fin, TArray<FVector>& Trajet, double& Longueur,
                    FVector Direction=FVector::ZeroVector) const;
    // Un code signé vaut +(indice de route+1) en sens direct et son opposé en sens inverse.
    bool ItineraireDetaille(FVector Debut, FVector Fin, TArray<FVector>& Trajet, double& Longueur,
                            TArray<int32>& Codes, FVector Direction=FVector::ZeroVector) const;
private:
    struct FProfilVoie
    {
        float EcartD=0.f, EcartI=0.f, ZD=0.f, ZI=0.f;
    };
    TArray<FProfilVoie> Profils;
    TArray<double> Abscisses;
    TArray<int32> Cellules, References, Noeuds, Arcs;
    TArray<uint64> Interdits;
    int32 X0=0, Y0=0, NX=0, NY=0, Pas=0;
    bool bCharge=false;
    bool Lire(const TArray<uint8>& Fichier);
    bool Transition(int32 Entree, int32 Sortie) const;
    bool Projeter(FVector Point, int32 Index, FPositionNav& Sortie) const;
    bool Accrocher(FVector Point, FVector Direction, FPositionNav& Sortie) const;
    FVector Echantillon(int32 Code, double Abscisse) const;
    void Tracer(const TArray<int32>& Codes, double Debut, double Fin, TArray<FVector>& Trajet) const;
};
}

