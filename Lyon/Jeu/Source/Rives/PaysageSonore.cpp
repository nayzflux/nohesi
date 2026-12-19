#if !defined(LYON_SON_AUTONOME)
#include "PaysageSonore.h"

#include "Components/AudioComponent.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#endif

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdint>

// Le même moteur DSP est exécuté par le mélangeur et le banc hors jeu Outils/son.
namespace LyonSon
{
constexpr int Frequence = 48000;
constexpr float Dt = 1.f / Frequence;
constexpr float Tour = 6.28318530718f;

inline float Borner(float X, float Min, float Max)
{
    return std::isfinite(X) ? std::clamp(X, Min, Max) : Min;
}
inline float Un(float X) { return Borner(X, 0.f, 1.f); }
inline float Melange(float X, float Y, float T) { return (Y == 0.f && std::abs(X) < 1.e-16f) ? 0.f : X + (Y - X) * T; }
inline float Sin(float Tours) { return std::sin(Tour * Tours); }
inline float Arrondir(float X) { return X / std::sqrt(1.f + X * X); }
inline float Retomber(float X, float Coeff) { return X > 1.e-9f ? X * Coeff : 0.f; }

struct FContexte
{
    float Rpm = 810.f, Charge = 0.f, Vitesse = 0.f;
    int Rapport = 0;
    float Glisse = 0.f, Humide = 0.f, Fleuve = 0.f, Trafic = 0.f;
    float Cockpit = 0.f, Klaxon = 0.f, Tunnel = 0.f;

    void Lisser(const FContexte& But)
    {
        Rpm = Melange(Rpm, But.Rpm, .00105f);
        Charge = Melange(Charge, But.Charge, .00081f);
        Vitesse = Melange(Vitesse, But.Vitesse, .00063f);
        Glisse = Melange(Glisse, But.Glisse, .0013f);
        Humide = Melange(Humide, But.Humide, .000065f);
        Fleuve = Melange(Fleuve, But.Fleuve, .00009f);
        Trafic = Melange(Trafic, But.Trafic, .000063f);
        Cockpit = Melange(Cockpit, But.Cockpit, .00035f);
        Klaxon = Melange(Klaxon, But.Klaxon, But.Klaxon > Klaxon ? .005f : .0006f);
        Tunnel = Melange(Tunnel, But.Tunnel, .00014f);
        Rapport = But.Rapport;
    }
};

// Triple tampon à un producteur, un lecteur. Chaque côté possède son emplacement.
// Le jeu publie le dernier état sans attente, sans file d'attente et sans écraser un état lu.
class FPasserelle
{
    FContexte Cases[3];
    unsigned Ecriture = 0, Lecture = 1;
    std::atomic<unsigned> Libre{2};
    std::atomic<float> Choc{0.f};
    std::atomic<bool> Appui{false};
    static constexpr unsigned Pret = 4;
    static_assert(std::atomic<unsigned>::is_always_lock_free && std::atomic<float>::is_always_lock_free);

public:
    void Publier(FContexte Etat, float Impact)
    {
        Etat.Rpm = Borner(Etat.Rpm, 500.f, 9000.f);
        Etat.Charge = Un(Etat.Charge);
        Etat.Vitesse = std::isfinite(Etat.Vitesse) ? Borner(Etat.Vitesse, -120.f, 120.f) : 0.f;
        Etat.Glisse = Un(Etat.Glisse);
        Etat.Humide = Un(Etat.Humide);
        Etat.Fleuve = Un(Etat.Fleuve);
        Etat.Trafic = Un(Etat.Trafic);
        Etat.Cockpit = Un(Etat.Cockpit);
        Etat.Tunnel = Un(Etat.Tunnel);
        Etat.Klaxon = Un(Etat.Klaxon);
        Cases[Ecriture] = Etat;
        Ecriture = Libre.exchange(Ecriture | Pret, std::memory_order_acq_rel) & ~Pret;
        // Conserver les événements brefs, y compris si plusieurs ticks tombent dans un bloc audio.
        if (Etat.Klaxon > .5f) { Appui.store(true, std::memory_order_release); }
        if (Impact > 0.f)
        {
            const float Amplitude = Un(Impact);
            float Ancien = Choc.load(std::memory_order_relaxed);
            while (Ancien < Amplitude && !Choc.compare_exchange_weak(Ancien, Amplitude,
                   std::memory_order_release, std::memory_order_relaxed)) {}
        }
    }

