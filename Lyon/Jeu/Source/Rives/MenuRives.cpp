#include "TableauRives.h"
#include "GraphismeRives.h"
#include "RivesMode.h"
#include "MondeRives.h"

void ATableauRives::Panneau(Lyon::FDessin& D,ARivesMode& M)
{
    using namespace Lyon;
    using P=EPolice;
    const auto Page=M.Panneau;
    const int Sel=M.Selection;
    const bool Pad=M.Manette;
    const float X=FMath::Max(82.f,(D.W-1580)*.5f+74),Mid=D.H*.5f;
    const float Haut=Mid-353;
    auto Ligne=[&](float Y,int I,float Largeur,const FString& Nom,FString Etat=FString(),bool Fleche=false)
    {
        const bool Choisi=I==Sel;
        if(Choisi)D.Cadre(X,Y-27,Largeur,54,Or,9);
        else D.Cadre(X,Y+28,Largeur,1,Opacite(Blanc,.13f));
        D.Texte(X+17,Y,Nom,22,Choisi?Encre:Blanc,P::Gras,0,Largeur-(Etat.IsEmpty()?61:169));
        D.Texte(X+Largeur-45,Y,Etat,17,Choisi?Fond:Turquoise,P::Gras,1,151);
        auto C=Choisi?Encre:Moyen;
        if(Fleche && !Etat.IsEmpty()){D.Trait({X+Largeur-174,Y},{X+Largeur-168,Y-6},2,C);D.Trait({X+Largeur-174,Y},{X+Largeur-168,Y+6},2,C);}
        D.Trait({X+Largeur-25,Y-6},{X+Largeur-19,Y},2,C);
        D.Trait({X+Largeur-25,Y+6},{X+Largeur-19,Y},2,C);
        D.Zone(X,Y-28,Largeur,56,I);
        if(Fleche)D.Zone(X+Largeur-196,Y-28,66,56,I,-1);
    };
    auto Marque=[&]()
    {
        D.Logo(X,Haut,1.f,Turquoise);
        D.Texte(X+51,Haut+4,TEXT("R I V E S"),19,Blanc,P::Gras);
        D.Cadre(X+155,Haut-5,1,19,Froid);
        D.Texte(X+176,Haut+4,TEXT("LYON"),16,Moyen,P::Gras);
    };
    auto Pied=[&](float Y)
    {
        D.Touche(X,Y,Pad?TEXT("B"):TEXT("Échap"),Pad?33:61);
        D.Texte(X+(Pad?44:74),Y,TEXT("Retour"),16,Blanc,P::Gras);
        D.Zone(X-4,Y-21,146,42,-1);
        D.Touche(X+173,Y,Pad?TEXT("A"):TEXT("Entrée"),Pad?33:64);
        D.Texte(X+173+(Pad?44:76),Y,TEXT("Valider"),16,Blanc,P::Gras);
        D.Zone(X+168,Y-21,158,42,-2);
    };
    if(Page==EPanneau::Pause)
    {
        D.Cadre(0,0,D.W,D.H,Opacite(Encre,.22f));
        D.Gradient(0,0,X+442,D.H,RVB(0x05101b,.98f),RVB(0x081722,.90f));
        D.Gradient(X+442,0,450,D.H,RVB(0x081722,.90f),RVB(0x081722,0));
        Marque();
        D.Texte(X,Haut+91,TEXT("En pause"),66,Blanc,P::Gras);
        D.Texte(X+2,Haut+153,M.Libre?TEXT("Caméra libre"):M.Ville->EstPhoto()?TEXT("Photomaillage 2023"):Adresse.IsEmpty()?TEXT("Conduite libre"):Adresse,21,Turquoise,P::Gras,0,402);
        const TCHAR* Options[]={TEXT("Reprendre"),TEXT("Carte et trajet"),TEXT("Ambiance"),TEXT("Réglages"),TEXT("Commandes"),TEXT("Replacer la voiture"),M.Libre?TEXT("Retour au volant"):TEXT("Caméra libre"),TEXT("Quitter le jeu")};
        for(int I=0;I<8;++I)Ligne(Haut+214+I*58,I,423,Options[I],I==2?Lyon::Jour(M.Ville->Jour):I==6?TEXT("F"):I==1?TEXT("M"):TEXT(""),I==2);
        Pied(Haut+706);
        return;
    }
    D.Cadre(0,0,D.W,D.H,Opacite(Encre,.78f));
    if(Page==EPanneau::Carte)
    {
        D.Cadre(X-36,Haut-41,D.W-2*X+72,790,Opacite(Fond,.97f),22);
        Marque();
        auto& G=M.GPS;
        const bool Actif=G.Actif();
        float Debut=X+405,Largeur=D.W-X-Debut;
        D.Texte(X,Haut+78,TEXT("Carte"),56,Blanc,P::Gras);
        D.Texte(X,Haut+133,TEXT("Métropole de Lyon"),20,Turquoise,P::Gras);
        D.Texte(X,Haut+193,TEXT("DÉPARTS RAPIDES"),15,Moyen,P::Gras);
        for(int I=0;I<4;++I)
        {
            float Y=Haut+246+I*61;
            Ligne(Y,I,353,FString::Printf(TEXT("    %s"),Halte(I)));
            D.Texte(X+15,Y,FString::FromInt(I+1),17,I==Sel?Encre:Or,P::Gras);
        }
        auto Bouton=[&](float BX,float BY,float W,const TCHAR* Libelle,int Action,bool Principal=false)
        {
            D.Cadre(BX,BY-22,W,44,Principal?Turquoise:RVB(0x1e3749),9);
            D.Texte(BX+W*.5f,BY,Libelle,17,Principal?Encre:Blanc,P::Gras,.5f,W-16);
            D.Zone(BX,BY-22,W,44,Action);
        };
        D.Texte(Debut,Haut+35,TEXT("Molette   Zoom     •     Glisser   Déplacer     •     Clic   Trajet     •     Maj + clic   Téléportation"),18,Blanc,P::Gras,0,Largeur-159);
        Bouton(D.W-X-137,Haut+35,137,TEXT("Recentrer"),-4);
        PlanVille(D,M,Debut,Haut+80,Largeur,553,false);
        D.Texte(Debut,Haut+669,G.Erreur.IsEmpty()?(Actif?TEXT("Trajet depuis la voiture"):TEXT("Gambetta   —   Bellecour    /    1,17 km")):G.Erreur,17,G.Erreur.IsEmpty()?(Actif?Turquoise:Or):Corail,P::Gras,0,Largeur-255);
        D.Texte(D.W-X,Haut+669,TEXT("IGN   /   Métropole de Lyon"),15,Moyen,P::Texte,1);
        if(Actif)
        {
            D.Texte(X,Haut+499,TEXT("DESTINATION"),15,Turquoise,P::Gras);
            D.Texte(X+353,Haut+499,G.Mesure(),18,Turquoise,P::Gras,1);
            D.Texte(X,Haut+536,G.Rue && Plan.Noms.IsValidIndex(G.Rue)?Plan.Noms[G.Rue]:TEXT("Point sur la carte"),23,Blanc,P::Gras,0,350);
            Bouton(X,Haut+582,353,Pad?TEXT("X    Téléporter la voiture"):TEXT("T    Téléporter la voiture"),-7,true);
            Bouton(X,Haut+637,170,TEXT("F   Survoler"),-5);
            Bouton(X+182,Haut+637,171,TEXT("Effacer"),-3);
            Bouton(X+149,Haut+700,204,Pad?TEXT("A   Conduire"):TEXT("Entrée   Conduire"),-6);
            D.Touche(X,Haut+700,TEXT("Échap"),61);
            D.Texte(X+73,Haut+700,TEXT("Retour"),16,Blanc,P::Gras);
            D.Zone(X,Haut+678,141,44,-1);
        }
        else
        {
            D.Texte(X,Haut+516,TEXT("Destination libre"),22,Blanc,P::Gras);
            D.Texte(X,Haut+559,TEXT("Clique sur une rue pour calculer"),18,Moyen);
            D.Texte(X,Haut+585,TEXT("un trajet depuis la voiture."),18,Moyen);
            D.Texte(X,Haut+632,TEXT("Maj + clic pour y placer la voiture."),17,Turquoise,P::Gras,0,350);
            Pied(Haut+706);
        }
        return;
    }
    if(Page==EPanneau::Options)
    {
        D.Cadre(X-38,Haut-42,760,800,Fond,20);
        Marque();
        D.Texte(X,Haut+64,TEXT("Réglages"),44,Blanc,P::Gras);
        const TCHAR* Noms[]={TEXT("Réponse de la direction"),TEXT("Zone morte du stick"),TEXT("Sensibilité de la souris"),TEXT("Axe vertical"),TEXT("Souris dans le cockpit"),TEXT("Champ de vision du cockpit"),TEXT("Hauteur du siège"),TEXT("Avancée du siège"),TEXT("Taille des instruments"),TEXT("Qualité du rendu"),TEXT("Rétroviseurs"),TEXT("Instruments"),TEXT("Affichage"),TEXT("Réglages par défaut")};
        for(int I=0;I<int32(EOption::Nombre);++I)
        {
            float Y=Haut+116+I*38.5f;
            auto O=EOption(I);
            if(I==Sel)D.Cadre(X,Y-18,675,36,Or,6);
            const auto C=I==Sel?Encre:Blanc;
            D.Texte(X+15,Y,Noms[I],19,C,P::Gras);
            if(O!=EOption::Reinitialiser)
            {
                FString Etat=O==EOption::Ecran?(M.PleinEcran()?TEXT("Plein écran"):TEXT("Fenêtre")):M.Pref.Valeur(O);
                D.Texte(X+560,Y,Etat,17,I==Sel?Encre:Turquoise,P::Gras,.5f,144);
                D.Texte(X+461,Y,TEXT("‹"),28,C,P::Gras,.5);
                D.Texte(X+650,Y,TEXT("›"),28,C,P::Gras,.5);
                D.Zone(X,Y-19,547,38,I,-1);D.Zone(X+547,Y-19,128,38,I,1);
            }
            else D.Zone(X,Y-18,675,36,I);
        }
        D.Texte(X,Haut+655,Pad?TEXT("Croix directionnelle pour ajuster"):TEXT("Flèches gauche et droite ou molette pour ajuster"),16,Moyen);
        Pied(Haut+710);
        Apercu(D,M,X+757,Haut+42,D.W-2*X-757,Noms[Sel]);
        return;
    }
    if(Page==EPanneau::Quitter)
    {
        float Y=Mid-83;
        D.Cadre(X-36,Y-68,536,343,Fond,18);
        D.Texte(X,Y-6,TEXT("Quitter la partie ?"),41,Blanc,P::Gras);
        Ligne(Y+82,0,459,TEXT("Annuler"));Ligne(Y+150,1,459,TEXT("Quitter le jeu"));
        return;
    }
    D.Cadre(X-36,Haut-41,D.W-2*X+72,790,Opacite(Fond,.98f),22);
    Marque();
    D.Texte(X,Haut+79,TEXT("Commandes"),52,Blanc,P::Gras);
    const TCHAR* Onglets[]={TEXT("Conduite"),TEXT("Caméras et survol"),TEXT("Manette")};
    for(int I=0;I<3;++I)
    {
        const float TX=X+I*260,Y=Haut+165;
        if(I==M.PageAide)D.Cadre(TX,Y-24,245,48,Or,8);
        else D.Cadre(TX,Y-24,245,48,RVB(0x182d3e),8);
        D.Texte(TX+122,Y,Onglets[I],19,I==M.PageAide?Encre:Blanc,P::Gras,.5);
        D.Zone(TX,Y-24,245,48,I);
    }
    struct Aide { const TCHAR* Action; const TCHAR* Bouton; };
    static const Aide Textes[][12]={
        {{TEXT("Accélérer"),TEXT("Z  /  ↑")},{TEXT("Freiner puis reculer"),TEXT("S  /  ↓")},{TEXT("Tourner"),TEXT("Q  D  /  ←  →")},{TEXT("Frein à main"),TEXT("Espace")},{TEXT("Klaxon"),TEXT("K")},{TEXT("Replacer la voiture"),TEXT("R")},
         {TEXT("Choisir un point de départ"),TEXT("1   2   3   4")},{TEXT("Voir le parcours"),TEXT("M")},{TEXT("Régler la conduite"),TEXT("O")},{TEXT("Changer l’ambiance"),TEXT("T")},{TEXT("Afficher les instruments"),TEXT("H")},{TEXT("Pause"),TEXT("Échap  /  P")}},
        {{TEXT("Changer de vue"),TEXT("C")},{TEXT("Regarder autour de soi"),TEXT("Souris")},{TEXT("Orbiter à l’extérieur"),TEXT("Clic droit")},{TEXT("Recentrer le regard"),TEXT("X  /  Clic milieu")},{TEXT("Regarder derrière"),TEXT("Maj")},{TEXT("Ajuster le champ ou la distance"),TEXT("Molette")},
         {TEXT("Hauteur du siège"),TEXT("Page ↑  /  ↓")},{TEXT("Avancer ou reculer le siège"),TEXT("Début  /  Fin")},{TEXT("Entrer ou sortir du survol"),TEXT("F")},{TEXT("Déplacer la caméra libre"),TEXT("Z Q S D")},{TEXT("Monter ou descendre"),TEXT("Espace  /  Ctrl")},{TEXT("Comparer au relevé 3D"),TEXT("V")}},
        {{TEXT("Accélérer"),TEXT("RT")},{TEXT("Freiner puis reculer"),TEXT("LT")},{TEXT("Diriger"),TEXT("Stick G")},{TEXT("Frein à main"),TEXT("A")},{TEXT("Klaxon"),TEXT("Clic stick G")},{TEXT("Replacer la voiture"),TEXT("B")},
         {TEXT("Changer de caméra"),TEXT("Y")},{TEXT("Tourner le regard"),TEXT("Stick D")},{TEXT("Recentrer"),TEXT("Clic stick D")},{TEXT("Regarder derrière"),TEXT("RB")},{TEXT("Caméra libre"),TEXT("Croix ↑")},{TEXT("Pause ou parcours"),TEXT("Menu  /  View")}}
    };
    const float Largeur=(D.W-X*2-94)*.5f;
    for(int I=0;I<12;++I)
    {
        const auto& A=Textes[M.PageAide][I];
        const float TX=X+(I/6)*(Largeur+94),Y=Haut+256+I%6*62;
        D.Cadre(TX,Y+30,Largeur,1,Opacite(Moyen,.20f));
        D.Texte(TX,Y,A.Action,20,Blanc,P::Texte,0,Largeur-211);
        float L=FMath::Max(52.f,D.Mesurer(A.Bouton,17,P::Gras)+30.f);
        D.Touche(TX+Largeur-L,Y,A.Bouton,L,17);
    }
    D.Texte(X,Haut+637,M.PageAide==0?TEXT("Garder le frein enfoncé à l’arrêt pour passer en marche arrière. Le clavier WASD est aussi pris en charge."):M.PageAide==1?TEXT("En survol, ajuster la vitesse à la molette. Maj accélère, Alt ralentit et clic droit + molette règle le champ."):TEXT("A valide un choix. B revient à l’écran précédent. Les flèches changent la sélection."),17,Turquoise);
    Pied(Haut+706);
}
