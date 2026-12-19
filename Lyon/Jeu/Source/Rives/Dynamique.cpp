#include "Dynamique.h"

#include <algorithm>
#include <cmath>

namespace Lyon
{
namespace Berline
{
constexpr double Pas = 1.0 / 240.0;
constexpr double Pi = 3.14159265358979323846;
constexpr double G = 9.80665;
constexpr double DemiBase = 1.425;
constexpr double Voie = 1.62;
constexpr double Rayon = 0.352;
constexpr double Masse = 1770.0;
constexpr double InertieZ = 3180.0;
constexpr double HauteurCG = 0.535;
constexpr double Reduction = 3.15;
constexpr double Rapports[] = {3.30, 4.71, 3.14, 2.10, 1.67, 1.29, 1.00, 0.84, 0.67};
constexpr double TpmParMs = 60.0 * Reduction / (2.0 * Pi * Rayon);

double Limite(double valeur, double borne)
{
    return std::clamp(valeur, -borne, borne);
}

double Commande(double valeur, double bas, double haut)
{
    return std::isfinite(valeur) ? std::clamp(valeur, bas, haut) : 0.0;
}

double Rampe(double valeur)
{
    const double t = std::clamp(valeur, 0.0, 1.0);
    return t * t * (3.0 - 2.0 * t);
}

double Suivre(double valeur, double cible, double duree)
{
    return cible + (valeur - cible) * std::exp(-Pas / duree);
}

void Suspension(double& angle, double& vitesse, double cible, double omega, double amortissement)
{
    vitesse += Pas * omega * (omega * (cible - angle) - 2.0 * amortissement * vitesse);
    angle += Pas * vitesse;
}

// Courbe moteur à pleine charge, en Nm. Le limiteur intervient progressivement.
double Couple(double regime)
{
    return (235.0 + 269.0 * Rampe((regime - 720.0) / 1510.0)
            - 119.0 * Rampe((regime - 4520.0) / 2510.0))
           * (1.0 - Rampe((regime - 6770.0) / 270.0));
}

int ChoisirRapport(int actuel, double vitesse, double pedale, double frein)
{
    if (vitesse < 0.8)
    {
        return 1;
    }
    const double sortie = TpmParMs * vitesse;
    const double haut = 2220.0 + 4420.0 * std::pow(pedale, 1.27);
    const double bas = 1130.0 + 3630.0 * pedale * pedale + frein * 380.0;
    const bool monter = frein < 0.04 || sortie * Rapports[actuel] > 6850.0;
    if (monter && actuel < 8 && sortie * Rapports[actuel] > haut)
    {
        return actuel + 1;
    }
    int suivant = actuel;
    while (suivant > 1 && sortie * Rapports[suivant] < bas && sortie * Rapports[suivant - 1] < haut - 330.0)
    {
        --suivant;
    }
    return suivant;
}

// Pneus agrégés par essieu. Le freinage et la traction consomment une partie
// de l'adhérence disponible, le reste peut produire l'effort transversal.
struct FPneu
{
    double Fx;
    double Fy;
    double Derive;
};

FPneu Essieu(double longitudinal, double transversal, double demande, double capacite,
             double raideur, double blocage)
{
    // La vitesse de relaxation rend le contact amortissant même à l'arrêt
    // et la force s'oppose à la dérive dans les deux sens de marche.
    const double glissement = transversal / std::hypot(longitudinal, 1.80);
    const double perte = 1.0 - 0.19 * Rampe((std::abs(glissement) - 0.15) / 0.33);
    const double besoin = std::tanh(raideur * glissement / capacite);
    // L'ABS et l'antipatinage préservent du pouvoir directeur même à pleine pédale.
    const double reserve = 0.87 * besoin * (1.0 - blocage);
    const double fx = Limite(demande, capacite * 0.982 * std::sqrt(1.0 - reserve * reserve));
    const double reste = std::sqrt(capacite * capacite - fx * fx);
    const double fy = -reste * perte * (1.0 - 0.90 * blocage)
                      * std::tanh(raideur * glissement / reste);
    return {fx, fy, std::abs(glissement)};
}
}

void FConduite::Avancer(double dt, double gaz, double frein, double direction,
                       bool main, double pente, double humide, bool analogique)
{
    using namespace Berline;
    if (!(dt > 0.0) || !std::isfinite(dt))
    {
        return;
    }
    gaz = Commande(gaz, 0.0, 1.0);
    frein = Commande(frein, 0.0, 1.0);
    direction = Commande(direction, -1.0, 1.0);
    pente = Commande(pente, -0.75, 0.75);
    humide = Commande(humide, 0.0, 1.0);
    if (analogique)
    {
        const double zone = Commande(ZoneMorte, 0.0, 0.40);
        const double stick = (std::max)(0.0, (std::abs(direction) - zone) / (1.0-zone));
        direction = std::copysign(stick * (0.71 + 0.29 * stick * stick), direction);
    }

    // Pas fixe indépendant du rendu. Une pause du moteur ne déclenche pas de rattrapage illimité.
    Temps += (std::min)(0.25, dt);
    while (Temps + 1.e-10 >= Pas)
    {
        Temps -= Pas;
        const double vitesseAbs = std::abs(Vitesse);
        const double vitesseTotale = std::hypot(Vitesse, Lateral);
        const double cosPente = std::cos(pente);
        const double poids = Masse * G * cosPente;
        const double penteForce = Masse * G * std::sin(pente);

        // En roulant, la pédale opposée reste un frein. Le sens change seulement
        // après un bref maintien à l’arrêt, jamais pendant un freinage à main.
        if (Rapport < -1 || Rapport == 0 || Rapport > 8)
        {
            Rapport = 1;
        }
        const bool recule = Rapport < 0;
        const double opposee = recule ? gaz : frein;
        const double active = recule ? frein : gaz;
        if (opposee > 0.22 && active < 0.08 && vitesseTotale < 0.16 && !main)
        {
            AttenteR += Pas;
            if (AttenteR >= (recule ? 0.14 : 0.40))
            {
                Rapport = recule ? 1 : -1;
                AttenteR = Pedale = Pression = Passage = 0.0;
                Verrou = 0.24;
            }
        }
        else
        {
            AttenteR = 0.0;
        }
        const bool arriere = Rapport < 0;
        const double commandeFrein = arriere ? gaz : frein;
        const double commandeGaz = commandeFrein > 0.055 ? 0.0 : (arriere ? frein : gaz);
        Pedale = Suivre(Pedale, commandeGaz, commandeGaz > Pedale ? 0.056 : 0.031);
        Pression = Suivre(Pression, commandeFrein, commandeFrein > Pression ? 0.042 : 0.028);
        FreinAR = Suivre(FreinAR, main ? 1.0 : 0.0, main ? 0.055 : 0.079);

        // Crémaillère de 32 degrés. L'amplitude utile et la vitesse de braquage
        // diminuent avec la vitesse, le rappel est plus rapide que la mise en appui.
        const double vrel = vitesseAbs / 7.7;
        const double limiteAngle = (32.0 / (1.0 + vrel * vrel) + 1.08 * Rampe(vitesseAbs / 16.0)) * Pi / 180.0;
        const double cibleAngle = direction * limiteAngle;
        // Traverse d'abord le point milieu lors d'un contre-braquage. Le rappel ne
        // subit pas le filtre de mise en appui. Une seule zone morte pour tout le stick.
        const bool oppose = Angle * cibleAngle < 0.0;
        const bool rappel = oppose || std::abs(Angle) > std::abs(cibleAngle);
        const double reponse = DirectionProfil==0 ? 0.76 : DirectionProfil==2 ? 1.23 : 1.0;
        const double rapide = Rampe((vitesseAbs-10.0)/18.0);
        const double limite = oppose ? 12.6 : rappel ? 10.1 : analogique ? 6.8 : 4.52-0.88*rapide;
        const double vitesseAngle = (std::max)(0.29, limiteAngle * limite) * reponse;
        const double duree = oppose ? 0.020 : rappel ? 0.035 : analogique ? 0.042 : .065+.017*rapide;
        const double commandeAngle = Suivre(Angle, cibleAngle, duree/reponse);
        Angle += Limite(commandeAngle - Angle, Pas * vitesseAngle);
        const double c = std::cos(Angle);
        const double s = std::sin(Angle);

        // Boîte huit rapports, verrouillage temporel et réduction de couple au passage.
        Passage = (std::max)(0.0, Passage - Pas);
        Verrou = (std::max)(0.0, Verrou - Pas);
        if (!arriere && Verrou <= 0.0)
        {
            const int suivant = ChoisirRapport(Rapport, Vitesse, (std::max)(Pedale, 0.95 * commandeGaz), Pression);
            if (suivant != Rapport)
            {
                Passage = suivant > Rapport ? 0.17 : 0.12;
                Verrou = 0.34;
                Rapport = suivant;
            }
        }
        const double sens = arriere ? -1.0 : 1.0;
        const double ratio = Rapports[arriere ? 0 : Rapport];
        // Le convertisseur découple la transmission si la pente entraîne le
        // véhicule dans le sens opposé au rapport engagé.
        const double solidaire = (std::max)(0.0, Vitesse * sens) * TpmParMs * ratio;
        const double embrayage = Rampe((solidaire - 810.0) / 880.0);
        const double convertisseur = 810.0 + Pedale * (arriere ? 750.0 : 1260.0);
        const double regimeCible = (std::min)(7120.0, (std::max)(convertisseur, solidaire));
        Rpm = Suivre(Rpm, regimeCible, Passage > 0.0 ? 0.060 : (embrayage < 0.9 ? 0.132 : 0.041));
        const double regulation = 1.0 - Rampe((vitesseAbs - (arriere ? 11.6 : 68.3)) / 1.7);
        const double transfert = 1.0 - 0.67 * Rampe(Passage / 0.06);
        Charge = Pedale * transfert * regulation * (1.0 - 0.92 * FreinAR);
        const double moteur = Couple(Rpm) * Charge * (arriere ? 0.55 : 1.0);
        const double retenue = embrayage * (17.0 + 0.009 * Rpm) * (1.0 - Pedale);
        // Inerties tournantes ramenées à la roue (jantes, transmission et moteur).
        const double vitesseArbre = ratio * Reduction / Rayon;
        const double inertie = 4.0 * 1.55 / (Rayon * Rayon) + 0.17 * vitesseArbre * vitesseArbre;
        const double chaine = vitesseArbre * 0.913 * Masse / (Masse + inertie);
        const double forceMotrice = sens * chaine * moteur;
        const double resistance = 0.012 * poids + 0.392 * Vitesse * Vitesse + retenue * chaine;
        const double mu = 1.045 - humide * (0.305 + 0.113 * Rampe(vitesseAbs / 41.0));

        // Transfert longitudinal de charge et sensibilité à la charge latérale.
        const double partAvant = std::clamp(0.5 - HauteurCG * AccelX / (2.0 * DemiBase * G * cosPente), 0.24, 0.76);
        const double decharge = Limite(2.0 * HauteurCG * AccelY / (G * Voie), 0.95);
        const double appui = poids * mu * (1.0 - 0.085 * decharge * decharge);
        const double limiteAvant = appui * partAvant;
        const double limiteArriere = appui - limiteAvant;

        // ABS par essieu. La pression de freinage ne doit jamais provoquer
        // un changement de signe de vitesse sur la dernière fraction de pas.
        const double libre = Vitesse * Masse / Pas + forceMotrice - penteForce + Masse * Lacet * Lateral;
        const double retenuePente = 0.48 * Rampe((Vitesse * sens - (arriere ? 13.3 : 70.0)) / 1.2);
        const double freinage = Limite(libre, (std::max)(Pression * 1.18, retenuePente) * poids + resistance);
        const double tractionAV = std::clamp(partAvant * 0.82 + 0.059, 0.28, 0.57);
        const double freinAV = std::clamp(partAvant + 0.019, 0.43, 0.76);
        const double demandeAV = forceMotrice * tractionAV - freinage * freinAV;
        const double freinMain = Limite(libre - freinage, FreinAR * 0.87 * limiteArriere);
        const double demandeAR = forceMotrice * (1.0 - tractionAV) - freinage * (1.0 - freinAV) - freinMain;
        const double transversalAV = Lateral + DemiBase * Lacet;
        const FPneu avant = Essieu(Vitesse * c + transversalAV * s, transversalAV * c - Vitesse * s,
                                    demandeAV, limiteAvant, 107000.0 * (0.28 + 1.44 * partAvant), 0.0);
        const FPneu arr = Essieu(Vitesse, Lateral - DemiBase * Lacet,
                                  demandeAR, limiteArriere, 135000.0 * (1.72 - 1.44 * partAvant), FreinAR);
        const double forceX = avant.Fx * c - avant.Fy * s + arr.Fx;
        const double forceYAvant = avant.Fx * s + avant.Fy * c;
        const double forceY = forceYAvant + arr.Fy;
        const double ax = (forceX - penteForce) / Masse;
        const double ay = forceY / Masse;
        AccelX = Suivre(AccelX, forceX / Masse, 0.085);
        AccelY = Suivre(AccelY, ay, 0.082);

        // Correction du survirage quand le conducteur lâche le frein à main.
        const double lacetCible = Limite(Vitesse * std::tan(Angle) / (2.0 * DemiBase + 0.0017 * Vitesse * Vitesse),
                                         mu * G / (std::max)(vitesseAbs, 1.0));
        const double erreur = Lacet - lacetCible;
        const double excessif = Lacet * erreur > 0.0 ? erreur * Rampe((std::abs(erreur) - 0.038) / 0.15) : 0.0;
        const double deriveAR = (Lateral - DemiBase * Lacet) / std::hypot(Vitesse, 1.8);
        const double excesAR = deriveAR - Limite(deriveAR, 0.057 * mu);
        const double assistance = Rampe(vitesseAbs / 4.0) * (1.0 - FreinAR);
        const double stabilisation = assistance * Limite(excessif * 5.8 - std::copysign(15.0, Vitesse) * excesAR, 2.55);
        const double accelLacet = DemiBase * (forceYAvant - arr.Fy) / InertieZ - stabilisation;

        // Rotation exacte des vitesses dans le repère mobile à chaque pas.
        const double nouveauLacet = Lacet + accelLacet * Pas;
        double deltaCap = 0.5 * (Lacet + nouveauLacet) * Pas;
        const double u = Vitesse + ax * Pas;
        const double v = Lateral + ay * Pas;
        const double cd = std::cos(deltaCap);
        const double sd = std::sin(deltaCap);
        const double avantPas = Vitesse;
        const double droitePas = Lateral;
        Vitesse = u * cd + v * sd;
        Lateral = v * cd - u * sd;
        Lacet = nouveauLacet;
        // Auto Hold et aide au démarrage en côte. Le frein se libère lorsque
        // le moteur peut vaincre la pente dans le sens réellement demandé.
        const bool presqueNul = vitesseTotale < 0.052 && std::abs(Lacet) < 0.05;
        const bool demandeArret = main || commandeFrein > 0.065;
        const bool pret = commandeGaz > 0.01 && !main && (forceMotrice - penteForce) * sens > poids * 0.012;
        MaintienArret = presqueNul && (demandeArret || (MaintienArret && !pret));
        const bool reposSurPlat = std::abs(std::tan(pente)) <= 0.012 && commandeGaz < 0.01;
        if (MaintienArret || (presqueNul && reposSurPlat))
        {
            Vitesse = Lateral = Lacet = deltaCap = 0.0;
        }
        const double capMilieu = Cap + deltaCap * 0.5;
        const double dx = (avantPas + Vitesse) * 0.5 * Pas;
        const double dy = (droitePas + Lateral) * 0.5 * Pas;
        X += dx * std::cos(capMilieu) - dy * std::sin(capMilieu);
        Y += dx * std::sin(capMilieu) + dy * std::cos(capMilieu);
        Cap += deltaCap;
        Roue += dx / Rayon;

        // Signes de caisse. Un virage à droite comprime les suspensions gauches.
        Suspension(Roulis, VitesseRoulis, Limite(-0.078 * AccelY / G, 0.106), 10.7, 0.66);
        Suspension(Tangage, VitesseTangage, Limite(0.053 * AccelX / G, 0.079), 12.5, 0.69);
        const double derive = (std::max)(avant.Derive * 0.82, arr.Derive);
        const double glissement = Rampe(vitesseTotale / 4.0) * (std::max)(FreinAR, Rampe((derive - 0.066) / 0.173));
        Glisse = Suivre(Glisse, glissement, glissement > Glisse ? 0.052 : 0.17);
    }
}

void FConduite::Choc(double nx, double ny, double restitution)
{
    using namespace Berline;
    const double longueur = std::hypot(nx, ny);
    if (!std::isfinite(longueur) || longueur < 1.e-8)
    {
        return;
    }
    // Projeter la normale dans les axes de la voiture.
    const double xLocal = (nx * std::cos(Cap) + ny * std::sin(Cap)) / longueur;
    const double yLocal = (ny * std::cos(Cap) - nx * std::sin(Cap)) / longueur;
    const double fermeture = -(Vitesse * xLocal + Lateral * yLocal);
    if (fermeture <= 0.0)
    {
        return;
    }
    const double impulsion = fermeture * (1.0 + Commande(restitution, 0.0, 1.0));
    const double friction = Limite(-Vitesse * yLocal + Lateral * xLocal, 0.16 * impulsion);
    Vitesse += impulsion * xLocal + friction * yLocal;
    Lateral += impulsion * yLocal - friction * xLocal;
    Lacet *= 1.0 / (1.0 + fermeture * 0.24);
    VitesseTangage += Limite(impulsion * xLocal * 0.099, 0.98);
    VitesseRoulis -= Limite(impulsion * yLocal * 0.129, 1.15);
    Glisse = (std::max)(Glisse, Rampe(fermeture / 5.5));
}
}
