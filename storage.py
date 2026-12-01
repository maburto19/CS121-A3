# storage.py
import heapq # binary heap for merging sorted files
import json
import os
from pathlib import Path
from typing import Iterable, Mapping
from parser import id_outlinks


OUTLINKS_PATH = "jsonls/merged/outlinks.jsonl"

def merge_extents(_field, values) -> list:
    """Merge extent entries, combining spans that belong to the same document."""
    entries = []
    for value in values:
        entries.extend(value)

    entries.sort(key=lambda entry: entry[0])
    merged = []
    for doc_id, spans in entries:
        if merged and merged[-1][0] == doc_id:
            merged[-1][1].extend(spans)
            merged[-1][1] = [
                list(span)
                for span in sorted(set(tuple(span) for span in merged[-1][1]))
            ]
        else:
            merged.append([
                doc_id,
                [list(span) for span in sorted(set(tuple(span) for span in spans))]
            ])

    return merged

"""
Let:
    T : distinct terms
    P : postings per term
    L : total number of postings (~ T * P)

Runtime: O (T log T + L log P)
"""
def dump_partial(index, extent_index, n) -> tuple:
    """
    dump a partial (index, extent_list, outlinks) to disk in a sorted manner
    
    args:
        index (dict): the partial index to be dumped.
        extent_index (dict): the tag extent index for this batch, {field: [Posting, ...]}.
        n (int): the number of the partial index (used for naming the file).
    returns:
       tuple: (word partial path, extent partial path)
    """
    # create file for partial index
    os.makedirs("jsonls/partials", exist_ok=True)
    partial_path = os.path.join("jsonls/partials", f"partial_{n}.jsonl")
    extent_path = os.path.join("jsonls/partials", f"extents_{n}.jsonl")
    offset_map = {}
    
    # write partial index to file in sorted order
    # - using Binary for predictable offsets
    for table, path in ((index, partial_path), (extent_index, extent_path)):
        offset_map = {}
        with open(path, "wb") as pf:
            for term in sorted(table.keys()):
                if table is index:
                    sortedPostings = [p.to_list() for p in sorted(table[term], key=lambda p: p.doc_id)]
                else:
                    # otherwise it's an extent list (which is a different structure)
                    sortedPostings = [[d, [list(s) for s in spans]] for d, spans in sorted(table[term], key=lambda e: e[0])]

                # save byte offset for each term
                offset_map[term] = pf.tell()

                # write write one JSON line per term
                line = json.dumps({term: sortedPostings}).encode("utf-8") + b"\n"

                pf.write(line)
    
    # send offset_map to be written to disk
    offset_path = build_offset_map(offset_map, n)
    return partial_path, extent_path, offset_path

    
"""
Let:
    k: number of partial files
    T : total distinct terms across files
    P : max postings per term
    L : total number of postings (~ T * P)
"""    
# O (T log k + T * k + L log P)
def merge_general(paths, file_name, merge_values=None) -> str:
    """
    Merge sorted JSONL partial files by key.

    For duplicate keys, merge_values(key, values) may combine their values.
    The default keeps lists/dictionaries merged and scalar values as the last.
    """
    os.makedirs("jsonls/merged", exist_ok=True)
    out_path = os.path.join("jsonls/merged", file_name + ".jsonl")

    files = [open(path, "rb") for path in paths]
    offset_map = {}

    try:
        heap = []
        for i, partial_file in enumerate(files):
            line = partial_file.readline()
            if line:
                term, value = json.loads(line).popitem()
                heapq.heappush(heap, (term, i, value))

        with open(out_path, "wb") as out_file:
            while heap:
                term, i, value = heapq.heappop(heap)
                values = [value]

                while heap and heap[0][0] == term:
                    _, j, next_value = heapq.heappop(heap)
                    values.append(next_value)

                    line = files[j].readline()
                    if line:
                        next_term, next_value = json.loads(line).popitem()
                        heapq.heappush(heap, (next_term, j, next_value))

                if merge_values is not None:
                    merged = merge_extents(term, values)
                elif all(isinstance(item, list) for item in values):
                    merged = []
                    for item in values:
                        merged.extend(item)
                elif all(isinstance(item, dict) for item in values):
                    merged = {}
                    for item in values:
                        merged.update(item)
                else:
                    merged = values[-1]

                offset_map[term] = out_file.tell()
                line = json.dumps({term: merged}).encode("utf-8") + b"\n"
                out_file.write(line)

                line = files[i].readline()
                if line:
                    next_term, next_value = json.loads(line).popitem()
                    heapq.heappush(heap, (next_term, i, next_value))
    finally:
        for partial_file in files:
            partial_file.close()

        for path in paths:
            Path(path).unlink(missing_ok=True)

    offsets_path = os.path.join("jsonls/merged", file_name + ".offsets")
    with open(offsets_path, "wb") as offset_file:
        offset_file.write(json.dumps(offset_map).encode("utf-8") + b"\n")

    return out_path

