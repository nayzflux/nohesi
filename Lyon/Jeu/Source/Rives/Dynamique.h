#pragma once

namespace Lyon
{
// Repère du jeu, SI. X est, Y sud. Origine du véhicule à mi-empattement.
// Les angles sont en radians. +Cap et +Angle tournent à droite.
// Pour une réinitialisation complète, affecter FConduite{} puis X, Y, Cap.
struct FConduite
{
    double X = 0.0, Y = 0.0, Cap = 0.0;
    double Vitesse = 0.0, Lateral = 0.0, Lacet = 0.0; // avant, droite (m/s), rotation (rad/s)
    double Angle = 0.0, Roue = 0.0;                  // braquage, angle de roue cumulé vers l'avant
    double Rpm = 810.0, Roulis = 0.0, Tangage = 0.0; // tr/min, côté droit bas, nez haut
    double Charge = 0.0, Glisse = 0.0;               // moteur et dérive, de 0 à 1
    int Rapport = 1;                                  // -1 pour R, 1..8 pour D

    // 0 = souple, 1 = équilibrée, 2 = vive. Appliqué à la crémaillère, sans changer l’adhérence.
    int DirectionProfil = 1;
    double ZoneMorte = 0.085;
    // dt en secondes. Gaz et frein de 0 à 1, direction de -1 à 1 (+ droite).
    // Frein maintenu à l'arrêt pour reculer, gaz pour revenir en marche avant.
    // Pente longitudinale en radians (+ montée). Humide de 0 (sec) à 1 (mouillé).
    void Avancer(double dt, double gaz, double frein, double direction,
                 bool main, double pente, double humide, bool analogique = false);

    // Normale du décor vers la voiture dans le repère du jeu. Position gérée par l'appelant.
    void Choc(double nx, double ny, double restitution = 0.08);

private:
    double Pedale = 0.0, Pression = 0.0, FreinAR = 0.0;
    double AttenteR = 0.0, Verrou = 0.0, Passage = 0.0;
    double AccelX = 0.0, AccelY = 0.0;
    double VitesseRoulis = 0.0, VitesseTangage = 0.0;
    double Temps = 0.0;
    bool MaintienArret = true;
};
}
