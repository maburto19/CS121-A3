from parser import tokenize, stem, analyze

def query_parse(query):
    q = tokenize(query)
    stems = [stem(w) for w in q]
    nots = []
    phrase = [] #final parsed version of the query
    grouping = [] #allows ors to get grouped together 
    i = 0
    n = len(stems)
    not_flag = False
    while i < n:
        s = stems[i]
        #print(f"current term {s}")
        if s == "not" and i + 1 < n:
            nots.append(stems[i + 1]); i += 1
            not_flag = True

        elif s == "or":
            not_flag = False
            if grouping:
                phrase.append(tuple(grouping))
                grouping = []
            i += 1
            
            continue

        elif s == "and":
            i += 1
            continue

        else:
            if not_flag == True:
                nots.append(s)
                #print(s)
            else:
                grouping.append(s)

        i += 1

    if grouping:
        phrase.append(tuple(grouping))
    #print(f'joined phrases: {phrase}')
    #print(f'not words: {nots}')
    return phrase, nots
    #return [stem(w) for w in q] #returns a list of all the tokens without duplicates
    #each word returned is separated by an imaginary and 
def flatten_phrase(query):
    phrases = []
    for q in query:
        phrases.append(list(q))
    return phrases
'''
def and_posting(reader, terms, ):
    # TODO Clean up this function and add time comp
    #load reader lists here
    answers = []
    if not terms: #case 1 theres no terms at all just return empty
        return []

    docs = []

    for term in terms:
        ids = reader(term)
        if not ids:
            return [] #if there arent any ids associated that means one term is missing then just return empty
        docs.append(ids) # assuming docs is a list[list[int]] and ordered based on whats returned in terms
    #print(docs)
    docs.sort(key=len)
    answers = set(docs[0])
    if len(terms) == 1: #case 2 theres only 1 term in that case just return a list of all its doc appearance
        return answers

    if len(terms) == 2: #case 3 theres only 2 terms so no need to get into the other loop
        return answers & set(docs[1])

    for doc in docs[1:]:#last case no if statement cuz it catches anything > 2 but basically checks where the remaining docs pop up
        answers = answers & set(doc)

    return sorted(answers)
'''



