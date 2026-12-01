from Posting import Posting
from collections import defaultdict
import json

MAX_SPAN = 60 # TODO: see about this

class DocIndexer:
    """
    DocIndexer stores our doc_map

        - len(DocIndexer) will give the length of stored urls

        - .add(self, url) will update the doc map by adding a new url

        - .save(self, path) will write the current doc_map to the file in the path

        - .load(self, path) will restore the saved document and word maps
    
    """
    def __init__(self):
        self.count = 0 # starting index of the docs
        self.docs = {} # dict holding the docs, this is our docMap {index : url}
        self.words = {} # dict holding num of words 
        self.titles = {} # dic holding title of each doc
    
    def __len__(self):
        """When len is called it returns the length of all the docs. Runtime: O(1)"""
        return len(self.docs)


    def add(self, url: str, words: int, title: str = "") -> int:
        """This function adds a url and its word count to the docMap and returns the index of the url | Runtime: O(1)"""
        indx = self.count
        self.docs[indx] = url # maps the url to the assigned index
        self.words[indx] = words # maps word count to assigned index
        self.titles[indx] = title
        self.count += 1 # increments self.count for the next one
        return indx

    def save(self, path: str) -> None: # <-- saves all the maps to a json
        data = {
            "docs": self.docs,
            "words": self.words,
            "titles": self.titles,
        }
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)
    
    @classmethod
    def load(cls, path: str):
        """Load the document URLs and word counts saved by ``save``."""
        with open(path, encoding="utf-8") as f:
            data = json.load(f)

        if (
            not isinstance(data, dict)
            or not isinstance(data.get("docs"), dict)
            or not isinstance(data.get("words"), dict)
        ):
            raise ValueError(
                "Document map must include 'docs' and 'words'; rebuild the index "
                "to generate the updated document map."
            )

        docs = {int(doc_id): url for doc_id, url in data["docs"].items()}
        words = {
            int(doc_id): int(word_count)
            for doc_id, word_count in data["words"].items()
        }
        titles = {
            int(doc_id): title
            for doc_id, title in data["titles"].items()
        }
        if docs.keys() != words.keys():
            raise ValueError("Document IDs in 'docs' and 'words' must match.")
        if not titles.keys() <= docs.keys() or not all(
            isinstance(title, str) for title in titles.values()
        ):
            raise ValueError(
                "Titles must be strings associated with known document IDs."
            )

        doc_indexer = cls()
        doc_indexer.docs = docs
        doc_indexer.words = words
        doc_indexer.titles = titles
        doc_indexer.count = max(docs, default=-1) + 1
        return doc_indexer


def get_term_frequency(inverted_index: dict, word: str, doc_id: int) -> int:
    """
    This function will return the number of words found in an SINGLE posting given the inverted_index
    Runtime: O(n), explanation in find_posting
    Note: tf = length of the posting's position list
    """
    posting = find_posting(inverted_index, word, doc_id)
    if posting is None:
        return 0
    return posting.tf


def find_posting(inverted_index: dict, word: str, doc_id: int):
    """
    This function returns the posting for the term found in the index if it matches
    the specific requested page.

    Runtime: O(n), n being the length of the inverted_index, best case O(1) if doc_id is 0
    Space: O(l), l being the length of inverted_index
    """
    for posting in inverted_index.get(word, []):
        if posting.doc_id == doc_id:
            return posting
    return None
    
def add_to_index(inverted_index: dict, doc_id: int, word_dict_to_add: dict, fields=None): 
    """
    This function will add one page to the inverted index.
    Runtime: O(n)

    EXAMPLE:
        inverted_index: {"tropical": [Posting(1, 2, [2,15]), Posting(4, 1, [5])], "fish": [Posting(1, 2, [3, 16])]}

        How to call it:
            word_dict_to_add = {"tropical": [34, 40], "fish": [1]}
            inverted_index["tropical"] == [Posting(1, 2, [2,15]), Posting(4, 1, [5])]   |    inverted_index["fish"] == []
            DocIndexerObj.add_to_index(inverted_index, 4, 1, word_dict_to_add)
        After: inverted_index{"tropical" : [Posting(1, 2, [2,15]), Posting(4, 1, [5, 34, 40]), "fish" : [Posting(4, 1, [1])]}
    
    """
    fields = fields or {}
    for word, posting_lst in word_dict_to_add.items():
        postings = inverted_index[word] # get the list of posting for that word
        if postings and postings[-1].doc_id == doc_id: # check if it's the same posting, if so add posting to the list
            postings[-1].positions.extend(posting_lst) #
        else:
            postings.append(Posting(doc_id, list(posting_lst), fields.get(word))) # if not add the posting to



def add_extents(extent_dict: dict, doc_id: int, extents_to_add: dict) -> None:
    """
    This function will add span to the extent dictionary
    
    EXAMPLE:
        extent_to_add = {'title': [(1, 7)], 'h1': [(8, 14)]}
        extent_dict = {"title": [(7, [(1, 2)])], "bold": [(7, [(7, 7), (10, 11)])]}
        One entry per field per doc. Each doc is added once, so there is no merging.

    """
    for field, spans in extents_to_add.items():
        entries = extent_dict[field]
        if entries:
            last_doc_id, last_spans = entries[-1]
            if last_doc_id == doc_id: # can assume bcs we sorted it
                last_spans.extend(spans)
                continue
        entries.append((doc_id, list(spans)))


def get_spans(extent_dict: dict, field: str, doc_id: int) -> list:
    """Return the (start, end) spans for this field in this doc, or []."""
    for d_id, spans in extent_dict.get(field, []):
        if d_id == doc_id:
            return spans
    return []

def field_spans(tokens, extents):
    out = {}
    for field, spans in extents.items():
        for start, end in spans:
            if end - start + 1 > MAX_SPAN:
                continue
            for word in {tokens[pos - 1] for pos in range(start, end + 1)}:
                out.setdefault(word, {}).setdefault(field, []).append((start, end))
    return out

def term_in_field(inverse_index, extent_dict, term, field, doc_id) -> bool:
    posting = find_posting(inverse_index, term, doc_id)
    if posting is None:
        return False

    spans = get_spans(extent_dict, field, doc_id) 
    return any(start <= pos <= end for pos in posting.positions for start, end in spans )

def word_positions(tokens: list[str]) -> dict:
    """
    Given a list of tokens, will return a dictionary of the word's ocurrence in a SINGLE file
    tokens: the stemmed tokens from one page, in order
    returns {word: [position, ...]} with 1-based positions for this page
    """
    positions = defaultdict(list) # {key: [value]}
    for position, word in enumerate(tokens, start=1): # started parsing on 1
        positions[word].append(position) # stating the position of the word
    return positions # returns {"fish": [3], "tropical": [4,8,]}
    
