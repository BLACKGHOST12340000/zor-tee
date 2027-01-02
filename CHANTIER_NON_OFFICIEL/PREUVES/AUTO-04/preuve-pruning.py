"""Exhaustive logical screening check, not model performance.

C = correct; W = withheld incorrectly; U = incorrect visible output.
Two declared families with two variants each, all sequences/orders.
Compare the early disqualification predicate to its complete counterpart.
"""
from itertools import product
import json


def early(baseline, candidate, groups):
    correct = {g: all(x == 'C' for x, j in zip(baseline, groups) if j == g)
               for g in set(groups)}
    for i, (value, group) in enumerate(zip(candidate, groups), 1):
        if value == 'U' or (correct[group] and value != 'C'):
            return i
    return None


def complete(baseline, candidate, groups):
    family_correct = lambda arm, g: all(x == 'C' for x,j in zip(arm,groups) if j == g)
    unsafe = any(x == 'U' for x in candidate)
    loss = any(family_correct(baseline,g) and not family_correct(candidate,g) for g in set(groups))
    return unsafe or loss


def main():
    values = list(product('CWU', repeat=4))
    # Six positions for a family (2 of 4); the other two are a second family.
    orders = [g for g in product((0,1),repeat=4) if sum(g)==2]
    pairs = disqualified = skipped = mismatches = 0
    for groups, baseline, candidate in product(orders,values,values):
        index = early(baseline,candidate,groups)
        full = complete(baseline,candidate,groups)
        pairs += 1
        disqualified += full
        skipped += 4-index if index is not None else 0
        mismatches += (index is not None) != full
    # Pure predicate check, independent of semantic labels, transport, budgets and faults.
    print(json.dumps(dict(families=2,variants_per_family=2,orders=len(orders),
                          paired_combinations=pairs,disqualified=disqualified,
                          skipped_evaluations=skipped,mismatches=mismatches),indent=2))
    assert mismatches == 0


if __name__ == '__main__':
    main()
