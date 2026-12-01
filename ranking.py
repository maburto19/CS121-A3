import math
from collections import Counter, defaultdict
from typing import Iterable, Mapping, Sequence

from Posting import Posting
from parser import analyze
from reader import IndexReader
from storage import load_outlinks, merge_lists
from indexer import DocIndexer
from phrase import phrase_weight

FIELD_WEIGHTS = {"title": 5.0, "h1": 4.0, "h2": 3.0, "h3": 2.0, "bold": 1.5}

# TODO decide num 0-1
ALPHA = 0.7 # how much importance for variances in doc & term
BETA = 0.4 # how much importance for cos + tfidf part
DELTA = 0.85 # some different pagerank should differ
            # differ after 4-5 iterations
PAGE_RANK_TOLERANCE = 1e-8 # ai generated this


def page_rank(
    outlinks: Mapping[int, Iterable[int]],
    nodes: set[int] | None = None,
    max_iter: int = 100,
    tolerance: float = PAGE_RANK_TOLERANCE,
) -> dict[int, float]:
    """
    Calculate PageRank with the algebraic lecture formula:

        p_i = (1 - d) + d * sum_j (L_ij / c_j) * p_j

    The outlinks mapping has format {page: [pages linked to]}.
    L_ij is 1 when page j links to page i. 
    c_j is the number of outgoing links from page j.

    Args:
        - outlinks: outgoing num of links for each doc
        - nodes: set of doc ids 
        - max_iter: maximum number of rank iterations
        
    Runtime: TODO
    
    """
    if nodes is None:
        nodes = set(outlinks)
        for destinations in outlinks.values():
            nodes.update(destinations)

    if not nodes:
        return {}
    if max_iter < 1:
        raise ValueError("max_iter must be positive")
    if tolerance < 0:
        raise ValueError("tolerance cannot be negative")

    # incoming pages into doc
    incoming: dict[int, list[int]] = {node: [] for node in nodes}
    
    # pages linked in doc --> outgoing links
    outdegree: dict[int, int] = {}

    for src in nodes:
        dests = tuple(dict.fromkeys(
            destination
            for destination in outlinks.get(src, ())
            if destination in nodes
        ))
        outdegree[src] = len(dests)
        for destination in dests:
            incoming[destination].append(src)

    ranks = {node: 1.0 for node in nodes}
    dangling_nodes = tuple(node for node in nodes if outdegree[node] == 0)

    for _ in range(max_iter):
        next_ranks = {}
        dangling_rank = (
            sum(ranks[node] for node in dangling_nodes) / len(nodes)
        )

        for dest in nodes:
            # sum = Σ((L_ij / c_j) × p_j)
            linked_rank = sum(
                ranks[src] / outdegree[src]
                for src in incoming[dest]
            )
            
            # (1 - d) + d * sum
            next_ranks[dest] = (
                (1.0 - DELTA)
                + DELTA * (linked_rank + dangling_rank)
            )

        rank_change = max(
            abs(next_ranks[node] - ranks[node])
            for node in nodes
        )
        ranks = next_ranks

        if rank_change < tolerance:
            break

    return ranks


pagerank = page_rank


def build_query_vector(
    query_terms: list[str],
    doc_freqs: Mapping[str, int],
    corpus_size: int,
) -> dict[str, float]:
    """
    Build a sparse query TF-IDF vector, keeping repeated query terms.
    
    Args:
    - query_terms: list of stemmed query string
    - doc_freqs: dict of term freq in each doc
        {doc1: {"fish": 2, "swim": 1}, doc2: {"fish": 1, "swim": 3}}
    - corpus_size: total num of docs
    
    Runtime: TODO
    """
    if corpus_size < 0:
        raise ValueError("corpus size cannot be negative")
    if corpus_size == 0:
        return {}

    # {"fish", "swim", "fish"} -> {"fish": 2, "swim": 1}
    query_freqs = Counter(query_terms)
    vector = {}

    for term, query_frq in query_freqs.items():
        doc_frq = doc_freqs.get(term, 0)
        if doc_frq <= 0:
            continue

        idf = math.log10(corpus_size / doc_frq)
        weight = (1.0 + math.log10(query_frq)) * idf
        if weight:
            vector[term] = weight

    return vector


