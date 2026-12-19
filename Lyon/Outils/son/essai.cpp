// Exécute exactement le moteur audio natif, hors d'Unreal.
#define LYON_SON_AUTONOME
#include "PaysageSonore.cpp"

#include <array>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <thread>
#include <limits>
#include <fstream>
#include <iomanip>
#include <string_view>
#if defined(LYON_SON_PHYSIQUE)
#include "Dynamique.h"
#endif
#include <vector>

using namespace LyonSon;
using FStereo = std::array<float, 2>;
constexpr int Echantillons = Frequence * 30;

static void Verifier(bool Ok, const char* Erreur)
{
    if (!Ok)
    {
        std::fprintf(stderr, "%s\n", Erreur);
        std::exit(2);
    }
}

static FContexte Trajectoire(float Temps, float& Impact)
{
    FContexte C;
    C.Rapport = 1;
    C.Fleuve = .65f;
    C.Trafic = .54f;
    const auto Rampe = [Temps](float A, float B) { return Un((Temps - A) / (B - A)); };
    if (Temps >= 2.f && Temps < 11.f)
    {
        const float Acceleration = Temps < 4.7f ? Rampe(2.f, 4.7f) :
                                   Temps < 7.9f ? Rampe(4.7f, 7.9f) : Rampe(7.9f, 11.f);
        C.Charge = Rampe(2.f, 2.45f);
        C.Rapport = Temps < 4.7f ? 1 : Temps < 7.9f ? 2 : 3;
        C.Rpm = Melange(C.Rapport == 1 ? 770.f : 4120.f, 6830.f, Acceleration);
        C.Vitesse = 36.f * Rampe(2.f, 11.f);
        C.Fleuve = 1.f - Rampe(3.f, 7.f);
    }
    else if (Temps >= 11.f && Temps < 20.f)
    {
        C.Rapport = Temps < 12.f ? 4 : 5;
        C.Rpm = Temps < 12.f ? 4480.f : 2830.f;
        C.Charge = .29f;
        C.Vitesse = 35.f;
        C.Cockpit = Temps >= 12.5f ? 1.f : 0.f;
        C.Tunnel = Temps > 14.8f && Temps < 18.1f ? 1.f : 0.f;
        C.Klaxon = Temps >= 16.3f && Temps < 16.7f ? 1.f : 0.f;
        C.Humide = Rampe(17.7f, 19.3f);
        C.Fleuve = 0.f;
    }
    else if (Temps >= 20.f && Temps < 25.f)
    {
        const float U = Rampe(20.f, 23.2f);
        C.Rapport = U < .38f ? 5 : U < .81f ? 3 : 1;
        C.Rpm = 770.f + (C.Rapport == 5 ? 2060.f : 3200.f) * (1.f - U);
        C.Vitesse = 35.f * (1.f - U);
        C.Humide = 1.f;
        C.Glisse = Rampe(20.f, 20.45f) * (1.f - Rampe(21.4f, 23.2f));
        C.Fleuve = Rampe(21.f, 23.f);
        Impact = Temps >= 23.2f && Temps < 23.22f ? .86f : 0.f;
    }
    else if (Temps >= 25.f)
    {
        C.Rapport = -1;
        C.Humide = 1.f - Rampe(25.f, 28.f);
        const float Recul = Rampe(25.f, 26.5f) * (1.f - Rampe(27.5f, 28.5f));
        C.Vitesse = -6.5f * Recul;
        C.Rpm = 770.f + 1520.f * Recul;
        C.Charge = .36f * Recul;
    }
    return C;
}

