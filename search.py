import json
import time
from reader import IndexReader
from boolean import query_parse, flatten_phrase
from ranking import find_title, page_rank, rank
from storage import get_outlinks
from parser import analyze
from indexer import DocIndexer

INDEX_PATH = "jsonls/merged/index.jsonl"
EXTENTS_PATH = "jsonls/merged/extent.jsonl"
INDEX_OFFSETS_PATH = "jsonls/merged/index.offsets"
EXTENTS_OFFSETS_PATH = "jsonls/merged/extent.offsets"
DOC_MAP_PATH = "jsonls/doc_map.jsonl"
OUTLINKS_PATH = "jsonls/merged/outlinks.jsonl"
NUM_OF_RESULTS = 5


def run_query(
    reader: IndexReader,
    doc_indexer: DocIndexer,
    query: str,
    top_k: int = NUM_OF_RESULTS,
    outlinks: dict[int, list[int]] | None = None,
    page_ranks: dict[int, float] | None = None,
) -> None:
    """
    Time one query and then print its results
    """
    start = time.perf_counter() # start the timer
    results = search(reader, query, doc_indexer, top_k, outlinks, page_ranks)
    elapsed_ms = (time.perf_counter() - start) * 1000
    print_results(query, results, doc_indexer.titles, elapsed_ms)

def get_excluded(invalids: list, reader) -> dict:
    excluded = set()
    for terms in invalids:
        excluded.update(int(d) for d in reader.get_doc_id(terms))
    return excluded

    print_results(query, results, doc_indexer.titles, elapsed_ms)

def search(
    reader: IndexReader,
    query: str,
    doc_indexer: DocIndexer,
    top_k: int,
    outlinks: dict[int, list[int]] | None = None,
    page_ranks: dict[int, float] | None = None,
) -> list:
    # parse the query and return results + their doc_id
    parsed_query, invalid = query_parse(query)
    flattened = flatten_phrase(parsed_query)
    # doc_ids = sorted(and_posting(reader.get_doc_id, words))
    #returned_results = {}                                     
    # for doc_id in doc_ids:
    #     returned_results.append((0, doc_id))
    if outlinks is None:
        doc_ids = (int(doc_id) for doc_id in doc_indexer.docs)
        outlinks = get_outlinks(doc_ids, OUTLINKS_PATH)
    excluded = None
    if invalid:
        excluded = get_excluded(invalid, reader) #creates a set to hold the doc_ids of all the NOT word

    results = {} #creates a dict at the top that holds all results
    for words in flattened: #iterates through all phrases (separated by OR)
        for score, doc in rank(
                reader, words, doc_indexer, outlinks, page_ranks,
            ):
            doc = int(doc)
            if excluded and doc in excluded:
                continue
            if doc not in results or score > results[doc]:
                results[doc] = score
            '''
            results = (rank(
                reader, words, doc_indexer, outlinks, page_ranks,
            ))'''

    returned_results = sorted(((s, d) for d, s in results.items()), key=lambda x: (-x[0], x[1]))
    return returned_results[:top_k]


    # print("num results: ", len(results))    
    # print("printing top 10 results...")
    # print(results[:10])
    
    return results[:top_k]


def print_results(query: str, results: list[(float, int)], doc_titles: dict[int, str | None], elapsed_ms: float) -> None:
    print(f"QUERY: {query}")
    
    if len(results) == 0:
        print("No results found.")
        return
    # print(doc_titles[:10])
    for rank, (score, doc_id) in enumerate(results, start=1):
        title = doc_titles.get(int(doc_id))
        if not title or title.strip().lower() == "null":
            title = "Untitled page"
        print(f"{rank}. {title}")
    print()
    print(f"({elapsed_ms:.1f} ms)")

def search_on(
    reader: IndexReader,
    doc_indexer: DocIndexer,
    outlinks: dict[int, list[int]],
    page_ranks: dict[int, float],
) -> None:
    """Prompt for queries until the user types 'q'. Uses the one open reader."""
    print("Search engine ready! Type 'q' to stop.\n")
    while True:
        try:
            q = input("Search > ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nExiting search engine.")
            break

        if q in ("", "quit", "exit", 'q'):
            print("Exiting search engine")
            break

        if not q:
            continue

        run_query(reader, doc_indexer, q, outlinks=outlinks, page_ranks=page_ranks)


def start_search():
    doc_indexer = DocIndexer.load(DOC_MAP_PATH)
    doc_ids = set(doc_indexer.docs)
    outlinks = get_outlinks(doc_ids, OUTLINKS_PATH)
    page_ranks = page_rank(outlinks, doc_ids)
    # opened once, closed on exit
    with IndexReader(
        INDEX_PATH,
        EXTENTS_PATH,
        INDEX_OFFSETS_PATH,
        EXTENTS_OFFSETS_PATH,
    ) as reader:
        search_on(reader, doc_indexer, outlinks, page_ranks)


def web_search(reader, doc_indexer, outlinks, page_ranks, query, top_k=NUM_OF_RESULTS):
    # This function returns the rankings in the form of a list of dictionaries for the UI

    results = search(reader, query, doc_indexer, top_k, outlinks, page_ranks)
    out = []
    for rank_num, (score, doc_id) in enumerate(results, start=1):
        doc_id = int(doc_id)
        url = doc_indexer.docs.get(doc_id) or doc_indexer.docs.get(str(doc_id))
        title = doc_indexer.titles.get(doc_id)
        if not title or title.strip().lower() == "null":
            title = "Untitled page"
        out.append({"rank": rank_num, "title": title, "url": url, "score": round(score, 4)})
    return out