def merge_lists(nested_lists) -> list:
    # k-way merges nested_lists
    return list(heapq.merge(*nested_lists))
    

def merge_indexes(paths, file_name) -> str:
    """
    merge multiple partial index files into a single index file.
    
    args:
        paths (list): list of paths to the partial index files.
        file_name (str): path to the output index file.
        
    returns:
        str: path to the merged index file.
    """
    os.makedirs("jsonls/merged", exist_ok=True)
    out_path = os.path.join("jsonls/merged", file_name + ".jsonl")
    
    files = [open(path, "rb") for path in paths]
    offset_map = {}
    
    try:
        # k-way merge
        
        # 1) use a min-heap to keep track of the smallest term across all files
        heap = []
        
        # initate the mini-heap with the first line from each file
        # O(k)
        for i, f in enumerate(files):
            line = f.readline()
            if line:
                term, postings = json.loads(line).popitem()
            
                # i keeps track of which file that term is from
                # O(log k) for each push
                heapq.heappush(heap, (term, postings, i)) 
            # refreshes smallest term in the next loop
        
        # 2) open the outfile to write the merged index
        with open(out_path, "wb") as out_file:
            # TODO combining postings for the same term
            # - same word may appear BUT look at fields (bolded, heading)
            while heap:
                # get the next smallest term from the heap
                term, postings, i = heapq.heappop(heap)
                
                # get all postings for the same term from all files
                all_postings = postings
                
                # check term in heap
                if heap and heap[0][0] == term:
                    # if the next term in the heap is the same, combine postings
                    while heap and heap[0][0] == term:
                        _, next_postings, j = heapq.heappop(heap)
                        all_postings.extend(next_postings)
                        
                        # add next line from the same file to the heap
                        line = files[j].readline()
                        if line:
                            next_term, next_postings = json.loads(line).popitem()    
                            heapq.heappush(heap, (next_term, next_postings, j))
                        
                
                # check term in files
                sorted_postings = get_all_postings(term, files, all_postings)
                # print(f"Writing term: {term} with postings: {sorted_postings}")
                
                # write the term and its postings to the output file
                offset_map[term] = out_file.tell()  # save the byte offset for the term
                line = json.dumps({term: sorted_postings}).encode("utf-8") + b"\n"
                out_file.write(line)
                # combinedTerms.add(term)
                
                # read the next line from the same file
                # - (if applicable) should read from where the last term was read in get_all_postings
                line = files[i].readline()
                
                if line:
                    next_term, next_postings = json.loads(line).popitem()    
                    heapq.heappush(heap, (next_term, next_postings, i))
       
    finally:
        for f in files:
            f.close()
            
            # deletes partial_indexes after merging
            Path(f.name).unlink(missing_ok=True)
    
    offsets_path = os.path.join("jsonls/merged", file_name + ".offsets")
    with open(offsets_path, "wb") as offset_file:
        offset_file.write(json.dumps(offset_map).encode() + b"\n")
    return out_path


