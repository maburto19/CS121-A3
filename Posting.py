class Posting:
    """
    index["fish"] == [
    Posting(7, [2, 7]),  # appears twice on file, so tf would be the length of the list
    Posting(8, [4]),     
    ]
    """
    #https://stackoverflow.com/questions/472000/usage-of-slots?__cf_chl_tk=8plxPjXl7ImNKyRLVbYb1AzpIOxswQfu_U8zXc7I8OY-1793845429-1.0.1.1-RKu2h7FPDedKJESq299ca20A9q_hbfP_hPB6FdyFn94 
    __slots__ = ("doc_id", "positions", "fields") #used slots because it is more memory efficient 

    def __init__(self, doc_id, positions=None, fields=None):
        self.doc_id = doc_id
        self.positions = positions if positions is not None else []
        self.fields = fields or {}

    @property
    def tf(self) -> int:
        """
        Can't initialize in init since the value will be constantly changing
        """
        return len(self.positions) # one position per occurrence, so the count is the tf


    def to_list(self):
        row = [self.doc_id, list(self.positions)]
        if self.fields:
            row.append(self.fields)
        return row

    @classmethod
    def from_list(cls, row):
        fields = {}
        if len(row) > 2:
            for f, spans in row[2].items():
                span_list = []
                for s in spans:
                    span_list.append(tuple(s))
                fields[f] = span_list

        return cls(row[0], list(row[1]), fields)