static void Exemple(const char* Nom, int Mode)
{
    FSyntheseLyon Synth;
#if defined(LYON_SON_PHYSIQUE)
    std::ofstream Trame;
    if (Mode == 4)
    {
        Trame.open("conduite.csv");
        Verifier(Trame.good(), "Trace de conduite inaccessible");
        Trame << "dt,rpm,charge,vitesse,rapport,glisse,humide,fleuve,trafic,cockpit,klaxon,tunnel,impact\n";
        Trame << std::setprecision(17);
    }
    Lyon::FConduite Berline;
    int Transitions = 0;
    bool MarcheArriere = false;
    bool GlisseDetectee = false;
#endif
    std::vector<FStereo> Pcm(Echantillons);
    std::array<float, 1600> Bloc{};
    const auto Debut = std::chrono::steady_clock::now();
    for (int I = 0; I < Echantillons; )
    {
        const float T = static_cast<float>(I) * Dt;
        float Impact = 0.f;
        FContexte C = Trajectoire(T, Impact);
        if (Mode == 1)
        {
            constexpr float Regimes[] = {800.f, 1600.f, 2800.f, 4200.f, 6400.f};
            C = FContexte{};
            C.Rpm = Regimes[I / (Frequence * 6)];
            C.Rapport = 2;
            C.Charge = I < Frequence * 6 ? .05f : .76f;
            C.Cockpit = I % (Frequence * 6) < Frequence * 3 ? 0.f : 1.f;
            Impact = 0.f;
        }
        else if (Mode == 2)
        {
            C = FContexte{7200.f, 1.f, 75.f, 5, 1.f, 1.f, 1.f, 1.f, 0.f, 1.f, 1.f};
            Impact = I % (Frequence / 2) < 512 ? 1.f : 0.f;
        }
        else if (Mode == 3)
        {
            C = FContexte{1850.f, .2f, 14.f, 3};
            const int Unit = I / (3 * Frequence);
            C.Humide = Unit == 1 || Unit == 5 ? 1.f : 0.f;
            C.Tunnel = Unit == 2 ? 1.f : 0.f;
            C.Glisse = Unit == 3 || Unit == 5 ? 1.f : 0.f;
            C.Fleuve = Unit == 4 ? 1.f : 0.f;
            C.Klaxon = Unit == 6 ? 1.f : 0.f;
            C.Trafic = Unit == 7 ? 1.f : 0.f;
            C.Cockpit = Unit == 8 ? 1.f : 0.f;
            Impact = Unit == 9 && I % Frequence < 512 ? 1.f : 0.f;
        }
#if defined(LYON_SON_PHYSIQUE)
        if (Mode == 4)
        {
            const int Ancien = Berline.Rapport;
            const double Gaz = T > 1.8f && T < 8.f ? 1. : T >= 8.f && T < 11.f ? .24 :
                               T >= 18.f && T < 21.5f ? .52 : 0.;
            const double Frein = T > 11.6f && T < 16.4f ? .68 : T >= 22.3f && T < 26.4f ? .53 : 0.;
            const bool FreinMain = T > 20.f && T < 20.7f;
            const bool Pluie = T > 17.f && T < 27.f;
            const double Direction = T > 19.8f && T < 20.6f ? -.36 : 0.;
            constexpr float PasJeu = 1.f / 60.f;
            Berline.Avancer(PasJeu, Gaz, Frein, Direction, FreinMain, 0., Pluie ? .85 : 0.);
            if (Berline.Rapport != Ancien) { ++Transitions; }
            MarcheArriere |= Berline.Rapport < 0 && Berline.Vitesse < -1.;
            GlisseDetectee |= Berline.Glisse > .3;
            C = FContexte{static_cast<float>(Berline.Rpm), static_cast<float>(Berline.Charge),
                          static_cast<float>(Berline.Vitesse), Berline.Rapport,
                          static_cast<float>(Berline.Glisse), Pluie ? .85f : 0.f,
                          T < 8.f ? 1.f : 0.f, .61f,
                          T > 8.f && T < 15.f ? 1.f : 0.f,
                          T > 9.f && T < 9.5f ? 1.f : 0.f,
                          T > 8.6f && T < 12.f ? 1.f : 0.f};
            Impact = 0.f;
            Trame << (1. / 60.) << ',' << C.Rpm << ',' << C.Charge << ',' << C.Vitesse << ','
                  << C.Rapport << ',' << C.Glisse << ',' << C.Humide << ',' << C.Fleuve << ','
                  << C.Trafic << ',' << C.Cockpit << ',' << C.Klaxon << ',' << C.Tunnel << ','
                  << Impact << '\n';
        }
#endif
        Synth.Passerelle.Publier(C, Impact);
        const int Nb = std::min(Echantillons - I, Mode == 4 ? Frequence / 60 : 512);
        Synth.Produire(Bloc.data(), Nb);
        for (int J = 0; J < Nb; ++J)
        {
            const float G = Bloc[J * 2], D = Bloc[J * 2 + 1];
            Verifier(std::isfinite(G) && std::isfinite(D) && std::abs(G) <= .856f && std::abs(D) <= .856f,
                     "Echantillon non fini ou hors reserve");
            Pcm[I + J] = {G, D};
        }
        I += Nb;
    }
    const auto Ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - Debut);
    std::printf("%s : %.1f ms pour 30 s, %.2f %% d'un coeur avec les controles\n", Nom, Ms.count(), Ms.count() / 300.);
#if defined(LYON_SON_PHYSIQUE)
    if (Mode == 4)
    {
        Verifier(Transitions >= 6 && MarcheArriere && GlisseDetectee,
                 "Scenario dynamique sans assez de variations");
        std::printf("Dynamique : %d changements de rapport, marche arriere et glisse validees\n", Transitions);
    }
#endif
    std::FILE* F = nullptr;
#ifdef _MSC_VER
    fopen_s(&F, Nom, "wb");
#else
    F = std::fopen(Nom, "wb");
#endif
    Verifier(F && std::fwrite(Pcm.data(), sizeof(FStereo), Pcm.size(), F) == Pcm.size(), "Ecriture impossible");
    Verifier(std::fclose(F) == 0, "Fermeture impossible");
}