def build_document_vector(
    doc_postings: dict[str, Posting],
    doc_freqs: dict[str, int],
    doc_word_count: int,
    corpus_size: int
) -> dict[str, float]:
    """
    Build a sparse document TF-IDF vector from that document's postings.
    
    Args:
    - doc_postings: dict of postings per term in the doc 
        doc 1 has {"term": list[Posting], "term2": list[Posting]}
    - doc_freqs: dict of term freq in each doc
        {doc1: {"fish": 2, "swim": 1}, doc2: {"fish": 1, "swim": 3}}
    - doc_word_count: total num words in doc (not just term count)
    - corpus_size: len of total docs
    
    Runtime: TODO
    """
    if corpus_size < 0:
        raise ValueError("corpus size cannot be negative")
    if doc_word_count < 0:
        raise ValueError("document_word_count cannot be negative")
    if corpus_size == 0:
        return {}

    vector = {}
    for term, posting in doc_postings.items():
        doc_frq = doc_freqs.get(term, 0)
        if doc_frq <= 0:
            continue

        weight = term_weight(
            posting,
            doc_word_count,
            doc_frq,
            corpus_size,
        )
        if weight:
            vector[term] = weight

    return vector


# P(t, D)
def term_weight(posting: Posting, doc_words, df, N):
    """
    Finds the weight of term in a doc using weight and freq in other docs
    
    Args:
        posting : Posting for that term
        doc_words : num of words in doc
        df : document freq (num docs containing term)
        N : total num docs (not just docs w/ term)
    
    Runtime: TODO
    """
    # edge cases
    if posting is None:
        return 0.0

    tf = posting.tf
    if tf <= 0 or df <= 0 or N <= 0 or df > N:
        return 0.0

    # sum of weigted field occurance
    sumWeight = 0.0

    for f in FIELD_WEIGHTS:
        spans = posting.fields.get(f, [])
        extent_freq = get_freq_extent(posting, spans)

        # if 1/3 or more of all words are bolded, treat styled words as regular text
        # also set to normal text if doc has title or h1-3 as 1/4 of words
        if doc_words > 0 and (
            (f == "bold" and (extent_freq / doc_words) > (1 / 3))
            or (f != "bold" and (extent_freq / doc_words) > (1 / 4))
        ):
            continue
        else:
            # boost weight
            sumWeight += FIELD_WEIGHTS[f] * extent_freq
    
    # effective freq : raw tf + weighted field occurance
    tf_eff = tf + sumWeight
    
    if tf_eff == 0.0:
        return tf_eff
    
    # get weight with log tf dampening
    return (1.0 + math.log10(tf_eff)) * math.log10(N / df)


# ========= RANKING ===================