    bool Lire(FContexte& But, float& Impact, bool& Klaxon)
    {
        const bool Nouveau = (Libre.load(std::memory_order_acquire) & Pret) != 0;
        if (Nouveau)
        {
            Lecture = Libre.exchange(Lecture, std::memory_order_acq_rel) & ~Pret;
            But = Cases[Lecture];
        }
        Impact = Choc.exchange(0.f, std::memory_order_acquire);
        Klaxon = Appui.exchange(false, std::memory_order_acquire);
        return Nouveau;
    }
};

struct FBruit
{
    std::uint32_t Etat = 0x86da4821u;
    float Tirer()
    {
        Etat ^= Etat << 13;
        Etat ^= Etat >> 17;
        Etat ^= Etat << 5;
        return static_cast<float>(Etat >> 8) * (1.f / 8388608.f) - 1.f;
    }
};

struct FPhase
{
    float Valeur = 0.f;
    float Avance(float Hertz)
    {
        Valeur += Hertz * Dt;
        if (Valeur >= 1.f) { Valeur -= 1.f; }
        return Valeur;
    }
};

struct FFiltre
{
    float Memoire = 0.f;
    float Bas(float X, float A)
    {
        Memoire = Melange(Memoire, X, A);
        return Memoire;
    }
};

// Passe-bande à crête unitaire. Coefficients constants calculés une seule fois.
struct FCavite
{
    float B, A1, A2;
    float Z1 = 0.f, Z2 = 0.f;
    FCavite(float Hz, float Q)
    {
        const float W = Tour * Hz * Dt;
        const float Alpha = std::sin(W) / (2.f * Q);
        B = Alpha / (1.f + Alpha);
        A1 = -2.f * std::cos(W) / (1.f + Alpha);
        A2 = (1.f - Alpha) / (1.f + Alpha);
    }
    float Filtrer(float X)
    {
        const float Entree = B * X + 1.e-18f; // Évite le calcul dénormalisé en fin de résonance.
        const float Y = Entree + Z1;
        Z1 = Z2 - A1 * Y;
        Z2 = -Entree - A2 * Y;
        return Y;
    }
};

template<int N>
struct FLigne
{
    float Donnees[N]{};
    int I = 0;
    float Lire() const { return Donnees[I]; }
    void Ecrire(float X)
    {
        Donnees[I] = X;
        if (++I == N) { I = 0; }
    }
};

// Trois combustions par tour de vilebrequin. Les six impulsions sur deux tours sont
// inégalement énergétiques. Chaque banc excite une ligne de longueur différente.
struct FMoteur
{
    FFiltre Variation, Adm, EchA, EchB, Aspiration, Cloche, Rumeur;
    FLigne<93> Primaire;
    FLigne<177> Gauche;
    FLigne<193> Droite;
    FCavite Silencieux{108.f, 1.34f}, Collecteur{244.f, 1.7f}, Admission{417.f, 1.91f};
    FCavite Airbox{152.f, .61f}, Poussee{382.f, 1.07f}, Fond{66.f, 1.5f};
    FCavite Levage{691.f, 2.f}, Caisse{1490.f, 2.4f}, Soupape{2740.f, 1.8f};
    FPhase Arbre, Turbo, Balourd;
    float Phase = 0.f, Force = 1.f, Alea = 0.f, Rot = 0.f;
    float Turbine = 0.f, Changement = 0.f, Duree = 0.f, Claquement = 0.f;
    float PignonAr = 0.f;
    int Cylindre = 0;