// Vérification multithread du transfert de paramètres, en surcharge volontaire.
static void Passage()
{
    FPasserelle Pont;
    std::atomic<bool> Termine{false};
    std::thread Producteur([&]{
        for (int I = 1; I <= 500000; ++I)
        {
            FContexte C;
            C.Rapport = I;
            C.Rpm = static_cast<float>(I % 8100) + 600.f;
            C.Charge = C.Rpm * .0001f;
            C.Klaxon = I == 201 ? 1.f : 0.f;
            Pont.Publier(C, I == 401 ? .8f : 0.f);
        }
        Termine.store(true, std::memory_order_release);
    });
    int Dernier = 0;
    bool Touche = false;
    float Pic = 0.f;
    do
    {
        FContexte C;
        float Force = 0.f;
        bool Kl = false;
        if (Pont.Lire(C, Force, Kl))
        {
            Verifier(C.Rapport > Dernier && C.Rpm == static_cast<float>(C.Rapport % 8100) + 600.f &&
                     C.Charge == C.Rpm * .0001f, "Bloc incoherent");
            Dernier = C.Rapport;
        }
        Touche |= Kl;
        Pic = std::max(Pic, Force);
    } while (!Termine.load(std::memory_order_acquire) || Dernier != 500000);
    Producteur.join();
    Verifier(Touche && Pic == .8f, "Evenement perdu");
}

// Le résultat en régime stationnaire doit rester indépendant de la granularité du mélangeur.
static void Cadence()
{
    FSyntheseLyon A, B;
    std::array<float, 2048> Gauche{}, Droite{};
    FContexte Etat{2140.f, .48f, 17.f, 3, 0.f, .4f, .8f, .4f, 0.f, 0.f, 0.f};
    for (int I = 0; I < 128; ++I)
    {
        A.Passerelle.Publier(Etat, 0.f);
        A.Produire(Gauche.data(), 1024);
        for (int J = 0; J < 8; ++J)
        {
            B.Passerelle.Publier(Etat, 0.f);
            B.Produire(Droite.data() + J * 256, 128);
        }
        Verifier(Gauche == Droite, "Le signal depend de la longueur des blocs");
    }
    Etat.Rpm = std::nanf("");
    Etat.Vitesse = -std::numeric_limits<float>::infinity();
    Etat.Charge = std::numeric_limits<float>::infinity();
    A.Passerelle.Publier(Etat, 0.f);
    for (int I = 0; I < 82; ++I) { A.Produire(Gauche.data(), 1024); }
    Verifier(std::isfinite(Gauche.back()) && std::abs(A.Etat.Rpm - 810.f) < 1.f, "Le repli au ralenti echoue");
}

// Une trame de télémétrie = nombre de paires stéréo, puis les douze paramètres
// de conduite convertis en flottants par le lecteur de trace. Les chemins restent locaux.
static int Rejouer()
{
    std::ifstream Entree("rejeu.bin", std::ios::binary);
    std::ofstream Sortie("rejeu.f32", std::ios::binary);
    Verifier(Entree.good() && Sortie.good(), "Fichiers de rejeu indisponibles");
    FSyntheseLyon Synth;
    std::array<float, 13> Ligne{};
    std::array<float, 4096> Bloc{};
    int Nombre = 0;
    while (Entree.read(reinterpret_cast<char*>(Ligne.data()), sizeof(Ligne)))
    {
        Verifier(Ligne[0] >= 1 && Ligne[0] <= 10 * Frequence &&
                 Ligne[4] >= -1 && Ligne[4] <= 99, "Trame hors plage");
        const int Duree = static_cast<int>(Ligne[0]);
        const FContexte C{Ligne[1], Ligne[2], Ligne[3], static_cast<int>(Ligne[4]),
                          Ligne[5], Ligne[6], Ligne[7], Ligne[8], Ligne[9], Ligne[10], Ligne[11]};
        Synth.Passerelle.Publier(C, Ligne[12]);
        for (int I = 0; I < Duree;)
        {
            const int Paires = std::min(Duree - I, 2048);
            Synth.Produire(Bloc.data(), Paires);
            Sortie.write(reinterpret_cast<const char*>(Bloc.data()),
                         static_cast<std::streamsize>(Paires * 2 * sizeof(float)));
            I += Paires;
        }
        ++Nombre;
    }
    Sortie.close();
    Verifier(Nombre > 0 && Entree.eof() && Entree.gcount() == 0 && Sortie.good(), "Trace incomplete");
    return 0;
}

int main(int Argc, char** Argv)
{
    if (Argc == 2 && std::string_view(Argv[1]) == "--rejeu") { return Rejouer(); }
    Passage();
    Cadence();
    Exemple("trajet.f32", 0);
    Exemple("regimes.f32", 1);
    Exemple("saturation.f32", 2);
    Exemple("couches.f32", 3);
#if defined(LYON_SON_PHYSIQUE)
    Exemple("conduite.f32", 4);
#endif
    return 0;
}