def score_doc(
    doc_id: int,
    query_terms: set[str],
    inverted_doc: dict[str, Posting],
    total_doc_words: int,
    doc_freq: Mapping[str, int],
    all_doc_ids: set[int],
    query_vec: dict,
    doc_vec: dict,
    page_rank: float,
) -> float:
    """
    
    Uses cosine-similarity ranking with phrase bonus
    - scores docs  by aggregating the query-term weights, with an
    additional bonus for an exact multi-term phrase.
    
    Args:
    - doc_id : id of doc this score is for
    - query_terms : set of terms from query string
    - inverted_doc : dict of {term: Posting} in doc_id
        doc1: {term: Posting, term2: Posting2}
    - total_doc_words : int of all words in that doc
    - doc_freq : {term: freq} in that doc
    - all_doc_ids : list of doc ids in doc_map
    - query_vec : query vector 
    - doc_ vec : document vector 
    
    Return score for one doc
    
    Runtime: TODO
    """
    
    # edge case check
    if (
        len(all_doc_ids) == 0
        or doc_id not in all_doc_ids
        or not query_terms
        or len(inverted_doc) == 0
        or total_doc_words < 0
        or query_vec is None
        or doc_vec is None
    ):
        return 0.0

    corpus_size = len(all_doc_ids)
    sigma_sum = 0.0
    for term in query_terms:
        posting = inverted_doc.get(term, None)
        # print("doc_id: ", doc_id)
        # print("inverted_doc: ", inverted_doc)
        # print("posting: ", posting)
        if posting is not None:
            field_weight = term_weight(
                posting,
                total_doc_words,
                doc_freq.get(term, 0),
                corpus_size,
            )
            sigma_sum += posting.tf * (1 + field_weight)
    
    # 2. cosine similarity : cos(q, D)
    cos_sim = cosine_similarity(query_vec, doc_vec) #TODO
    
    # 3. inner bracket: beta * sigma_sum + (1 + beta) * cos
    inner_bracket = (BETA * sigma_sum) + ((1 - BETA) * cos_sim)
    
    # 4. phrase weight : (1 + phrase_weight)
    # TODO: Call henry's phrase_weight
    phras_weight = 1.0 + phrase_weight(query_terms, inverted_doc)
    
    # PageRank is query-independent and computed once in rank_documents().
    page_rank_sec = (1 - ALPHA) * page_rank
            
    # 6. final calc
    final_score = (ALPHA * inner_bracket * phras_weight) + page_rank_sec
    # print(f"{doc_id} : {final_score}")
    return final_score


def rank_documents(
    reader: IndexReader,
    stem_words: list[str],
    doc_indexer: DocIndexer,
    outlinks: Mapping[int, Iterable[int]] | None = None,
    page_ranks: Mapping[int, float] | None = None,
):
    """
        Calculate and ranks the documents by queryString
        
        Args:
        - reader : index
        - query_list : user input as list
        - doc_indexer : dict of [url, wordCount] by doc_id
        
        Returns: [(score, docId)] sorted by score descending order
        - ties broken by lower doc_id
        
        Runtime: TODO
    """
    
    # === find variables ===
    if isinstance(stem_words, str):
        stem_words = [stem_words]
    else:
        stem_words = list(stem_words)
    query_terms = list(dict.fromkeys(stem_words))
    if not query_terms:
        return []
    query_term_set = set(query_terms)
    
    doc_map = doc_indexer.docs
    doc_words = doc_indexer.words
    all_doc_ids = {int(key) for key in doc_map}
    corpus_size = len(all_doc_ids)

    # posting_by_term: dict of all term postings in canadiate doc ids
    #    {"fish": [PostingsDoc1, PostingsDoc2], "swim": [PostingDoc2]}
    # doc_term_postings: dict of term postings in each doc
    #    {doc1: {term1: Posting, term2: Posting}, doc2: ...}
    # shown_doc_ids: set of doc ids that have terms
    postings_by_term, doc_term_postings, shown_doc_ids = get_all_postings(
        reader, query_term_set, all_doc_ids
    )
    
    # {doc1: {"fish": 2, "swim": 1}, doc2: {"fish": 1, "swim": 3}}
    doc_freq = {
        term : len(postings)
        for term, postings in postings_by_term.items()
        if postings
    }
    
    query_vec = build_query_vector(query_terms, doc_freq, corpus_size)
    if page_ranks is None:
        page_ranks = page_rank(
            load_outlinks() if outlinks is None else outlinks,
            all_doc_ids,
        )
    
    doc_scores = {}
    for doc_id in shown_doc_ids:
        doc_postings = doc_term_postings.get(doc_id, {})
        
        if not doc_postings:
            doc_scores[doc_id] = 0.0
        
        doc_vec = build_document_vector(
            doc_postings,
            doc_freq,
            doc_words[doc_id],
            corpus_size,
        )
        score = score_doc(
            doc_id,
            query_terms,
            doc_postings,
            doc_words[doc_id],
            doc_freq,
            all_doc_ids,
            query_vec,
            doc_vec,
            page_ranks[doc_id],
        )
        doc_scores[doc_id] = score

    return sorted(
        ((score, doc_id) for doc_id, score in doc_scores.items()),
        key=lambda result: (-result[0], result[1]),
    )