    void Engager(float Charge)
    {
        Changement = 1.f;
        Duree = 0.f;
        Claquement = .17f + .83f * Charge;
    }

    float Emettre(const FContexte& C, FBruit& Hasard, float& Laterale)
    {
        const float N = Hasard.Tirer();
        const float Regime = Un((C.Rpm - 680.f) / 6550.f);
        const float BasRegime = Un((1600.f - C.Rpm) * .0012f);
        // Deux échelles de fluctuations de régime, surtout présentes au ralenti.
        const float Flottement = Variation.Bas(N, .0009f);
        const float Ondulation = Sin(Balourd.Avance(1.7f + 2.7f * Regime));
        const float FrequenceFeu = (C.Rpm / 20.f) * (1.f + (.32f + .21f * BasRegime) *
                                   (Flottement + .042f * Alea + .019f * Ondulation));
        Phase += FrequenceFeu * Dt;
        if (Phase >= 1.f)
        {
            constexpr float Bancs[6] = {1.f, .83f, 1.16f, .91f, .93f, .89f};
            Phase -= 1.f;
            Cylindre = (Cylindre + 1) % 6;
            Alea = Hasard.Tirer();
            Force = Bancs[Cylindre] * (1.f + (.265f + .08f * BasRegime) * Alea);
        }

        // L'explosion a une attaque brève, suivie d'une détente amortie.
        const float Direction = (Cylindre % 2 == 0) ? 1.f : -1.f;
        const float Debut = .074f + .039f * Alea + .029f * Direction;
        const float T = Un((Phase - Debut) * (1.14f + .21f * Alea));
        const float Inverse = 1.f - T;
        const float P2 = Inverse * Inverse, P4 = P2 * P2, P8 = P4 * P4;
        const float Impulsion = 52.f * T * P8 * P8 * P2 * Force;
        const float Cycle = (static_cast<float>(Cylindre) + Phase) * (1.f / 6.f);
        const float Reduction = Changement * Un((.088f - Duree) * 55.f);
        const float Couple = C.Charge * (1.f - .76f * Reduction);
        const float Demi = Sin(3.f * Cycle);
        const float Vib = .087f * Sin(4.f * Cycle) + .032f * Sin(Cycle);
        const float Bouffee = Impulsion * (1.f + N * (.26f + .39f * Couple));
        const float AdmissionAir = Adm.Bas(Hasard.Tirer(), .33f);
        const float Souffle = AdmissionAir - Aspiration.Bas(AdmissionAir, .038f);

        const float A = Gauche.Lire(), B = Droite.Lire(), P = Primaire.Lire();
        Primaire.Ecrire(Bouffee - .35f * P + .12f * (A+B));
        Gauche.Ecrire(EchA.Bas(Bouffee * (.56f + .44f * Direction) - .52f * A + .12f * B, .41f));
        Droite.Ecrire(EchB.Bas(Bouffee * (.56f - .44f * Direction) - .48f * B + .13f * A, .39f));
        const float Somme = A + .83f * B;
        const float Combustion = Bouffee + .42f * P + .78f * Somme;
        const float Echappement = 1.48f * Silencieux.Filtrer(Combustion) + 1.28f * Collecteur.Filtrer(Combustion);
        const float Air = Admission.Filtrer(Bouffee + .29f * Souffle - .59f * P);
        const float Soupapes = Caisse.Filtrer(Combustion) + .71f * Soupape.Filtrer(Combustion);
        const float Cavite = Levage.Filtrer(Combustion - .67f * P);
        const float Corps = .252f * Demi + Vib + .94f * Echappement + .073f * Sin(Phase + .1f);
        const float Mecanique = .27f * (Bouffee - .10f) + (.68f + .56f * Couple) * Air +
                                (.61f + .22f * Couple) * Cavite + (.27f + .26f * Regime) * Soupapes;
        // Pression turbulente à l'admission. La section de passage varie avec l'ouverture.
        const float Agitation = N * (.72f + .88f * Impulsion);
        const float Grain = .70f * Rumeur.Bas(N, .037f) + 1.56f * Fond.Filtrer(Agitation) +
                            (.91f + .72f * Couple) * Airbox.Filtrer(Agitation) +
                            (.34f + .62f * Couple) * Poussee.Filtrer(Agitation);
        const float Voix = Arrondir((.95f + .48f * Couple) * (Corps + Mecanique + Grain));
        const float Gain = (.087f + .052f * Regime + .14f * Couple) * (1.f - .33f * Reduction);
        Laterale = (.015f + .032f * Couple) * (A - B);

        // Transmission, fermeture des gaz et prise du rapport suivant.
        Rot = Melange(Rot, Couple, .000115f);
        Turbine = Melange(Turbine, Regime * (.36f + .64f * Couple), .000095f);
        const float Decharge = (std::max)(Rot - Couple, 0.f);
        const float EntreeAir = (.006f + .044f * Couple * (.15f + Regime) + .074f * Decharge) * Souffle;
        const float Sifflement = Sin(Turbo.Avance(570.f + 2150.f * Turbine)) * .007f * Turbine;
        PignonAr = Melange(PignonAr, C.Rapport < 0 ? 1.f : 0.f, .00045f);
        const float V = std::abs(C.Vitesse);
        const float Pignon = Arbre.Avance(V * (17.3f + 22.f * PignonAr));
        const float Rouage = (.0035f + .025f * PignonAr) * Un(V * .18f) * (Sin(Pignon) + .41f * Sin(Pignon * 2.f));
        const float BruitBoite = Claquement * (.41f * Cloche.Bas(N, .022f) + .096f * Sin(66.f * Duree));
        Claquement = Retomber(Claquement, .99936f);
        Changement = Retomber(Changement, .99988f);
        Duree = (std::min)(Duree + Dt, .16f);
        return Gain * Voix + EntreeAir + Sifflement + Rouage + BruitBoite;
    }
};

// Le bruit de contact grave est en partie commun aux quatre roues. Les aspérités,
// les projections d'eau et la turbulence sur le vitrage diffèrent à chaque oreille.
struct FRoulement
{
    FCavite Pneu, Patinage;
    FFiltre Grave, Bandage, Scie, BruitAir, FluxAir, Gouttes, Spray, Rugosite;
    FPhase Derapage, Roue, Tremblement;
    FCavite Toit, PareBrise;
    float FrequenceGlisse;

