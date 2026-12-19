// Boucle de mesure hors jeu. Les seules commandes du pilote d'essai sont les
// deux pédales et le volant. Il n'impose ni la trajectoire, ni la vitesse.
#include "Dynamique.h"

#include <algorithm>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

namespace
{
struct Point
{
    double x = 0.0, y = 0.0, z = 0.0, station = 0.0;
};

void Attendre(std::istream& source, char attendu)
{
    char lu = 0;
    if (!(source >> lu) || lu != attendu) throw std::runtime_error("Route mal formee.");
}

std::vector<Point> Lire(const char* chemin)
{
    std::ifstream fichier(chemin, std::ios::binary);
    if (!fichier) throw std::runtime_error("Impossible d'ouvrir la route.");
    if (fichier.peek() == 0xEF)
    {
        fichier.ignore(3);
    }
    // Sous-ensemble JSON attendu, strictement [[est,nord,altitude],...].
    Attendre(fichier, '[');
    std::vector<Point> points;
    for (;;)
    {
        Attendre(fichier, '[');
        Point p;
        fichier >> p.x;
        Attendre(fichier, ',');
        fichier >> p.y;
        Attendre(fichier, ',');
        fichier >> p.z;
        Attendre(fichier, ']');
        p.x -= 843000.0;
        p.y = 6519000.0 - p.y;
        if (!std::isfinite(p.x) || !std::isfinite(p.y) || !std::isfinite(p.z))
        {
            throw std::runtime_error("Coordonnees de route invalides.");
        }
        if (!points.empty())
        {
            const Point& precedent = points.back();
            const double ds = std::hypot(p.x - precedent.x, p.y - precedent.y);
            if (ds < 0.005 || ds > 8.0) throw std::runtime_error("Rupture du chemin ou points dupliques.");
            p.station = precedent.station + ds;
        }
        points.push_back(p);
        char separateur = 0;
        if (!(fichier >> separateur)) throw std::runtime_error("Fin de route prematuree.");
        if (separateur == ']') break;
        if (separateur != ',') throw std::runtime_error("Separateur de route invalide.");
    }
    if (points.size() < 4 || points.back().station < 50.0) throw std::runtime_error("Route trop courte.");
    return points;
}

Point Echantillon(const std::vector<Point>& points, double station)
{
    const auto borne = std::lower_bound(points.begin() + 1, points.end(), station,
                                        [](const Point& p, double s) { return p.station < s; });
    const auto haut = borne == points.end() ? points.end() - 1 : borne;
    const Point& a = *(haut - 1);
    const Point& b = *haut;
    const double t = (station - a.station) / (b.station - a.station);
    return {a.x + t * (b.x - a.x), a.y + t * (b.y - a.y), a.z + t * (b.z - a.z), station};
}

struct Projection
{
    double distance = 1.e9, station = 0.0;
    std::size_t indice = 1;
};

Projection Projeter(const Lyon::FConduite& v, const std::vector<Point>& points, std::size_t indice)
{
    Projection meilleur;
    const std::size_t debut = indice > 6 ? indice - 6 : 1;
    const std::size_t fin = std::min(points.size(), indice + 30);
    for (std::size_t i = debut; i < fin; ++i)
    {
        const Point& a = points[i - 1];
        const Point& b = points[i];
        const double ds = b.station - a.station;
        const double dx = (b.x - a.x) / ds, dy = (b.y - a.y) / ds;
        const double local = (v.X - a.x) * dx + (v.Y - a.y) * dy;
        const double avance = std::clamp(local, 0.0, i == points.size() - 1 ? ds + 10.0 : ds);
        const double distance = std::hypot(v.X - a.x - dx * avance, v.Y - a.y - dy * avance);
        if (distance < meilleur.distance) meilleur = {distance, a.station + avance, i};
    }
    return meilleur;
}

void Suivi(const std::string& nom, const std::vector<Point>& points, int cadence, double humide,
           std::ostream& resultats, std::ostream& trace)
{
    Lyon::FConduite v;
    const Point depart = points.front();
    const Point axe = Echantillon(points, 3.0);
    v.X = depart.x;
    v.Y = depart.y;
    v.Cap = std::atan2(axe.y - depart.y, axe.x - depart.x);
    constexpr double vitesseTest = 30.0 / 3.6;
    const double longueur = points.back().station;
    const double dt = 1.0 / cadence;
    const double delaiMax = longueur / 4.0 + 20.0;
    double temps = 0.0, cumul = 0.0, maxV = 0.0, minimumV = 100.0;
    double maxErreur = 0.0, somme = 0.0, stationMax = 0.0;
    Projection p;
    int n = 0;
    while (temps < delaiMax)
    {
        p = Projeter(v, points, p.indice);
        if (p.station >= longueur) break;
        if (p.distance > maxErreur)
        {
            maxErreur = p.distance;
            stationMax = p.station;
        }
        somme += p.distance * p.distance;
        ++n;
        maxV = std::max(maxV, v.Vitesse);
        if (p.station > 40.0) minimumV = std::min(minimumV, v.Vitesse);

        // Pente sur empattement, puis poursuite d'un point devant l'essieu arrière.
        const Point avant = Echantillon(points, p.station + 1.425);
        const Point arriere = Echantillon(points, p.station - 1.425);
        const double pente = std::atan2(avant.z - arriere.z, 2.85);
        const double regard = std::max(3.75, v.Vitesse * 0.66 + 0.75);
        const Point visee = Echantillon(points, p.station + regard - 1.425);
        const double c = std::cos(v.Cap), s = std::sin(v.Cap);
        const double dx = (visee.x - v.X) * c + (visee.y - v.Y) * s + 1.425;
        const double dy = (visee.y - v.Y) * c - (visee.x - v.X) * s;
        const double angle = std::atan2(5.7 * dy, dx * dx + dy * dy);
        const double direction = std::clamp(angle / 0.247, -1.0, 1.0);

        // Régulateur PI. La charge en côte est précompensée par la pente mesurée.
        const double erreur = vitesseTest - v.Vitesse;
        if (std::abs(erreur) < 1.8) cumul = std::clamp(cumul + dt * erreur, -1.7, 1.7);
        const double commande = 0.14 + 0.065 * cumul + 0.23 * erreur + 1.8 * std::sin(pente);
        const double gaz = std::clamp(commande, 0.0, 0.48);
        const double frein = std::clamp(-commande, 0.0, 0.20);
        if (cadence == 60 && n % 6 == 1)
        {
            trace << nom << ',' << humide << ',' << temps << ',' << p.station << ',' << v.X + 843000.0 << ','
                  << 6519000.0 - v.Y << ',' << p.distance << ',' << v.Vitesse * 3.6 << ',' << pente << ','
                  << v.Cap << ',' << direction << ',' << gaz << ',' << frein << '\n';
        }
        v.Avancer(dt, gaz, frein, direction, false, pente, humide);
        temps += dt;
    }
    const double rms = std::sqrt(somme / n);
    resultats << nom << ',' << cadence << ',' << humide << ',' << longueur << ',' << temps << ','
              << minimumV * 3.6 << ',' << maxV * 3.6 << ',' << rms << ',' << maxErreur << ',' << stationMax << '\n';
    std::cout << "  " << nom << " " << cadence << " Hz, eau " << humide << ", RMS "
              << rms << " m, pic " << maxErreur << " m a " << stationMax << " m, "
              << minimumV * 3.6 << ".." << maxV * 3.6 << " km/h\n";
    if (p.station < longueur || rms > 0.16 || maxErreur > 0.48 || minimumV < 25.0 / 3.6 || maxV > 34.0 / 3.6)
    {
        throw std::runtime_error("Le pilote d'essai ne suit pas la chaussee dans les tolerances prevues.");
    }
}
}

void EssaisChaussees(int argc, char** argv)
{
    if (argc == 1)
    {
        std::cout << "Parcours avec donnees du terrain non executes.\n";
        return;
    }
    if (argc % 2 != 1) throw std::runtime_error("Arguments attendus par paires nom, fichier.");
    std::ofstream resultats("parcours.csv", std::ios::trunc);
    std::ofstream trace("trajectoires.csv", std::ios::trunc);
    if (!resultats || !trace) throw std::runtime_error("Impossible d'ecrire les traces.");
    resultats << "route,hz,humide,longueur_m,duree_s,vmin_apres_40m_kmh,vmax_kmh,ecart_rms_m,ecart_max_m,station_pic_m\n";
    trace << "route,humide,temps_s,station_m,est,nord,ecart_m,vitesse_kmh,pente_rad,cap_rad,direction,gaz,frein\n";
    resultats << std::setprecision(10);
    trace << std::setprecision(14);
    for (int i = 1; i < argc; i += 2)
    {
        const std::vector<Point> points = Lire(argv[i + 1]);
        for (double humide : {0.0, 1.0})
        {
            for (int cadence : {5, 30, 60, 240})
            {
                Suivi(argv[i], points, cadence, humide, resultats, trace);
            }
        }
    }
}

