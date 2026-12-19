"""Construction reproductible du réseau lyonnais avec les données locales, ou acquisition explicite."""
import argparse,gc,json,os,time,unittest
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[key]='1'

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch',action='store_true',help='Autoriser les requêtes des seules données manquantes')
    parser.add_argument('--sans-pilote',action='store_true',help='Omettre les quatre rasters du corridor de Bellecour')
    parser.add_argument('--relecture',action='store_true',help='Reconstruire séparément, comparer au réseau déjà publié')
    parser.add_argument('--integral',action='store_true',help='Relire toutes les empreintes des archives y compris le MNT')
    args=parser.parse_args()
    import collecte
    if args.relecture and args.fetch:parser.error('La relecture est hors ligne')
    public=collecte.C
    if args.relecture:collecte.C=public/('relecture-autonome' if args.sans_pilote else 'relecture')
    C,D=collecte.C,collecte.D
    C.mkdir(parents=True,exist_ok=True)
    import appuis,bordures,chaussees,couverture,deniveles,echantillons,exporter,franchissements,geometrie
    import liaisons,manoeuvres,navigation,priorites,profils,rapprocher,relief,reperes,sources,tests_reseau,verifier
    started=time.monotonic()
    def volume():
        return sum(f.stat().st_size for tree in (D,public) for f in tree.rglob('*') if f.is_file())
    def stage(label,func,*params):
        if volume()>=8_000_000_000:raise RuntimeError('Lot réseau de 8 Go atteint')
        print('\n##',label,flush=True)
        func(*params)
        gc.collect()
    stage('Catalogue et licences',sources.verifier,args.fetch)
    if args.fetch:
        stage('Inventaire WFS',collecte.WFS(True).prepare)
        stage('Chaussées et trottoirs',chaussees.tables,True)
        stage('MNT Grand Lyon',relief.fetch)
        stage('Points cotés et limites de voirie',reperes.reperes,True)
    if not (D/'index.json').exists():raise FileNotFoundError('Archives absentes. Utiliser --fetch pour le premier approvisionnement.')
    stage('Axes dans la Métropole',geometrie.preparation)
    stage('Recherche des raccords',liaisons.calcul)
    stage('Axes consolidés',geometrie.preparation,True)
    stage('MNT 50 cm',echantillons.samples)
    stage('Couverture hors MNT',bordures.bordures,args.fetch)
    stage('Attribution des sections PVO',rapprocher.rapprochement)
    local=all((profils.PILOTE/(n+'.tif')).is_file() for n in ('sol','sol_naturel','qualite','tremies'))
    if not local:print('Rasters du pilote absents. Utilisation des données nationales et métropolitaines.',flush=True)
    stage('Raccordement des profils',profils.construire,local and not args.sans_pilote)
    stage('Observations PCRS',appuis.construire)
    stage('Séparation des niveaux',franchissements.ajuster)
    stage('Export des routes',exporter.exporter)
    stage('Contrôle indépendant des croisements',deniveles.verifier)
    stage('Non-communications',manoeuvres.interdictions,args.fetch)
    stage('Index de navigation',navigation.indexer)
    stage('Contrôles communaux',couverture.couverture)
    stage('Priorités de contrôle',priorites.priorites)
    stage('Vérification des sources',verifier.verifier,args.integral)
    tests=unittest.defaultTestLoader.loadTestsFromModule(tests_reseau)
    if not unittest.TextTestRunner(verbosity=2).run(tests).wasSuccessful():raise RuntimeError('Échec des tests')
    result=dict(sha256=navigation.digest(),pilot=local and not args.sans_pilote,elapsed_s=round(time.monotonic()-started,1),bytes=volume())
    if args.relecture and not args.sans_pilote:
        expected=json.loads((public/'statistiques.json').read_bytes())['sha256']
        result.update(reference_sha256=expected,identical=expected==result['sha256'])
    collecte.save(C/'construction.json',result)
    print(result,flush=True)
    if not result.get('identical',True):raise RuntimeError('La relecture diffère du réseau publié. Contrôler les entrées et les versions.')
if __name__=='__main__':main()
