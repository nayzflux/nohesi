// Exécuter avec Outils/dynamique/essai.ps1 depuis la racine du projet.
// Ce banc ne dépend ni d'Unreal, ni d'une scène chargée.
#include "Dynamique.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <random>
#include <stdexcept>
#include <string>

namespace
{
using Lyon::FConduite;
constexpr double Pi = 3.14159265358979323846;
constexpr double Pas = 1.0 / 240.0;
constexpr double Kmh = 3.6;
std::ofstream Fichier;
std::ofstream Courbes;
int Verifications = 0;

void Exiger(bool valide, const char* message)
{
    ++Verifications;
    if (!valide)
    {
        throw std::runtime_error(message);
    }
}

void Resultat(const char* cle, double valeur)
{
    std::cout << "  " << cle << " = " << valeur << '\n';
    Fichier << "  \"" << cle << "\": " << valeur << ",\n";
}

double Norme(const FConduite& v)
{
    return std::hypot(v.Vitesse, v.Lateral);
}

void Trace(const char* etape, double temps, const FConduite& v)
{
    Courbes << etape << ',' << temps << ',' << v.X << ',' << v.Y << ',' << v.Cap << ','
            << v.Vitesse << ',' << v.Lateral << ',' << v.Lacet << ',' << v.Angle << ','
            << v.Rpm << ',' << v.Rapport << ',' << v.Charge << ',' << v.Glisse << ','
            << v.Roulis << ',' << v.Tangage << '\n';
}

void Integrite(const FConduite& v)
{
    for (double n : {v.X, v.Y, v.Cap, v.Vitesse, v.Lateral, v.Lacet, v.Angle, v.Roue,
                     v.Rpm, v.Roulis, v.Tangage, v.Charge, v.Glisse})
    {
        Exiger(std::isfinite(n), "Une variable du modele n'est plus finie.");
    }
    Exiger(v.Rpm >= 809.999 && v.Rpm <= 7120.001, "Regime moteur incoherent.");
    Exiger(v.Rapport == -1 || (v.Rapport >= 1 && v.Rapport <= 8), "Rapport incoherent.");
    Exiger(v.Charge >= 0.0 && v.Charge <= 1.0 && v.Glisse >= 0.0 && v.Glisse <= 1.0, "Signaux hors limites.");
    Exiger(std::abs(v.Angle) <= 32.0001 * Pi / 180.0, "Butee de cremaillere depassee.");
}

void Repos()
{
    FConduite v;
    for (int i = 0; i < 1200; ++i)
    {
        v.Avancer(1.0 / 5.0, 0.0, 0.0, i < 600 ? -1.0 : 1.0, false, 0.0, 0.0);
    }
    Exiger(v.X == 0.0 && v.Y == 0.0 && v.Cap == 0.0 && v.Roue == 0.0, "Derive a l'arret.");
    Exiger(v.Rpm == 810.0 && v.Rapport == 1, "Ralenti instable.");
    v = {};
    v.Avancer(0.1, 0.0, 0.0, 0.06, false, 0.0, 0.0, true);
    Exiger(v.Angle == 0.0, "La zone morte ne filtre pas le stick.");
    v.Avancer(0.1, 0.0, 0.0, 1.0, false, 0.0, 0.0);
    Exiger(v.Angle > 0.05 && v.Angle < 0.3, "Le clavier doit braquer progressivement.");
    v.Avancer(0.25, 0.0, 0.0, 0.0, false, 0.0, 0.0);
    Exiger(std::abs(v.Angle) < 0.01, "Le volant ne revient pas au centre.");
    const double inf = std::numeric_limits<double>::infinity();
    const double nan = std::numeric_limits<double>::quiet_NaN();
    v.Avancer(0.0, 1, 0, 0, false, 0, 0);
    v.Avancer(-1.0, 1, 0, 0, false, 0, 0);
    v.Avancer(inf, 1, 0, 0, false, 0, 0);
    v.Avancer(nan, 1, 0, 0, false, 0, 0);
    v.Avancer(0.2, nan, inf, -inf, false, nan, inf);
    v.Choc(inf, 0.0);
    v.Choc(0.0, nan);
    Exiger(v.X == 0.0 && v.Y == 0.0, "Entrees invalides appliquees.");
    Integrite(v);
}

void Moteur()
{
    FConduite v;
    double zeroCent = 0.0, zeroDeuxCents = 0.0;
    int passages = 0;
    for (int i = 1; i <= 80 * 240; ++i)
    {
        const int ancien = v.Rapport;
        v.Avancer(Pas, 1, 0, 0, false, 0, 0);
        Integrite(v);
        if (v.Rapport != ancien)
        {
            Exiger(v.Rapport == ancien + 1, "Oscillation des rapports a pleine charge.");
            ++passages;
        }
        if (zeroCent == 0.0 && v.Vitesse * Kmh >= 100.0)
        {
            zeroCent = i * Pas;
        }
        if (zeroDeuxCents == 0.0 && v.Vitesse * Kmh >= 200.0)
        {
            zeroDeuxCents = i * Pas;
        }
        if (i % 12 == 0)
        {
            Trace("acceleration", i * Pas, v);
        }
    }
    Resultat("zero_cent_s", zeroCent);
    Resultat("zero_deux_cents_s", zeroDeuxCents);
    Resultat("vitesse_limitee_kmh", v.Vitesse * Kmh);
    Exiger(3.9 <= zeroCent && zeroCent <= 5.5, "Acceleration anormale.");
    Exiger(11.0 < zeroDeuxCents && zeroDeuxCents < 21.0, "Montee a 200 anormale.");
    Exiger(passages >= 5 && v.Vitesse * Kmh >= 245.0 && v.Vitesse * Kmh <= 251.0, "Limiteur incoherent.");
    Exiger(v.Cap == 0.0 && v.Y == 0.0, "Deviation en ligne droite.");
    Exiger(std::abs(v.Roue * 0.352 - v.X) < 1.e-7, "Rotation des roues et distance incoherentes.");
    for (int i = 0; i < 15 * 240; ++i)
    {
        v.Avancer(Pas, 0, 0, 0, false, 0, 0);
    }
    Exiger(v.Rapport == 8, "Absence de surmultiplication a vitesse de croisiere.");
    Exiger(v.Vitesse * Kmh < 217.0, "Absence de retenue moteur.");
    v = {};
    v.Vitesse = 21.0;
    v.Rapport = 7;
    v.Avancer(0.2, 1, 0, 0, false, 0, 0);
    Exiger(v.Rapport < 5 && v.Vitesse > 21.0, "La boite ne retrograde pas a la demande.");
}

double Freinage(double humide)
{
    FConduite v;
    v.Vitesse = 100.0 / Kmh;
    v.Rapport = 4;
    v.Rpm = 3964.0;
    int i = 0;
    while (v.Vitesse > 0.0 && i < 6 * 240)
    {
        const double avant = v.Vitesse;
        v.Avancer(Pas, 0, 1, 0, false, 0, humide);
        ++i;
        Exiger(v.Vitesse >= 0.0 && v.Vitesse <= avant, "Le frein fait repartir la voiture.");
        Exiger(v.Rapport > 0, "Marche arriere avant l'arret.");
        if (i % 6 == 0 || v.Vitesse == 0.0)
        {
            Trace(humide == 1.0 ? "frein_mouille" : "frein_sec", i * Pas, v);
        }
    }
    Exiger(v.Vitesse == 0.0 && v.Tangage < -0.02, "Arret ou plongee au freinage incorrects.");
    v.Avancer(0.2, 0, 0, 0, false, 0, humide);
    Exiger(v.Vitesse == 0.0 && v.Rapport > 0, "Rebond en fin de freinage.");
    return v.X;
}

void MarcheArriere()
{
    FConduite v;
    v.Avancer(0.20, 0, 1, 0, false, 0, 0);
    Exiger(v.Rapport > 0 && v.X == 0.0, "Marche arriere engagee trop tot.");
    for (int i = 0; i < 40; ++i)
    {
        v.Avancer(0.2, 0, 1, 0, false, 0, 0);
    }
    Exiger(v.Rapport == -1 && v.X < -40.0 && v.Vitesse < 0.0, "Marche arriere inoperante.");
    Resultat("recul_limite_kmh", -v.Vitesse * Kmh);
    Exiger(-v.Vitesse * Kmh <= 48.0, "Recul hors limite sur le plat.");
    v.Avancer(0.2, 0, 1, 0.5, false, 0, 0);
    Exiger(v.Lacet < 0.0, "Sens du braquage en marche arriere.");
    for (int i = 0; i < 40; ++i)
    {
        v.Avancer(0.1, 1, 0, 0, false, 0, 0);
        if (v.Vitesse < -0.20)
        {
            Exiger(v.Rapport == -1, "Sens change avant l'arret effectif.");
        }
    }
    Exiger(v.Rapport > 0 && v.Vitesse > 4.0, "Retour a la marche avant impossible.");
}

void Pentes()
{
    for (double rampe : {-0.30, -0.17, 0.0, 0.17, 0.30})
    {
        FConduite v;
        const double pente = std::atan(rampe);
        for (int i = 0; i < 30; ++i)
        {
            v.Avancer(0.2, 0, 0, 0, false, pente, 0);
        }
        Exiger(v.X == 0.0 && v.Vitesse == 0.0, "Le vehicule stationne glisse dans la pente.");
        v.Avancer(0.2, 1, 0, 0, true, pente, 0);
        Exiger(v.X == 0.0 && v.Vitesse == 0.0, "Le frein de stationnement ne tient pas.");
        for (int i = 0; i < 120; ++i)
        {
            v.Avancer(1.0 / 60.0, 1, 0, 0, false, pente, 0);
            Exiger(v.X > -0.03, "Recul au demarrage en cote.");
        }
        Exiger(v.Vitesse > 6.0, "Depart en cote impossible.");
    }
    FConduite haut, bas;
    haut.Vitesse = bas.Vitesse = 12.0;
    haut.Rapport = bas.Rapport = 3;
    haut.Avancer(0.2, 0.0, 0, 0, false, std::atan(0.10), 0);
    bas.Avancer(0.2, 0.0, 0, 0, false, std::atan(-0.10), 0);
    Exiger(haut.Vitesse < 12.0 && bas.Vitesse > 12.0, "Signe de l'inclinaison inverse.");
}

void Direction()
{
    for (double kmh : {5., 15., 30., 50., 90., 130., 200.})
    {
        for (double mouille : {0.0, 1.0})
        {
            FConduite v, miroir;
            v.Vitesse = miroir.Vitesse = kmh / Kmh;
            v.Rapport = miroir.Rapport = std::clamp(int(1.0 + kmh / 20.0), 1, 8);
            for (int i = 0; i < 720; ++i)
            {
                v.Vitesse = miroir.Vitesse = kmh / Kmh; // banc à vitesse imposée
                v.Avancer(Pas, 0, 0, 1, false, 0, mouille);
                miroir.Avancer(Pas, 0, 0, -1, false, 0, mouille);
                const double derive = std::abs(v.Lateral - 1.425 * v.Lacet) / std::hypot(v.Vitesse, 1.8);
                Exiger(derive < 0.145, "Derive excessive a vitesse constante.");
            }
            Exiger(v.Angle > 0.0 && v.Lacet > 0.0 && v.Y > 0.0 && v.Roulis < 0.0, "Signe du virage incorrect.");
            Exiger(std::abs(v.X - miroir.X) + std::abs(v.Y + miroir.Y) + std::abs(v.Cap + miroir.Cap) < 1.e-8,
                   "Asymetrie gauche/droite.");
            if (kmh == 5.0 && mouille == 0.0)
            {
                Resultat("rayon_centre_a_5_kmh_m", Norme(v) / v.Lacet);
            }
            for (int i = 0; i < 720; ++i)
            {
                v.Avancer(Pas, 0, 0, 0, false, 0, mouille);
            }
            Exiger(std::abs(v.Lateral) < 0.05 && std::abs(v.Lacet) < 0.01, "Retour en ligne droite instable.");
        }
    }
    FConduite v;
    v.Vitesse = 50.0 / Kmh;
    v.Rapport = 3;
    double pic = 0.0;
    for (int i = 0; i < 360; ++i)
    {
        v.Avancer(1.0 / 60.0, i >= 47, 0, i < 47 ? 1 : 0, i >= 22 && i < 47, 0, 0);
        pic = std::max(pic, v.Glisse);
        Trace("frein_main", (i + 1) / 60.0, v);
    }
    Exiger(pic > 0.92 && v.Cap > 0.45, "Le frein a main ne decroche pas le train arriere.");
    Exiger(v.Glisse < 0.01 && std::abs(v.Lateral) < 0.05, "Stabilisation apres la derive incorrecte.");
}

void Contacts()
{
    FConduite direct;
    direct.Vitesse = 20.0;
    direct.Choc(-2, 0);
    Exiger(std::abs(direct.Vitesse + 1.6) < 1.e-10, "Restitution d'un choc frontal incorrecte.");
    const double apres = direct.Vitesse;
    direct.Choc(-2, 0);
    direct.Choc(0, 0);
    Exiger(direct.Vitesse == apres, "Impulsion appliquee deux fois.");
    std::mt19937 alea(0xB17E);
    std::uniform_real_distribution<double> uniforme(-1.0, 1.0);
    for (int i = 0; i < 20000; ++i)
    {
        FConduite v;
        v.Cap = uniforme(alea) * Pi;
        v.Vitesse = uniforme(alea) * 70.0;
        v.Lateral = uniforme(alea) * 12.0;
        v.Lacet = uniforme(alea) * 3.0;
        const double nx = uniforme(alea), ny = uniforme(alea);
        const double avant = Norme(v), rotation = std::abs(v.Lacet);
        v.Choc(nx, ny, uniforme(alea) + 0.5);
        Exiger(Norme(v) <= avant + 1.e-9 && std::abs(v.Lacet) <= rotation, "Gain d'energie au choc.");
        const double vx = v.Vitesse * std::cos(v.Cap) - v.Lateral * std::sin(v.Cap);
        const double vy = v.Vitesse * std::sin(v.Cap) + v.Lateral * std::cos(v.Cap);
        Exiger(vx * nx + vy * ny >= -1.e-9, "La voiture continue a penetrer l'obstacle.");
    }
}

FConduite Parcours(int cadence)
{
    FConduite v;
    for (int s = 0; s < 20; ++s)
    {
        const double volant = s == 2 ? 0.87 : (s == 4 ? -0.7 : (s == 11 ? -0.8 : 0.0));
        for (int i = 0; i < cadence; ++i)
        {
            v.Avancer(1.0 / cadence, s < 5 || s >= 13 ? 0.72 : 0.0, s >= 7 && s < 13 ? 1.0 : 0.0,
                      volant, s == 12, 0.038 * std::sin(s), s >= 8 ? 0.7 : 0.0, true);
        }
    }
    return v;
}

void Cadences()
{
    const FConduite ref = Parcours(240);
    double erreur = 0.0;
    for (int cadence = 5; cadence <= 240; ++cadence)
    {
        const FConduite v = Parcours(cadence);
        erreur = std::max(erreur, std::hypot(v.X - ref.X, v.Y - ref.Y));
        Exiger(v.Rapport == ref.Rapport && std::abs(v.Cap - ref.Cap) < 1.e-8 &&
               std::abs(v.Vitesse - ref.Vitesse) < 1.e-8, "Dynamique dependante du nombre d'images/s.");
    }
    Resultat("ecart_max_5_240_hz_m", erreur);
    Exiger(erreur < 1.e-7, "Position dependante du nombre d'images/s.");
}

void Endurance()
{
    std::mt19937 alea(0x1A37);
    std::uniform_real_distribution<double> u(0.0, 1.0);
    double vitesseMax = 0.0, lacetMax = 0.0;
    for (int cas = 0; cas < 250; ++cas)
    {
        FConduite v;
        v.Vitesse = 60.0 * u(alea);
        v.Rapport = std::clamp(int(1.0 + v.Vitesse / 7.0), 1, 8);
        for (int palier = 0; palier < 75; ++palier)
        {
            const double gaz = u(alea) > 0.35 ? u(alea) : 0.0;
            const double frein = gaz > 0.0 ? 0.0 : u(alea);
            const double direction = 2.0 * u(alea) - 1.0;
            const bool main = u(alea) < 0.065;
            const double pente = 0.29 * (2.0 * u(alea) - 1.0);
            const double humide = u(alea);
            for (int i = 0; i < 10; ++i)
            {
                const double dt = Pas + 0.195 * std::pow(u(alea), 3.0);
                v.Avancer(dt, gaz, frein, direction, main, pente, humide, cas % 2 == 0);
                Integrite(v);
                vitesseMax = std::max(vitesseMax, Norme(v));
                lacetMax = std::max(lacetMax, std::abs(v.Lacet));
                if (u(alea) < 0.002)
                {
                    v.Choc(2.0 * u(alea) - 1.0, 2.0 * u(alea) - 1.0);
                }
            }
        }
    }
    Exiger(vitesseMax < 85.0 && lacetMax < 12.0, "Divergence sous sollicitations aleatoires.");
    Resultat("pas_rendu_aleatoires", 187500.0);
}
}