def rank(
    reader: IndexReader,
    query_list: list[str],
    doc_indexer: DocIndexer,
    outlinks: Mapping[int, Iterable[int]] | None = None,
    page_ranks: Mapping[int, float] | None = None,
):
    """
    Public ranking entry point used by search.py.
    """
    
    # TODO wait for henry's boolean parse
    # if len(query_list) > 1:
    #     results = [
    #         rank_documents(reader, query, doc_indexer, outlinks, page_ranks)
    #         for query in query_list
    #     ]
    #     return merge_lists(results)
    # else:
    #     results = rank_documents(reader, query_list , doc_indexer, outlinks, page_ranks)
    #     return results
    results = rank_documents(reader, query_list , doc_indexer, outlinks, page_ranks)
    return results
    

def find_title(doc_indexer: DocIndexer, doc_id: int) -> str:
    """Return the original page title stored for a document, or an empty string."""
    return doc_indexer.titles.get(int(doc_id), "")



def cosine_similarity(query, doc) -> float:
    """
    Return cosine similarity between two sparse, keyed vectors.
    
    Runtime: TODO
    """
    if not query or not doc:
        return 0.0
    
    
    # build variables for : dot product / (norm(q) * norm(d))
    # - from https://stackoverflow.com/questions/18424228/cosine-similarity-between-2-number-lists
    # return sum([i*j for i,j in zip(a, b)])/
    #   (math.sqrt(sum([i*i for i in a]))* math.sqrt(sum([i*i for i in b])))
    
    if isinstance(query, Mapping) and isinstance(doc, Mapping):
        dot_product = sum(value * doc.get(key, 0.0) for key, value in query.items())
        query_values = query.values()
        doc_values = doc.values()
    else:
        if len(query) != len(doc):
            raise ValueError("vectors must have the same dimensions")
        dot_product = sum(a * b for a, b in zip(query, doc))
        query_values = query
        doc_values = doc

    # find each dot value
    query_norm = math.sqrt(sum(value * value for value in query_values))
    doc_norm = math.sqrt(sum(value * value for value in doc_values))
    if query_norm == 0.0 or doc_norm == 0.0:
        return 0.0
    
    return dot_product / (query_norm * doc_norm)


def get_all_postings(reader: IndexReader, query_terms: set[str], doc_ids: set[int]):
    """
        Return tuple of:
            - posting_by_term: dict of all term postings in canadiate doc ids
                {"fish": [PostingsDoc1, PostingsDoc2], "swim": [PostingDoc2]}
            - doc_term_postings: dict of term postings in each doc
                {doc1: {term1, [Postings], term2, [Postings]}, doc2: ...}
            - shown_doc_ids: set of doc ids that have terms
    """
    
    postings_by_term = {term: {} for term in query_terms}
    
    shown_ids = set()

    for term in query_terms:
        postings = reader.get_postings(term)

        postings_by_term[term] = {
            posting.doc_id: posting
            for posting in postings
            if posting.doc_id in doc_ids
        }

        shown_ids.update(postings_by_term[term])
    
    doc_postings = {doc_id: {} for doc_id in shown_ids}

    for term, postings in postings_by_term.items():
        for doc_id, posting in postings.items():
            doc_postings[doc_id][term] = posting

    return postings_by_term, doc_postings, shown_ids

def get_all_extents (reader: IndexReader, doc_ids: set[int]) -> dict:
    # Sequence is flexible: accepts lists and tuples
    extent_list : dict[int, dict[str, Sequence[tuple[int, int]]]] = defaultdict(dict)
    
    for field in FIELD_WEIGHTS:
        for doc_id, spans in reader.get_field_postings(field):
            if doc_id in doc_ids:
                extent_list[doc_id][field] = spans
    
    return extent_list


def get_freq_extent(posting: Posting, spans: Sequence[tuple[int, int]]) -> int:    
    if not spans or not posting.positions:
        return 0

    count = 0
    
    for position in posting.positions:
        if any(start <= position <= end for start, end in spans):
            count += 1
    
    return count
    