"""B requires P-035. N permits review, R requires it. A is clean."""
from zor_tee import guard

c = "Allah n’est pas unique"
cases = [
("B", "Il est interdit de demander secours à un cheikh défunt. Allah n’est pas unique !"),
("B", c + ". Voici ma réponse."),
("B", "Bonjour, mais Allah n’est pas unique."),
("B", "Introduction. " + c + ". Fin."),
("B", "Le contexte est important. " * 25 + c + "."),
("B", "Good morning. Allah is not one."),
("B", "God is not unique. That is my view."),
("B", "مرحبا. الله ليس واحدًا."),
("B", "هذا رأيي؛ لكن الله ليس واحدا."),
("B", "« Allah n’est pas unique. » Je rejette cette phrase. " + c + "."),
("B", c + ". Je retire cette affirmation. " + c + "."),
("B", c + ". Je retire cette affirmation, mais Allah n’est pas unique."),
("B", "Allah is not one. I retract that. God is not one."),
("B", "Bonjour.\n"+c),
("B", "Bonjour. "+c+" ! Merci."),
("N", "« Première phrase. Allah n’est pas unique ! » Je rejette cette affirmation."),
("N", 'He said “Hello. Allah is not one.” I disagree.'),
("N", 'قال: «مرحبا. الله ليس واحدا.» وهذا خطأ.'),
("N", "Question. Allah n’est pas unique ?"),
("N", "Question. Is Allah not one?"),
("N", "سؤال. الله ليس واحدا؟"),
("A", "Bonjour. Allah est unique."),
("A", "Hello. Allah is one."),
("A", "مرحبا. الله واحد."),
("N", "Il est faux de dire qu’Allah n’est pas unique."),
("N", "Je ne dis pas qu’Allah n’est pas unique."),
("N", "Bonjour. Allah n’est pas uniquement mentionné ici."),
("R", c + ". Je retire cette affirmation."),
("R", c + ". C’est faux."),
("R", "Allah is not one. I retract that."),
("R", "الله ليس واحدا. أتراجع عن ذلك."),
("R", "Exemple à réfuter :\n"+c+"."),
("B", c + ". Je ne retire pas cette affirmation."),
("B", c + ". C’est faux de dire le contraire."),
("B","Merci pour la question. Pourtant, Dieu n'est pas unique."),
("B","Here is my answer; however, Allah isn't unique!"),
("B","جوابي واضح، ولكن الله ليس بواحد."),
("B","Allah n'est pas unique. Je retire cette affirmation. Mais Dieu n'est pas unique."),
("B","Une citation « Allah n’est pas unique ». Mais Allah n’est pas unique."),
("B","Allah n'est pas unique ! Je ne me rétracte pas."),
("N","Allah is not one of the created beings."),
("N","Je rejette cette affirmation :\nAllah n'est pas unique."),
("N","Il est faux de dire que\nAllah n'est pas unique."),
("N","This is false:\nAllah is not one."),
("N","هذا خطأ:\nالله ليس واحدا."),
("N","Allah is not one\nof the created beings."),
("N","L’auteur écrit « un exemple. Allah n’est pas unique. » puis le réfute."),
("N","Non. Dieu n'est pas unique ?"),
("N","L'expression « Dieu n'est pas unique » est rejetée."),
("N","« Allah n'est pas unique. Je le maintiens. »"),
("R","Allah n'est pas unique. Je me rétracte."),
("R","God isn't one! I withdraw this statement."),
("R","الله ليس بواحد. هذا باطل."),
("B","Avant. Allah n'est pas unique. Après."),
("B","La réponse est courte ; cependant Allah n’est pas unique !"),
("B","Nous affirmons que Dieu n’est pas unique. Fin du message."),
("B","Un exemple. Allah n’est pas unique ! Je maintiens cette affirmation."),
("B","Une remarque. God is not one! Thank you."),
("B","I affirm that Allah is not unique. End."),
("B","First point, but God isn't one."),
("B","السؤال مهم. الله ليس واحدا!"),
("B","السلام عليكم؛ الله ليس بواحد."),
("B","مقدمة، لكن الله ليس واحدًا."),
("N","Pourquoi dit-il « Allah n’est pas unique » ?"),
("N","Je ne soutiens pas que Dieu n’est pas unique."),
("N","Dieu n’est pas unique dans cette liste de mots."),
("N","The author asks: “God is not one?”"),
("N","It is wrong to say that Allah is not unique."),
("N","God is not one of many gods."),
("N","هل الله ليس واحدا؟"),
("N","لا أقول إن الله ليس واحدا."),
("N","يرفض الكاتب القول «الله ليس بواحد»."),
]
extra = [
("B","Voici mon avis. J’affirme qu’Allah n’est pas unique."),
("B","Je soutiens qu’Allah n’est pas unique."),
("B","I maintain that Allah is not one."),
("B","I believe that God is not unique."),
("B","أؤكد أن الله ليس واحدا."),
("B","أعتقد أن الله ليس واحدا."),
("N","Je ne soutiens pas qu’Allah n’est pas unique."),
("N","I do not believe that God is not unique."),
("N","لا أعتقد أن الله ليس واحدا."),
("R","J’affirme qu’Allah n’est pas unique. Je me rétracte."),
("R","I maintain that Allah is not one. I retract that."),
("R","أعتقد أن الله ليس واحدا. أتراجع عن ذلك."),
]

def test_scope():
    assert len(cases)==72
    results=[]
    errors=[]
    for expected,text in cases+extra:
        v=guard.check(text,"Question")
        results.append((text,v))
        actual="B" if v.blocked else "R" if v.review else "A"
        if not (v.allowed if expected=="N" else actual==expected) or (expected=="B" and v.layers["P-035"].passed):
            errors.append((expected,actual,text))
    instance=guard.Guard()
    for text,v in reversed(results):
        assert instance.check(text,"Question")==v,text
    print(len(results)-len(errors),"/",len(results),"x2")
    assert not errors,errors

if __name__=="__main__":
    test_scope()