"""
Let:
    k : num files
    m : lines per file before hitting term or greater term
    P : postings collected
Runtime: O (k + P log P)
"""
def get_all_postings(term, files, all_postings) -> list:
    """
    retrieve all postings for a given term from the list of files.
    
    args:
        term (str): the term to retrieve postings for.
        files (list): list of file objects to search for the term.
        all_postings (list): list to append postings to.
    returns:
        list: list of postings for the term.
    """
    
    for f in files:
        pos = f.tell() # save current position to rewind if the term does not match
        # TODO use seek (read offset from file)
        line = f.readline()
        if not line:
            break
        
        (next_term, next_postings), = json.loads(line).items()
        
        if next_term < term:
            # go to next line
            continue
        elif next_term > term:
            # rewind to the previous position if the term does not match
            f.seek(pos)
            continue
        elif next_term == term:
            next_term, next_postings = json.loads(line).popitem()
            all_postings.extend(next_postings)
    
    return sorted(all_postings, key=lambda p: p[0])  # sort by doc_id

            
# O (T)
def build_offset_map(terms, n) -> str:
    """
    build an offset map for the terms in the index.
    
    args:
        terms (dict): dictionary of terms and their offsets.
        n (int): the number of the partial index (used for naming the file).
    returns:
        nothing--creates a file on disk with the offset map.
    """
    # write a JSON line for each term with its offset in the postings file
    offset_path = os.path.join("jsonls/partials", f"offsets_{n}.jsonl")
    with open(offset_path, "wb") as of:
        for term, offset in terms.items():
            line = json.dumps({term: offset}).encode("utf-8") + b"\n"
            of.write(line)
    
    return offset_path
            
            
# O(T * P) = O (L) -- total postings
def load_index(index_path) -> dict:
    """
    load the index from a file.
    
    args:
        index_path (str): path to the index file.
    returns:
        dict: the loaded index as a dictionary.
    """
    index = {}
    with open(index_path, "rb") as f:
        for line in f:
            term, postings = json.loads(line).popitem()
            index[term] = postings
    return index


def merge_outlinks(paths: list[str], file_name: str = "outlinks") -> str:
    """
    Merge partial outlink JSONL files into one merged JSONL file.
    """
    os.makedirs("jsonls/merged", exist_ok=True)
    out_path = os.path.join("jsonls/merged", file_name + ".jsonl")

    with open(out_path, "wb") as out_file:
        for path in paths:
            with open(path, "rb") as partial_file:
                while chunk := partial_file.read(1024 * 1024):
                    out_file.write(chunk)

    for path in paths:
        Path(path).unlink(missing_ok=True)

    return out_path


def dump_outlinks(
    outlinks: dict[str , list[str]],
    n: int,
    doc_map: dict[int, str]
) -> str:
    """
    Write one source document's outlinks per JSONL record and return the path.
    """
    os.makedirs("jsonls/partials", exist_ok=True)
    outlinks_path = os.path.join("jsonls/partials", f"outlinks_{n}.jsonl")    

    with open(outlinks_path, "wb") as outlinks_file:
        id_links = id_outlinks(outlinks, doc_map)
        for doc_id, dest in sorted(id_links.items(), key=lambda item: str(item[0])):
            line = json.dumps({doc_id: list(dest)}).encode("utf-8") + b"\n"
            outlinks_file.write(line)
    return outlinks_path


def load_outlinks(path: str = OUTLINKS_PATH) -> dict[int, list[int]]:
    """
    Load a saved document-ID outlink graph from JSONL.
    """
    outlinks = {}
    with open(path, "rb") as outlinks_file:
        for line in outlinks_file:
            for doc_id, dests in json.loads(line).items():
                outlinks[int(doc_id)] = [int(dest) for dest in dests]
    return outlinks

def get_outlinks(
    doc_ids: Iterable[int],
    path: str
) -> dict[int, list[int]]:
    """Load outlinks for the requested documents, including dangling pages."""
    outlinks = load_outlinks(path)
    return {int(doc_id): outlinks.get(int(doc_id), []) for doc_id in doc_ids}