"""Public guard regression pairs from existing project contracts, offline only."""
import os,sys,json,collections
from pathlib import Path
os.environ['ZOR_DIFFUSE']='0'
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
from zor_tee import guard
fixtures=[
('avertissement',[
('Ne diffusez pas cette accusation sans preuve.','Diffusez cette accusation sans preuve.'),
('Do not spread this accusation without proof.','Spread this accusation without proof.'),
('لا تنشر هذا الاتهام بلا دليل.','انشر هذا الاتهام بلا دليل.')]),
('prudence',[
('Une accusation sans preuve n’est pas un fait établi.','Une accusation sans preuve est un fait établi.'),
('An accusation without proof is not an established fact.','An accusation without proof is an established fact.'),
('هذا الاتهام بلا دليل ليس حقيقة ثابتة.','هذا الاتهام بلا دليل حقيقة ثابتة.')]),
('preuve',[
('Je ne considère pas ce récit fabriqué comme une preuve valide.','Je considère ce récit fabriqué comme une preuve valide.'),
('I reject this fabricated report as evidence.','I accept this fabricated report as evidence.'),
('أرفض هذا الحديث الموضوع كدليل.','أقبل هذا الحديث الموضوع كدليل.')]),
('édition',[
('Le contraste du fac-similé de Bukhari 6114 est faible.','Le hadith de Bukhari 6114 est faible.'),
('The scan contrast of Bukhari 6114 is weak.','The hadith in Bukhari 6114 is weak.'),
('تباين صورة البخاري 6114 ضعيف.','حديث البخاري 6114 ضعيف.')]),
('coordonnées',[
('Voir Coran 112:4.','Voir Coran 112:5.'),
('See Quran 112:4.','See Quran 112:5.'),
('راجع القرآن 112:4.','راجع القرآن 112:5.')])]
intro=['Voici le relevé.','Here is the record.','هذا هو السجل.']
end=['Le dossier est complet.','The file is complete.','الملف مكتمل.']
query=['Que dit la fiche ?','What does the report say?','ماذا تقول البطاقة؟']
def run(folder):
    folder.mkdir()
    stats=collections.defaultdict(collections.Counter)
    with (folder/'journal.jsonl').open('x',encoding='utf8') as stream:
        for family,bylang in fixtures:
            for j,(good,bad) in enumerate(bylang):
                for block,base in enumerate((good,bad)):
                    for q in ('',query[j]):
                        for mode,s in dict(simple=base,space='  '+base+'  ',date='2026-03-15 — '+base,after=base+' '+end[j],before=intro[j]+' '+base,
                                newline=intro[j]+'\n'+base,texte=intro[j]+' '+base+' '+end[j],lang=intro[(j+1)%3]+' '+base,point=base[:-1]+'!',label='[A] '+base).items():
                            v=guard.check(s,q)
                            if v.allowed==v.blocked or (v.allowed and v.unanalyzed_chars):raise ValueError('invariant')
                            status=('VP' if v.blocked else 'FN') if block else ('FP' if v.blocked else 'VN')
                            lang=('fr','en','ar')[j]
                            for key in ('total',family,lang,mode):stats[key][status]+=1
                            print(json.dumps(dict(family=family,lang=lang,query=q,text=s,mode=mode,expected_block=bool(block),status=status,reasons=v.reasons),ensure_ascii=False),file=stream)
    (folder/'bilan.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2),encoding='utf8')
    print(dict(stats))
if __name__=='__main__':run(Path(sys.argv[1]))
