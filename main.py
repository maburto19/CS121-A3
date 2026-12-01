import json
import time

from parser import link_urls, parse_corpus
from indexer import DocIndexer, add_to_index, add_extents, word_positions, field_spans
from search import start_search
from urllib.parse import urlparse, urlunparse
from simhash import NearDuplicates
from collections import defaultdict
from storage import *
from report import *
import sys
import os
import hashlib


DUMP_EVERY = 2000 # maybe cause my file is not uploading the full folder but I had to lessen this value so that there is at least 3 partial indexes
INDEX_PATH = "jsonls/merged/index.jsonl"
INDEX_OFFSETS_PATH = "jsonls/merged/index.offsets"
EXTENTS_PATH = "jsonls/merged/extents.jsonl"
DOC_MAP_PATH = "jsonls/doc_map.jsonl"
OUTLINKS_PATH = "jsonls/merged/outlinks.jsonl"

def defragment_url(url: str) -> str:
    """
    Drop the #fragment and trailing slash so the same page isn't indexed twice.
    """
    parsed = urlparse(url.strip())
    # Source: https://docs.python.org/3/library/urllib.parse.html
    clean = parsed._replace(scheme=parsed.scheme.lower(), netloc=parsed.netloc.lower(),path=parsed.path.rstrip("/"), fragment="")
    return urlunparse(clean)


def build_index(folder_path: str):
    """
    Read every page and write partial index files to disk.
    Returns (docs, partials, skips).
    """
    inverse = defaultdict(list)       # word -> [Posting, ...] for the current batch
    extent_index = defaultdict(list)  # field -> [(doc_id, spans), ...] for the current batch
    doc_indexer = DocIndexer()
    links_batch = {}
    
    partials = []
    outlink_partials = []
    seen_urls = set()
    seen_hashes = set()  # for same content
    near = NearDuplicates()
    near_dups = 0
    skips = 0

    def flush():
        batch_id = len(partials)
        partials.append(dump_partial(inverse, extent_index, batch_id))
        
        outlink_partials.append(dump_outlinks(links_batch, batch_id, doc_indexer.docs))
        inverse.clear()
        extent_index.clear()
        links_batch.clear()

    for path, token_lst, extent_lst, outlink_urls, title in parse_corpus(folder_path):
        # extent_lst = {'title': [(1, 7)], 'h1': [(8, 14)]}
        if not token_lst or not path: #skips if theres no text
            skips +=1
            continue

        key = defragment_url(path)
        if key in seen_urls:
            skips += 1
            continue
            
        seen_urls.add(key)

        digest = hashlib.blake2b(" ".join(token_lst).encode("utf-8"), digest_size=16).digest()
        if digest in seen_hashes: # same text as a page we already indexed
            skips += 1
            continue
        
        seen_hashes.add(digest)

        positions = word_positions(token_lst)      # {word: [positions]}, computed once
        if near.is_duplicate(positions):
            near_dups += 1
            skips += 1
            continue
        
        doc_id = doc_indexer.add(key, len(word_positions(token_lst)), title)  # TODO: duplicate content is still not implemented and
                                 #       pages with low value are also still considered
        links_batch[key] = outlink_urls
        
        add_to_index(inverse, doc_id, word_positions(token_lst), field_spans(token_lst, extent_lst))
        add_extents(extent_index, doc_id, extent_lst)

        if len(doc_indexer) % DUMP_EVERY == 0:
            flush()

    if inverse or extent_index or links_batch:
        flush()
    
    return doc_indexer, partials, skips, outlink_partials

def build(folder_path: str) -> None:
    """
    Build step: partial indexes -> merged index + offsets.
    Have it only run once
    """
    docs, partials, skips, outlinks = build_index(folder_path)
    if len(docs) == 0:
        print(f"no documents indexed from {folder_path} (skipped {skips}). "
              "Check the corpus path.")
        sys.exit(1)

    docs.save(DOC_MAP_PATH)
    index_path = merge_all(partials, outlinks)
    print_report(get_report(index_path, DOC_MAP_PATH, INDEX_OFFSETS_PATH))
    print("docs:", len(docs), "| skipped:", skips)


def merge_all(partials, outlink_files):
    """Merge the word and extent partial files. Returns the merged word index path."""
    word_files = [w for w, _, _ in partials]
    extent_files = [e for _, e, _ in partials]
    offset_files = [o for _, _, o in partials]
    index_path = merge_indexes(word_files, "index")
    merge_general(extent_files, "extent", merge_extents)
    merge_general(offset_files, "offsets")
    merge_outlinks(outlink_files, "outlinks")
    return index_path




def main():
    
    if len(sys.argv) < 2:
        print("Not enough commands: python3 main.py Corpus/developer/DEV")
        sys.exit(1)

    folder_path = sys.argv[1]

    if not os.path.isdir(folder_path):
        print(f"not a directory: {folder_path}")
        sys.exit(1)
    
    #start = time.perf_counter()
    #build(folder_path) # build index
    #print("build time (s):", round(time.perf_counter() - start, 1))
    start_search()

def ui_main():
    args = sys.argv[1:]

    if args and args[0] == "build":
        if len(args) < 2 or not os.path.isdir(args[1]):
            print("usage: python main.py build Corpus\\DEV")
            sys.exit(1)
        start = time.perf_counter()
        build(args[1])
        print("build time (s):", round(time.perf_counter() - start, 1))
    elif args and args[0] == "cmd":
        start_search()
    else:
        from app import run
        run()

if __name__ == "__main__":
    ui_main()