    explicit FRoulement(float Ecart)
        : Pneu(211.f + 9.f * Ecart, 2.3f), Patinage(1174.f + 83.f * Ecart, 4.f),
          Toit(716.f + 93.f * Ecart, 6.f), PareBrise(2195.f + Ecart * 155.f, 3.4f),
          FrequenceGlisse(930.f + Ecart * 59.f)
    {
        Roue.Valeur = Ecart > 0.f ? .49f : .07f;
    }

    float Emettre(const FContexte& C, FBruit& Hasard, float Sol)
    {
        const float V = std::abs(C.Vitesse);
        const float Contact = V / (6.f + V);
        const float Pression = V / (36.f + V);
        const float Rouler = (.32f + 1.18f * Pression) * Contact;
        const float A = Hasard.Tirer();
        const float B = Hasard.Tirer();
        const float R = Sin(Roue.Avance(.452f * V));
        const float Irregularites = Grave.Bas(.5f * Sol + .73f * A, .008f + .015f * Pression);
        const float Rugueux = Bandage.Bas(A, .21f + .22f * Pression);
        const float Nappe = .39f * Irregularites + .18f * Pneu.Filtrer(A) + .061f * Rugueux;

        const float Vacillement = Sin(Tremblement.Avance(7.f + Pression * 14.f));
        const float Vibration = Scie.Bas(B, .031f);
        const float Friction = Rugosite.Bas(A, .0011f);
        const float S = Derapage.Avance(FrequenceGlisse * (.85f + .25f * Pression + .18f * C.Glisse +
                                        .078f * Vacillement + 1.07f * Vibration + 2.4f * Friction));
        const float Mordant = Un(.63f + .18f * Vacillement + 14.f * Friction);
        const float Crissement = (.062f * (Sin(S) + .44f * Sin(2.f * S + Vibration)) *
                                 C.Glisse + .43f * Patinage.Filtrer(A)) * (.5f + .73f * Mordant);
        const float Glissant = C.Glisse * Un(V * .32f) * (1.f - .58f * C.Humide);
        const float Sillage = BruitAir.Bas(B, .26f + .22f * Pression);
        const float Vent = Pression * Pression * (.48f * FluxAir.Bas(B, .063f) + .075f * Sillage);
        const float Eau = B - Spray.Bas(B, .4f);
        const float Projection = C.Humide * (.079f * Sillage + .099f * Eau) * Rouler;

        // Impacts irréguliers sur le pavillon, derrière le vitrage et sur la chaussée mouillée.
        const float Averse = C.Humide * (1.f - C.Tunnel);
        const float K = Hasard.Tirer();
        const float Goutte = K > 1.f - .0027f * Averse ? 1.f : 0.f;
        const float Plic = .97f * Toit.Filtrer(Goutte) + .56f * PareBrise.Filtrer(Goutte);
        const float Pluie = (.023f * Gouttes.Bas(K, .55f) + Plic * (.4f + .79f * C.Cockpit)) * Averse;
        return Rouler * Nappe * (1.f + .057f * R) + Glissant * Crissement + Vent + Projection + Pluie;
    }
};

// Rumeur de ville et passage ponctuel. La variation de distance pilote ensemble
// le décalage Doppler, le panoramique, l'atténuation et la couleur du roulement.
struct FQuartier
{
    FFiltre Ville, Rue, Remous, Clapot, Flot, Courant, Bourrasque;
    FPhase Passage, Ondes;
    float Temps = -2.3f, Dist = 5.f, Allure = 11.f, FrequenceBase = 97.f, Sens = 1.f;

