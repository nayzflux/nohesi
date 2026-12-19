"""Créer le graphe PCG_Bas dans l'éditeur Python UE 5.9, après les quatre maillages."""
import os
import unreal as u

DEST='/Game/Rives/Botanique'
NOM='PCG_Bas'
ID=DEST+'/'+NOM
TAG='Rives_Prairie'
VERSION='1'
A=u.EditorAssetLibrary
def creer():
    modeles=[]
    for nom in ['herbe1','herbe2','fleurs','arbuste']:
        nom=DEST+'/SM_'+nom
        if not A.does_asset_exist(nom):raise RuntimeError('Maillage botanique absent '+nom)
        m=A.load_asset(nom)
        if not isinstance(m,u.StaticMesh):raise RuntimeError('UStaticMesh attendu '+nom)
        modeles.append(m)
    if A.does_asset_exist(ID):
        g=A.load_asset(ID)
        if not isinstance(g,u.PCGGraph) or A.get_metadata_tag(g,TAG)!=VERSION:
            raise RuntimeError('Asset existant sans marqueur de fabrication Rives, aucune modification '+ID)
        if os.environ.get('LYON_PCG_REFAIRE')!='1':
            u.log('LYON_PCG_EX  '+ID+' • utiliser LYON_PCG_REFAIRE=1 pour reconstruire le graphe de production')
            return
    else:
        g=u.AssetToolsHelpers.get_asset_tools().create_asset(NOM,DEST,u.PCGGraph,u.PCGGraphFactory())
    if not g:raise RuntimeError('Création de graphe impossible '+ID)
    if not u.RivesPrairiesLibrary.construire_prairie(g,modeles):
        raise RuntimeError('Graphe incomplet, enregistrement annulé')
    A.set_metadata_tag(g,TAG,VERSION)
    if not A.save_loaded_asset(g,only_if_is_dirty=False):raise RuntimeError('Sauvegarde impossible '+ID)
    u.log('LYON_PCG_OK '+ID+' • 7 noeuds, grilles 32+64 m, quatre émetteurs ISM')
creer()