import math
from collections.abc import Mapping, Sequence
#
FIELD_WEIGHTS = {"title": 5.0, "h1": 4.0, "h2": 3.0, "h3": 2.0, "bold": 1.5}

# def phrase_weight(doc_id, phrase, index):
#     score = 0.0
#     if len(phrase) < 2 or not phrase or not index:
#         return score #basically just means that ur searchign for a term rather than a phrase
#     postings = []
#     pos = []
#     for words in phrase:
#         posting = index.get(words)
#         if not posting:
#             return score
#         postings.append(posting)
#         pos.append(set(posting.positions))
    
#     score = matches(pos, phrase, postings)
#     return math.log10(1.0 + score) if score > 0 else 0 #kind of just going off values i saw in luqi's ranking

# using inverted_doc dict from rank
# - rather than reinterating for postings
def phrase_weight(phrase, inverted_doc):
    score = 0.0
    if isinstance(phrase, str):
        phrase_terms = phrase.split()
    elif isinstance(phrase, Sequence):
        phrase_terms = list(phrase)
    else:
        phrase_terms = list(phrase)

    if len(phrase_terms) < 2 or not inverted_doc:
        return score

    pos_list = get_positions(inverted_doc, phrase_terms)
    if any(not positions for positions in pos_list):
        return score

    score = matches(phrase_terms, pos_list)
    return math.log(1.0 + score) if score > 0.0 else 0.0

def get_positions(inverted_doc: dict, phrase_terms: Sequence[str] | None = None) -> list[list[int]]:
    # ex: { "fish":  [1, 4], "swim": [2, 5]}
    # returns [ [1,4] , [2,5] ]
    if phrase_terms is not None:
        keys = phrase_terms
    else:
        keys = inverted_doc.keys()

    pos_list = []
    for key in keys:
        posting = inverted_doc.get(key)
        pos_list.append(list(posting.positions) if posting is not None else [])

    return pos_list

# def matches(pos_list, phrase, postings):
#     hits = 0.0
#     n = len(phrase)
#     for start in pos_list[0]:
#         if all(start + i in pos_list[i] for i in range(1, n)):
#             hits += 1.0 + field_boost(start, start + n - 1, postings[0], postings[-1])

#     return hits

def matches(phrase_terms: list[str] | tuple[str, ...], positions):
    """
        Check for exact phrase matching in document
        ex: "master of engineering"
        - inc hits if exact match
        - ignores "master of" without engineering phrases
        
        Args:
        - phrase_terms: set of phrase query
        - positions: dict of positions for all query terms in doc
            { "fish":  [1, 4], "swim": [2, 5]}
            phrase "fish swim" has 2 hits
    """
    n = len(phrase_terms)
    if n < 2:
        return 0.0

    if isinstance(positions, Mapping):
        position_lists = [list(positions.get(term, [])) for term in phrase_terms]
    else:
        position_lists = [list(term_positions) for term_positions in positions]

    if len(position_lists) != n or any(not term_positions for term_positions in position_lists):
        return 0.0

    hits = 0
    position_sets = [set(term_positions) for term_positions in position_lists]

    for start in position_sets[0]:
        if all(start + i in position_sets[i] for i in range(1, n)):
            hits += 1

    return float(hits)

# def field_boost(first, last, first_posting, last_posting):
#     '''
#     used claude.ai to help generate this portion since i wasn't too sure on how to get fields to affect the score
#     '''

#     best = 0.0
#     for field, weight in FIELD_WEIGHTS.items():
#         if weight <= best:
#             continue  # can't improve, skip the scan
#         in_first = any(s <= first <= e for s, e in first_posting.fields.get(field, ()))
#         in_last = any(s <= last <= e for s, e in last_posting.fields.get(field, ()))
#         if in_first and in_last:
#             best = weight
#     return best