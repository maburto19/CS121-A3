import json
import os
from Posting import Posting


class IndexReader:
    """
    Will read the postings from the merged index files on the disk one word at a time

    offset loaded into memory
    postings stay on disk (read only when term is looked up)
    """
    def __init__(
        self,
        index_path,
        extents_path,
        word_offsets_path=None,
        extent_offsets_path=None,
    ):
        if word_offsets_path is None:
            word_offsets_path = os.path.splitext(index_path)[0] + ".offsets"
        if extent_offsets_path is None:
            extent_offsets_path = os.path.splitext(extents_path)[0] + ".offsets"

        self.word_offsets = self.load_offsets(word_offsets_path)
        self.extent_offsets = self.load_offsets(extent_offsets_path)

        self.word_file = open(index_path, "rb")
        self.extent_file = open(extents_path, "rb")
        self.field_cache = {}
        # why open? so each lookup we can call seek to readline

    
    def close(self) -> None:
        self.word_file.close()
        self.extent_file.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
    
    @staticmethod
    def load_offsets(offsets_path):
        """
        This function returns the term or field offset
        """
        with open(offsets_path, "rb") as f:
            return json.load(f)  

    @staticmethod
    def read(file, offsets, key):
        """
        This function will read at the disk level
     
        and return the raw rows [[doc_id, ...], ...] for key
        """
        if key not in offsets:
            return []
        # source: https://stackoverflow.com/questions/11696472/seek-function
        file.seek(offsets[key]) # 
        i, rows = json.loads(file.readline()).popitem()
        return rows
    
    def get_postings(self, term: str) -> list:
        """
        Postings for a word, one per doc, in doc_id order.
        Empty list if the word is not in the index.
        """
        posting_lst = []
        for row in self.read(self.word_file, self.word_offsets, term):
            posting_lst.append(Posting.from_list(row))
        return posting_lst

    def get_field_postings(self, field: str) -> list:
        """
        Postings for a tag such as "title". Empty list if the tag never appears.
        """
        field_postings = []
        for doc_id, spans in self.read(self.extent_file, self.extent_offsets, field):
            field_postings.append((doc_id, [tuple(s) for s in spans]))
        return field_postings
    
    
    def get_field_positions(self, field:str)->dict:
        if field not in self.field_cache:
            self.field_cache[field] = dict(self.get_field_postings(field))
        return self.field_cache[field]


    def get_doc_id(self, term: str) -> list: 
        # generated this but basically returns 
        # list of the doc ids without loading all the other tuple in 
        doc_id_lst = []
        for row in self.read(self.word_file, self.word_offsets, term):
            doc_id_lst.append(row[0])

        return doc_id_lst