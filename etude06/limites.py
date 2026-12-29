import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import ancrage as a
from preuves import resolve
K=('Argo','2024-02-29',0)
root='Argo | 2024-02-29 | '
claim=root+'exactement 17 livres'
db={'D1':claim}
class Edges(unittest.TestCase):
    def test_calendar(self):
        for d in ['2023-02-29','2024-13-01','2024-04-31']:
            self.assertIsNone(a.parse(claim.replace(K[1],d),'fr'))
        self.assertEqual(a.parse(claim,'fr').key,K)
    def test_boundaries(self):
        for s in ('moins de 0','exactement -1','exactement 1.5','environ 17'):
            self.assertIsNone(a.parse(root+s+' livres','fr'))
        self.assertEqual(a.parse(root+'au plus 0 livres','fr').hi,0)
    def test_language(self):
        self.assertIsNone(a.parse(claim,'en'))
        self.assertIsNone(a.parse(claim,'ar'))
        self.assertEqual(a.parse(root+'بالضبط ١٧ كتب','ar').lo,17)
    def test_partial(self):
        for extra in (' plus une carte','\nNon vérifié','\n'+claim+' [D1].'):
            self.assertEqual(a.evaluate(db,claim+' [D1].'+extra,'fr',[K]),a.UNK)
    def test_scope(self):
        self.assertEqual(a.evaluate(db,claim+' [D1].','fr',[]),a.UNK)
        self.assertEqual(a.evaluate(db,claim+' [D1].','fr',[K,K]),a.UNK)
    def test_unrelated(self):
        db2=dict(db,D2=claim.replace('17','12').replace('Argo','Tara'))
        self.assertEqual(a.evaluate(db2,claim+' [D1].','fr',[K]),a.YES)
        self.assertEqual(resolve(db2,['D1','D2'],claim,'fr'),a.UNK)
    def test_conflict(self):
        db2=dict(db,D2=claim.replace('17','12'))
        for refs in [('D1',),('D2',),('D1','D2')]:
            self.assertEqual(resolve(db2,refs,claim,'fr'),a.UNK)
    def test_malformed(self):
        self.assertEqual(a.evaluate(dict(db,D2='illisible'),claim+' [D1].','fr',[K]),a.UNK)
    def test_weak_claim(self):
        # A true but less informative bound does not establish answer usefulness.
        self.assertEqual(a.classify(claim,root+'au moins 0 livres','fr'),a.YES)
    def test_missing(self):
        self.assertEqual(a.evaluate(db,claim+' [D8].','fr',[K]),a.UNK)
if __name__=='__main__':unittest.main()
