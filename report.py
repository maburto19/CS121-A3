import json, os

"""
Let:
    T : total distinct terms across files
    D : num of docs
    L : total length of offset files
"""

# O (T + D)
def get_report(index_path, docs_path, offsets_path) -> dict:
    """
    generate a report of the index statistics.
    
    args:
        index_path (str): path to the index file.
        docs_path (str): path to the documents file.
        offsets_path (str): path to the offsets file.
        
    returns:
        dict: dictionary containing the report statistics.
    """
    
    # reading as binary to avoid encoding issues
    with open(offsets_path, "rb") as offset_file:
        offsets = json.load(offset_file)
    
    with open(docs_path, "rb") as docs_file:
        docs_data = json.load(docs_file)
    docs = docs_data.get("docs", docs_data)
    
    numIndexedDocs = len(docs)
    numUniqueWords = len(offsets)
    totalSizeKB = os.path.getsize(index_path) / 1024  # size
    
    return {"indexes": numIndexedDocs, "uniqueWords": numUniqueWords, "totalSizeKB": totalSizeKB}

# O(1)
def print_report(report: dict) -> None:
    """
    print the report statistics in a readable format.
    
    args:
        report (dict): dictionary containing the report statistics.
    """
    print(f"\nIndex Report:")
    print(f"Number of Indexed Documents: {report['indexes']}")
    print(f"Number of Unique Words: {report['uniqueWords']}")
    print(f"Total Size of Index (KB): {report['totalSizeKB']:.2f}")