    void Emettre(const FContexte& C, FBruit& Hasard, float& Centre, float& Largeur)
    {
        const float U = Hasard.Tirer(), V = Hasard.Tirer(), W = Hasard.Tirer();
        const float Continu = .11f * Ville.Bas(U, .038f) + .038f * Rue.Bas(V, .2f);
        const float Ressac = .71f + .21f * Sin(Ondes.Avance(.19f)) + 11.f * Courant.Bas(W, .00011f);
        const float Eau = C.Fleuve * (.088f * Remous.Bas(W, .075f) + .032f * Clapot.Bas(U, .18f)) * Ressac;
        const float Rive = (.024f * C.Trafic + .045f * C.Fleuve) * Flot.Bas(V - W, .095f);
        const float Dehors = 1.f - .91f * C.Tunnel;
        Centre = Dehors * (Continu * (.23f + .77f * C.Trafic) + Eau);
        Largeur = Dehors * Rive;

        Temps += Dt;
        if (Temps > 4.f)
        {
            Temps = -4.f - (Hasard.Tirer() + 1.f) * (.8f + 6.f * (1.f - C.Trafic));
            Dist = 4.f + 1.85f * Hasard.Tirer();
            Allure = std::clamp(12.f + .46f * std::abs(C.Vitesse) + 6.f * Hasard.Tirer(), 7.f, 48.f);
            Sens = Hasard.Tirer() > 0.f ? 1.f : -1.f;
            FrequenceBase = 95.f + 36.f * Hasard.Tirer();
        }
        const float Axe = Allure * Temps;
        const float Distance = std::sqrt(Axe * Axe + Dist * Dist);
        const float Pan = Axe / Distance;
        const float Gain = Un((4.f - std::abs(Temps)) * 1.1f) * 3.f / Distance * C.Trafic;
        const float P = Passage.Avance(FrequenceBase * 343.f / (343.f + Allure * Pan));
        const float Souffle = Bourrasque.Bas(U, .092f + .91f / Distance);
        const float PassageVoiture = Gain * (.045f * Sin(P) + .022f * Sin(2.f * P) +
                                     .21f * Souffle + .021f * W * (1.f + C.Humide));
        Centre += PassageVoiture;
        Largeur += PassageVoiture * (.48f * Sens + .32f * Pan);
    }
};

struct FAlertes
{
    FCavite Portiere{63.f, 3.1f}, Tole{162.f, 3.f}, Vitrage{541.f, 7.f}, Attache{2380.f, 11.f};
    FPhase Grave, Aigu, Impact;
    float Enveloppe = 0.f, Chute = 0.f, Cote = 0.f, Puissance = 0.f, Duree = 0.f;
    float Assourdi = 0.f;

