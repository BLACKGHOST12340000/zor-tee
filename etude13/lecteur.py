"""Parse the visible cards, not the generator's internal representation."""
import re
def literal(s):
    v=re.fullmatch(r'([KLRST]1?) (ouvert|fermé|open|closed|مفتوح|مغلق)',s.strip())
    if not v:raise ValueError('état illisible '+s)
    return ('+' if v[2] in {'open','مفتوح','ouvert'} else '-')+v[1]
def read(text):
    cards,query=text.split(' ? ')
    entries=cards.split(' | ')
    if len(entries)!=6:raise ValueError('six fiches attendues')
    items=[]
    for part in entries:
        x=part.split(' → ')
        if len(x)>2:raise ValueError('règle illisible')
        items.append([[literal(p) for p in x[0].split(' & ')] if len(x)>1 else [],literal(x[-1])])
    terms=re.split(' (and|or|et|ou|و|أو) ',query)
    if len(terms) not in (1,5):raise ValueError('question illisible')
    joins=[int(j in {'or','ou','أو'}) for j in terms[1::2]]
    if joins and joins[0]==joins[1]:raise ValueError('deux opérateurs distincts requis')
    return dict(cards=items,targets=list(map(literal,terms[::2])),first=joins[0] if joins else 0)
def both(text):
    left,delta=text.split('  // ')
    letter,card=delta.split(' devient ')
    cards,q=left.split(' ? ')
    fields=cards.split(' | ')
    fields['ABCDEF'.index(letter)]=card
    return read(left),read(' | '.join(fields)+' ? '+q)
