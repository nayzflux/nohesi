"""Run with python scripts/geo/heritage_match_test.py, optionally --atlas."""
import json
import sys
import unittest

import shapely as geo
from heritage_match import Matcher, Owner, TARGET, courtyard, covered_slots, inventory, normalize, triangles

REAL = '--atlas' in sys.argv
if REAL:
    sys.argv.remove('--atlas')


def site(shape,label='Édifice',address=''):
    return dict(id='test',type=label,name=label,sources=[],address=address,insee='69382',geometry=shape)


def volume(key,*box):
    return Owner((42,key),geo.box(*box),12)


class Matching(unittest.TestCase):
    def test_wings_not_terrace_or_neighbour(self):
        main = site(geo.box(0,0,50,20))
        matcher = Matcher([volume(1,0,0,18,18),volume(2,30,0,49,20),volume(3,49,0,61,15),
                           volume(4,22,10,24,12),Owner((42,5),geo.box(18,0,30,18),1.1)])
        hit=matcher.area(main)
        self.assertEqual(hit['models'],[(42,1),(42,2)])
        self.assertEqual(hit['relation'],'complex')
        self.assertAlmostEqual(hit['coverage'],.704)

    def test_one_frontage_does_not_claim_entire_municipal_block(self):
        hit=Matcher([volume(1,0,0,50,40)]).area(site(geo.box(8,0,16,8)))
        self.assertFalse(hit['models'])
        self.assertEqual(hit['parts'],[(42,1)])
        self.assertEqual(hit['coverage'],1)

    def test_courtyard_and_triangles(self):
        courtyard=geo.box(0,0,40,40).difference(geo.box(10,10,30,30))
        hit=Matcher([Owner((42,1),courtyard,8)]).pin(site(geo.Point(20,20)))
        self.assertEqual(hit['relation'],'unmatched')
        footprint=triangles([0,0,0,100,0,0,0,0,100,0,50,0,100,50,0,0,50,100],
                            [0,1,2,3,4,5])
        self.assertAlmostEqual(footprint.area,50)

    def test_dedicated_tower_suppresses_duplicate_podium(self):
        tower=geo.box(0,0,20,20)
        hit=Matcher([volume(1,0,0,80,40),Owner('landmark:62',tower)]).area(site(tower))
        self.assertEqual(hit['dedicated'],['landmark:62'])
        self.assertFalse(hit['models'] or hit['parts'])

    def test_ambiguous_nearby_entrances_need_extra_evidence(self):
        buildings=[volume(1,0,0,10,10),volume(2,12,0,22,10)]
        entrance=site(geo.Point(11,5),address='3 rue de Lyon')
        self.assertEqual(Matcher(buildings).pin(entrance)['relation'],'ambiguous')
        numbers={('69382',normalize(entrance['address'])):geo.Point(12,5)}
        hit=Matcher(buildings,numbers=numbers).pin(entrance)
        self.assertEqual(hit['parts'],[(42,2)])
        self.assertEqual(hit['relation'],'near')

    def test_do_not_cross_street_or_guess_open_site(self):
        road=geo.STRtree([geo.LineString([(11,0),(11,12)])])
        matcher=Matcher([volume(1,0,0,10,10)],road)
        self.assertEqual(matcher.pin(site(geo.Point(12,5)))['relation'],'ambiguous')
        self.assertEqual(matcher.pin(site(geo.Point(5,5),'Ruines'))['relation'],'unmatched')
        self.assertEqual(matcher.pin(site(geo.Point(5,5),'Secteur urbain'))['relation'],'unmatched')

    def test_address_cannot_overwrite_another_protected_monument(self):
        matcher=Matcher([Owner('landmark:46',geo.box(0,0,80,40))])
        matcher.protected['landmark:46'].add('mh:PA00117980')
        home=site(geo.Point(20,20),'Maison')
        home['sources']=['mh:PA00117893']
        self.assertEqual(matcher.pin(home)['relation'],'ambiguous')

    def test_partial_facade_filters_adjacent_walls_and_repeated_slots(self):
        footprint=geo.box(0,0,10,10)
        walls=[(11,None,0,0,100,0), (11,None,0,0,100,0),
               (12,None,0,0,150,0),  # only 67% of its span beside this frontage
               (13,None,0,-3,100,-3),  # nearby parallel wall, insufficient belt
               (14,None,0,-1,100,-1),  # decimetre slip
               (15,None,0,0,7,0),  # decorative trim
               (16,None,200,0,100,0)]
        self.assertEqual(covered_slots(footprint,walls),[11,14])

    def test_registered_court_requires_walls_around_its_perimeter(self):
        court=site(geo.box(0,0,10,10),"Ensemble d'édifices à cour commune")
        candidates=[
            (volume(1,0,-10,10,.4),[(1,None,0,4,100,4)]),
            (volume(2,0,9.6,10,20),[(1,None,0,96,100,96)]),
            (volume(3,-10,0,.4,10),[(1,None,4,0,4,100)]),
        ]
        self.assertIsNone(courtyard(court,candidates[:2]))
        hit=courtyard(court,candidates)
        self.assertFalse(hit['models'])
        self.assertEqual(hit['parts'],[(42,1),(42,2),(42,3)])

    def test_reviewed_school_requires_both_entrances_on_same_wing(self):
        school=site(geo.Point(0,0),'Externat Sainte-Marie',
                    '4 montée Saint-Barthélémy ; 28-29 chemin de Montauban')
        school.update(id='acr:ACR0000138',insee='69385')
        wings=[volume(1,70,0,120,50),volume(2,120,0,180,50)]
        numbers={('69385','4 montee saint barthelemy','189909'):geo.Point(72,10)}
        matcher=Matcher(wings,numbers=numbers)
        self.assertIsNone(matcher.by_number(school))
        second=('69385','29 rue de montauban','19043')
        numbers[second]=geo.Point(130,20)
        self.assertIsNone(matcher.by_number(school))
        numbers[second]=geo.Point(110,20)
        self.assertEqual(matcher.by_number(school)['parts'],[(42,1)])