    void Percuter(float Force, FBruit& Hasard)
    {
        if (Force > .001f && (Duree <= 0.f || Force > Puissance * 1.6f))
        {
            Puissance = Force;
            Cote = Hasard.Tirer() * .32f;
            Duree = .1f;
            Chute = (std::min)(1.f, Chute + Force);
        }
    }

    float Emettre(const FContexte& C, FBruit& Hasard, float& Laterale)
    {
        const float Kl = C.Klaxon;
        const float Vibration = Hasard.Tirer();
        const float K1 = Grave.Avance(408.f + 6.f * Kl + 2.3f * Vibration);
        const float K2 = Aigu.Avance(505.f + 9.f * Kl + 3.4f * Vibration);
        const float Cuivre = Arrondir(1.7f * Sin(K1) + .66f * Sin(2.f * K1 + .07f)) +
                             .83f * Arrondir(1.9f * Sin(K2) + .47f * Sin(2.f * K2 + .16f));
        const float Klaxon = Kl * (.126f * Cuivre + .018f * Vibration + .026f * Sin(K1 * 5.f) + .032f * Sin(K2 * 4.f));

        Duree = (std::max)(0.f, Duree - Dt);
        Enveloppe = Melange(Enveloppe, Chute, .036f);
        Chute = Retomber(Chute, .99937f);
        Assourdi = Melange(Assourdi, Enveloppe, .00039f);
        const float Metal = (Vibration * (Enveloppe + .29f * Assourdi));
        const float Choc = .61f * Sin(Impact.Avance(43.f + 50.f * Enveloppe)) * Enveloppe +
                           1.72f * Portiere.Filtrer(Metal) + 1.24f * Tole.Filtrer(Metal) +
                           .57f * Vitrage.Filtrer(Metal) + .39f * Attache.Filtrer(Metal) +
                           .19f * Metal;
        Laterale = Choc * Cote;
        return Choc + Klaxon;
    }
};

// Premiers rebonds latéraux et réseau de quatre retards premiers entre eux.
// La matrice de Hadamard normalisée conserve l'énergie, puis chaque boucle l'amortit.
struct FEchos
{
    FLigne<643> FacadeG;
    FLigne<1009> FacadeD;
    FLigne<1877> A;
    FLigne<2437> B;
    FLigne<2897> C;
    FLigne<3767> D;
    FFiltre LP[4];