void EssaisChaussees(int argc, char** argv);

int main(int argc, char** argv)
{
    try
    {
        std::cout << std::setprecision(7);
        Fichier.open("mesures.json", std::ios::trunc);
        Courbes.open("courbes.csv", std::ios::trunc);
        Exiger(Fichier.good() && Courbes.good(), "Sorties du banc inaccessibles.");
        Fichier << "{\n" << std::setprecision(12);
        Courbes << "essai,temps_s,x_m,y_m,cap_rad,v_m_s,lateral_m_s,lacet_rad_s,angle_rad,rpm,rapport,charge,glisse,roulis_rad,tangage_rad\n";
        Courbes << std::setprecision(12);
        Repos();
        Moteur();
        const double sec = Freinage(0.0), mouille = Freinage(1.0);
        Resultat("freinage_cent_sec_m", sec);
        Resultat("freinage_cent_mouille_m", mouille);
        Exiger(sec > 34.0 && sec < 43.0 && mouille > 1.29 * sec && mouille < 67.0, "Distances de freinage anormales.");
        MarcheArriere();
        Pentes();
        Direction();
        Contacts();
        Cadences();
        Endurance();
        EssaisChaussees(argc, argv);
        Fichier << "  \"verifications\": " << Verifications << ",\n  \"succes\": true\n}\n";
        std::cout << "OK - " << Verifications << " verifications.\n";
        return 0;
    }
    catch (const std::exception& e)
    {
        std::cerr << "ECHEC - " << e.what() << '\n';
        if (Fichier.good()) Fichier << "  \"succes\": false\n}\n";
        return 1;
    }
}