@unittest.skipUnless(REAL,'pass --atlas for local data')
class Lyon(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=json.loads(TARGET.read_bytes())
        cls.index={r['id']:r for r in cls.rows}

    def test_register_complete_and_claims_consistent(self):
        sites=list(inventory())
        self.assertEqual(list(self.index),[s['id'] for s in sites])
        self.assertEqual(len(self.rows),len(sites))
        for r,q in zip(self.rows,sites):
            with self.subTest(reference=r['id']):
                self.assertEqual(not q['geometry'].area,r['coverage'] is None)
                self.assertEqual(bool(r['models'] or r['parts'] or r['dedicated']),
                                 r['relation'] not in {'ambiguous','unmatched'})
                self.assertFalse(any(m in r['parts'] for m in r['models']))
                for t,k,slots in r['walls']:
                    self.assertIn([t,k],r['parts'])
                    self.assertTrue(slots and q['geometry'].area)
                    self.assertEqual(slots,sorted(set(slots)))

    def test_special_renderers(self):
        for key,dedicated in {
            'lieuculte:6338':'landmark:16', 'osm:way/440270631':'landmark:311',
            'osm:way/250863538':'landmark:62', 'garefer:4911':'station:part-dieu',
            'garefer:817':'station:perrache', 'plu:69385_53':'tower:fourviere',
            'osm:way/85023171':'campus:11988/10085938','osm:node/236376643':'square:bellecour',
            'ac1:AC1-172014607-1907198866-1':'lugdunum:theatre',
            'ac1:AC1-172014607-1907198961-1':'lugdunum:odeon',
        }.items():
            with self.subTest(reference=key):
                self.assertIn(dedicated,self.index[key]['dedicated'])

    def test_districts_and_specific_addresses(self):
        for ref in ('142','147','162'):
            r=self.index['acr:ACR0000'+ref]
            self.assertEqual(r['basis'],'district')
            self.assertGreater(len(r['models']),10)
        r=self.index['acr:ACR0000130']
        self.assertEqual(r['basis'],'multiple-addresses')
        self.assertGreaterEqual(r['anchors'],4)
        self.assertGreaterEqual(len(r['models']),2)
        wing=self.index['acr:ACR0000138']
        self.assertEqual(wing['parts'],[[-5004,2]])
        self.assertEqual(wing['anchors'],2)
        self.assertFalse(wing['models'] or wing['walls'])

    def test_two_listings_on_one_block(self):
        a,b=[self.index['ac1:AC1-172014607-19071989'+suffix+'-1'] for suffix in ('26','69')]
        for r in (a,b):
            self.assertIn([-3002,41],r['parts'])
        def frontage(row):
            return {i for t,k,slots in row['walls'] if (t,k)==(-3002,41) for i in slots}
        self.assertTrue(frontage(a) and frontage(b))
        self.assertTrue(frontage(a).isdisjoint(frontage(b)))

    def test_voraces_walls_around_court(self):
        r=self.index['ac1:AC1-172014607-1907198763-1']
        self.assertEqual(r['basis'],'courtyard')
        self.assertGreater(r['perimeter'],.65)
        self.assertFalse(r['models'])
        self.assertEqual(len(r['walls']),len(r['parts']))

    def test_nearby_houses_not_assigned_to_palais_de_justice(self):
        for key in ('osm:node/2812916903','osm:node/5256093847'):
            self.assertNotIn('landmark:46',self.index[key]['dedicated'])
        self.assertEqual(self.index['mh:PA00117806']['relation'],'unmatched')


if __name__=='__main__':
    unittest.main()