    void Reflechir(float& G, float& Dr, float Tunnel)
    {
        const float EntreeG = FacadeG.Lire(), EntreeD = FacadeD.Lire();
        FacadeG.Ecrire(G);
        FacadeD.Ecrire(Dr);
        const float X = LP[0].Bas(A.Lire(), .42f), Y = LP[1].Bas(B.Lire(), .38f);
        const float Z = LP[2].Bas(C.Lire(), .34f), W = LP[3].Bas(D.Lire(), .30f);
        const float Retour = .145f + .258f * Tunnel;
        A.Ecrire(G + Retour * (X + Y + Z + W));
        B.Ecrire(Dr + Retour * (X - Y + Z - W));
        C.Ecrire(EntreeG + Retour * (X + Y - Z - W));
        D.Ecrire(EntreeD + Retour * (X - Y - Z + W));
        const float Mur = .083f + .13f * Tunnel, Queue = .058f + .19f * Tunnel;
        G += Mur * EntreeD + Queue * (X - .82f * W);
        Dr += Mur * EntreeG + Queue * (Y - .87f * Z);
    }
};

struct FSortie
{
    FFiltre Grave, Verre, Paroi;
    FCavite Habitacle{99.f, 1.23f};
    float Ecouter(float X, float Cockpit)
    {
        const float Interieur = .12f * X + .53f * Paroi.Bas(Verre.Bas(X, .19f), .22f) +
                               .163f * Habitacle.Filtrer(X);
        const float Onde = Melange(X, Interieur, Cockpit);
        const float Y = 1.04f * (Onde - Grave.Bas(Onde, .0031f));
        // Limiteur doux à pente continue, linéaire en dessous de la réserve de crête.
        const float Exc = std::abs(Y) - .60f;
        return Exc <= 0.f ? Y : std::copysign(.60f + .255f * Arrondir(Exc / .255f), Y);
    }
};
}

// Seule la passerelle est partagée avec le jeu. Le reste appartient au générateur audio.
struct FSyntheseLyon
{
    LyonSon::FPasserelle Passerelle;
    LyonSon::FContexte Cible, Etat;
    LyonSon::FBruit Hasard;
    LyonSon::FMoteur Moteur;
    LyonSon::FRoulement Gauche{-1.f}, Droite{1.f};
    LyonSon::FQuartier Quartier;
    LyonSon::FAlertes Alertes;
    LyonSon::FEchos Echos;
    LyonSon::FSortie FinalG, FinalD;
    float Fondu = 0.f;
    int SansTick = 0;
    int Maintien = 0;

    // Un bloc = NbTrames paires gauche/droite. Aucune allocation dans la boucle.
    void Produire(float* Pcm, int NbTrames)
    {
        using namespace LyonSon;
        const int Ancien = Cible.Rapport;
        float Impact = 0.f;
        bool Klaxon = false;
        if (Passerelle.Lire(Cible, Impact, Klaxon))
        {
            SansTick = 0;
            if (Cible.Rapport != Ancien && Ancien > 0 && Cible.Rapport > 0)
            {
                Moteur.Engager(Etat.Charge);
            }
        }
        else
        {
            SansTick = (std::min)(SansTick + NbTrames, 2 * Frequence);
            // Si le monde se fige, éviter de maintenir un klaxon ou un régime maximal.
            if (SansTick > Frequence) { Cible = FContexte{}; }
        }
        if (Klaxon) { Maintien = Frequence / 15; }
        Alertes.Percuter(Impact, Hasard);

        for (int I = 0; I < NbTrames; ++I)
        {
            FContexte But = Cible;
            if (Maintien > 0) { But.Klaxon = 1.f; --Maintien; }
            Etat.Lisser(But);
            const float Sol = Hasard.Tirer();
            float Bloc, Ville, Rives, Alerte;
            const float Source = Moteur.Emettre(Etat, Hasard, Bloc);
            Quartier.Emettre(Etat, Hasard, Ville, Rives);
            const float Avertissement = Alertes.Emettre(Etat, Hasard, Alerte);
            const float Centre = Source + Ville + Avertissement;
            const float Largeur = Bloc + Rives + Alerte;
            float G = Centre + Largeur + Gauche.Emettre(Etat, Hasard, Sol);
            float D = Centre - Largeur + Droite.Emettre(Etat, Hasard, Sol);
            Echos.Reflechir(G, D, Etat.Tunnel);
            Fondu = (std::min)(1.f, Fondu + Dt * 26.f);
            *Pcm++ = Fondu * FinalG.Ecouter(G, Etat.Cockpit);
            *Pcm++ = Fondu * FinalD.Ecouter(D, Etat.Cockpit);
        }
    }
};

