# CS121Assignment3
# Mia Desiree Aburto: 12216719
# Chidubem Henry Adinna : 77304462
# Luqi Chen: 69278864 
# Viviana Salazar: 73966387

Instructions on row to run:

1. BUILDING THE INDEX
    python main.py build [DEV FILE PATH]

    To write the indexes, run the command above and
    input the path of the corpus folder.

2. SEARCH WITH UI (web)
    python main.py

    To open the web UI, run the command then open http://127.0.0.1:5000 in a web browser.

3. SEARCH ON COMMAND LINE:
    python main.py cmd


SEARCH SPEED IMPROVEMENTS
- First version: over 1200 ms per query
- After optimization: about 10 ms for short queries on 
                      the full DEV corpus.
- Fix: We made the page skip more strict by imporving our
       duplicate detection and low-value page filtering

RANKING PARAMETERS
- First version: our results per query were random
- After optimization: We were able to get more relevant searches
- Fix: We used the default scoring values to help us create a 
       score for our ranking system.
