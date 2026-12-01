import time
from flask import Flask, render_template, request

from reader import IndexReader
from parser import analyze
from storage import get_outlinks
from ranking import page_rank
from indexer import DocIndexer
import search as engine

app = Flask(__name__)
state = {} 


@app.route("/", methods=["GET"])
def index():
    query = request.args.get("q", "").strip()
    results, elapsed_ms = None, None
    if query:
        start = time.perf_counter()
        results = engine.web_search(
            state["reader"], state["doc_indexer"],
            state["outlinks"], state["page_ranks"], query,
        )
        elapsed_ms = (time.perf_counter() - start) * 1000
    return render_template("index.html", query=query, results=results, elapsed_ms=elapsed_ms)


def run():
    doc_indexer = DocIndexer.load(engine.DOC_MAP_PATH)
    doc_ids = set(doc_indexer.docs)
    outlinks = get_outlinks(doc_ids, engine.OUTLINKS_PATH)
    page_ranks = page_rank(outlinks, doc_ids)

    with IndexReader(engine.INDEX_PATH, engine.EXTENTS_PATH, engine.INDEX_OFFSETS_PATH, engine.EXTENTS_OFFSETS_PATH) as reader:
        state.update(reader=reader, doc_indexer=doc_indexer, outlinks=outlinks, page_ranks=page_ranks)
        
        app.run(debug=False, use_reloader=False, threaded=False)