#if !defined(LYON_SON_AUTONOME)
UOndeLyon::UOndeLyon(const FObjectInitializer& Initialiseur)
    : Super(Initialiseur)
{
    NumChannels = 2;
    bLooping = true;
    bCanProcessAsync = true;
    Duration = INDEFINITELY_LOOPING_DURATION;
    VirtualizationMode = EVirtualizationMode::PlayWhenSilent;
}

Audio::EAudioMixerStreamDataFormat::Type UOndeLyon::GetGeneratedPCMDataFormat() const
{
    return Audio::EAudioMixerStreamDataFormat::Float;
}

int32 UOndeLyon::OnGeneratePCMAudio(TArray<uint8>& OutAudio, int32 NumSamples)
{
    if (NumSamples <= 0) { return 0; }
    OutAudio.SetNumUninitialized(NumSamples * static_cast<int32>(sizeof(float)), EAllowShrinking::No);
    float* Pcm = reinterpret_cast<float*>(OutAudio.GetData());
    if (Synthese.IsValid())
    {
        Synthese->Produire(Pcm, NumSamples / 2);
        if (NumSamples % 2) { Pcm[NumSamples - 1] = 0.f; }
    }
    else
    {
        FMemory::Memzero(OutAudio.GetData(), OutAudio.Num());
    }
    return NumSamples;
}

UPaysageSonore::UPaysageSonore()
{
    PrimaryComponentTick.bCanEverTick = false;
}

void UPaysageSonore::BeginPlay()
{
    Super::BeginPlay();
    UWorld* Monde = GetWorld();
    AActor* Acteur = GetOwner();
    if (!Acteur || !Monde || Monde->GetNetMode() == NM_DedicatedServer ||
        !Monde->AllowAudioPlayback() || !GEngine || !GEngine->UseSound())
    {
        return;
    }

    Onde = NewObject<UOndeLyon>(this, NAME_None, RF_Transient);
    Onde->SetSampleRate(LyonSon::Frequence);
    Onde->Synthese = MakeShared<FSyntheseLyon, ESPMode::ThreadSafe>();
    Lecteur = NewObject<UAudioComponent>(Acteur, NAME_None, RF_Transient);
    Lecteur->bAutoActivate = false;
    Lecteur->bAutoDestroy = false;
    Lecteur->bIsUISound = false;
    Lecteur->bAllowSpatialization = false;
    Lecteur->bStopWhenOwnerDestroyed = true;
    Lecteur->bShouldRemainActiveIfDropped = true;
    Lecteur->bAlwaysPlay = true;
    Lecteur->bCanPlayMultipleInstances = false;
    if (Acteur->GetRootComponent()) { Lecteur->SetupAttachment(Acteur->GetRootComponent()); }
    Lecteur->RegisterComponent();
    Lecteur->SetSound(Onde);
    Lecteur->Play();
}

void UPaysageSonore::Conduire(float DeltaSeconds, float Rpm, float Charge, float Vitesse, int32 Rapport,
                              float Glisse, float Humide, float Fleuve, float Trafic,
                              bool Cockpit, bool Klaxon, bool Tunnel, float Impact)
{
    // La cadence audio est indépendante de DeltaSeconds et du nombre d'images par seconde.
    (void)DeltaSeconds;
    if (Onde && Onde->Synthese.IsValid())
    {
        const LyonSon::FContexte Etat{Rpm, Charge, Vitesse, Rapport, Glisse, Humide, Fleuve, Trafic,
                                      Cockpit ? 1.f : 0.f, Klaxon ? 1.f : 0.f, Tunnel ? 1.f : 0.f};
        Onde->Synthese->Passerelle.Publier(Etat, Impact);
    }
}

void UPaysageSonore::EndPlay(const EEndPlayReason::Type Raison)
{
    if (IsValid(Lecteur) && !Lecteur->IsBeingDestroyed())
    {
        Lecteur->Stop();
        Lecteur->DestroyComponent();
    }
    Lecteur = nullptr;
    // Le dernier rappel asynchrone peut encore utiliser le synthétiseur détenu par l'onde.
    Onde = nullptr;
    Super::EndPlay(Raison);
}
#endif

