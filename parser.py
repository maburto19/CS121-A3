import sys
import nltk
import json
from nltk.stem import PorterStemmer
from pathlib import Path
from bs4 import BeautifulSoup
from glob import glob
from typing import Iterable, Mapping
from urllib.parse import urldefrag, urljoin, urlsplit, urlunsplit

IMPORTANT_TAGS = {"title": "title", "h1": "h1", "h2": "h2", "h3": "h3", "b": "bold", "strong": "bold"}
NOISE_TAGS = ['script', 'style'] # see these additional tages 'noscript', 'iframe', 'header', 'footer', 'nav', 'aside'
HTML_TAGS = ["html", "head", "body", "title", "h1", "h2", "h3", "p", "div","span", "a", "table", "section"] # asked AI to generate these HTML tags
STEMMER = PorterStemmer()


def tokenize(text):
    '''
    This function splits the input text into lowercase alphanumeric tokens
    Input: a str of characters 
    Ouput: a list of tokens

    # Time Complexity: O(n)
    # Each character in the input is is checked and appended 
    # to the output list only once.

    # Space: O(n)
    # the most space that this function takes is the length of the input, since we are only 
    # "creating" token from the words already in the input
    '''
    if not text:
        return []

    text = text.lower()
    tokenize_list = []
    current_alpha = ''

    for char in text:
        # skip over apostrophes
        if char in ("'", "’"):
            continue
        # checks if a current char is alpha numeric
        if char.isascii() and char.isalnum():
            current_alpha += char
        else:
            if current_alpha:
                tokenize_list.append(current_alpha)
                # 'reset' the current string back to empty
                current_alpha = ''
    
    if current_alpha:
        tokenize_list.append(current_alpha)

    return tokenize_list

def stem(word):
    '''
    This function returns the Porter stem of a word input
    '''
    return STEMMER.stem(word)

def analyze(text: str) -> list[str]:
    """
    Tokenize then
    """
    return [stem(token) for token in tokenize(text)]

def is_html(content: str) -> bool:
    """
    This function checks if the given content is HTML.

    Runtime: O(n) where n is the length nodes in an HTML tree
            - Soup takes O(n): because it has to parse the entire HTML content to create the tree
            - soup.find(): will take O(n) in the worse case, which would be that there is an html tag at the end.
                            best case here would be O(1) if the first tag is an HTML tag
            
            O(n) + O(n) = O(2n) ==> O(n)
            
    Space: O(n) where n is the total number of nodes in an HTML tree
    """
    soup = BeautifulSoup(content, "html.parser")
    return soup.find(HTML_TAGS) is not None


def parse_corpus(folder_path: str):
    """
    This function will parse through the corpus, it will go inside nested folders 
    and check whether or not there is a file. We don't specifically check for .json since
    the given corpus typically has the .json file as an object in a webstorm program.

    Runtime: O(m * n) where m is the number of files in the folder and n is the length of nodes in an HTML tree
            - glob takes O(m) where m is the number of files in the folder
            - function parse: O(n), explanation in that func

    Space: O(m * n), same explanation.
    """
    for jsonFile in glob(f"{folder_path}/**/*", recursive=True): # learned about glob from: https://www.reddit.com/r/learnpython/comments/l1fae2/how_to_iterate_through_json_files_in_folder_and/
        if not Path(jsonFile).is_file():
            continue   
        url, text, important_text, outlink_urls, title = parse(jsonFile)
        yield url, text, important_text, outlink_urls, title # make it a generator function, prevent overloading RAM

def parse(path: str) -> tuple[str, list[str], dict, list[str], str]:
    """
    This function will parse the given file, return empty if not HTML, parse the HTML with soup and
        1. remove noise (script and style)
        2. numbers the tokens to keep track of their position
        3. builds the extents as shown in slides lec 16

    Runtime: O(n) where n is the length of nodes in an HTML tree
            - read_file: O(n)
            - is_html: O(n)
            - get_important_text: O(n
            - remove_noise_tags: O(n)

            O(n) + O(n) + O(n) + O(n) = O(4n) ==> O(n)
    """
    url, html_content = read_file(path)
    
    if not html_content or "<" not in html_content:
        return url, [], {}, [], ""

    soup = BeautifulSoup(html_content, "lxml") # lxml tolerates broken HTMLs
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    outlink_urls = extract_outlink_urls(soup, url) # build the page directions for page_rank
    remove_noise_tags(soup)
    tokens, ranges = get_important_text(soup)
    important_text = build_extents(ranges)

    return url, tokens, important_text, outlink_urls, title


def extract_outlink_urls(soup: BeautifulSoup, page_url: str) -> list[str]:
    """Return unique, absolute URLs linked from this page."""
    base_tag = soup.find("base", href=True)
    try:
        base_url = urljoin(page_url, base_tag["href"]) 
    except:
        base_url = page_url

    url = []
    for anchor in soup.find_all("a", href=True):
        try:
            url.append(urljoin(base_url, anchor["href"]))
        except:
            continue
    return list(dict.fromkeys(url))


def read_file(file_path: str) -> tuple[str, str]:
    """
    This function will read the given file and return its content. So it should expect a specifc page.
    Runtime: O(n) where n is the length of the file
    """
    try:  # source to handle encoding errors: https://johnlekberg.com/blog/2020-04-03-codec-errors.html
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f: 
            data = json.load(f) # converts JSON -> dict TODO: ASK IF WE SHOULD READ LINE BY LINE SINC
            #for line in f:
            #   data = json.loads(line.strip()) 
        if not isinstance(data, dict): # if json is not a dict, return empty string
            return "", ""
    
        url = data.get('url', '')
        content = data.get('content', '')
        return (urldefrag(url).url if isinstance(url, str) else ""), content
    
    except (OSError, json.JSONDecodeError, UnicodeDecodeError) as e:
        print(f"Error reading file {file_path}: {e}")
        return "",""


def get_important_text(soup: BeautifulSoup) -> tuple[list[str], dict]:
    """
    This function will collect the positions of the important text by
    parsning to every text node in the html content (only text inside <title> or <body>),
    then it tokenizes each text node and gives each token a position

    Runtime: O(n) where n is the length of nodes in an HTML tree
            - soup.find_all() takes O(n) as it iterates all the nodes in the HTML tree
            - element.get_text() takes O(n), same explanation

            O(n) + O(n) = O(2n) ==> O(n)
    """
    words = []
    tokens = []
    ranges = {}

    wanted = set()
    for root in soup.find_all(["title", "body"]):
        for string in root.strings:
            wanted.add(id(string))

    for string in soup.strings:
        # source: https://www.tutorialspoint.com/beautiful_soup/beautiful_soup_find_parents_method.htm
        if id(string) not in wanted:
            continue # skip strings that are not in title or body to avoid parsing noise, so <head> will be skipped
        
        words = analyze(str(string))
        if not words:
            continue
        
        first = len(tokens) + 1  # the first token of this text gets this position
        tokens.extend(words) # add words to the list of tokens
        last = len(tokens) # the last token of this text
        extend_ranges(string, first, last, ranges)
        
    return tokens, ranges

def extend_ranges(string, first: int, last: int, ranges: dict) -> None:
    """
    Slides say that each word should hold the position of important tags around it.

    This function will climb from a text node to the root, for each important tag it finds
    it will either start a new range or extend the existing range to the last position of this text

    Example:
        string: <h1>Fish <b>tropical</b> guide</h1>
        first: 0
        last: 4
        ranges = {} empty dictionary

        if the string's parent have an important tag, then we will add the range to the dictoinary

        if tag has not been added then create key, value will be a list [field, first_int_position, last]

        in place changes so no need to return anything
    """
    # Source: tutorialspoint.com/beautiful_soup/beautiful_soup_parents_property.htm
    # with beautiful soup you can use .parents  to get the parents of an important tag
    for ancestor in string.parents: # checks if the ancestor of the current tag is important or not, so <h1>Fish <b>tropical</b> guide</h1> catches both b and h1
        if ancestor.name not in IMPORTANT_TAGS:
            continue

        if id(ancestor) not in ranges: # if this is the first text inside this tag: the extent starts here
            # example: ranges = {140219845120: ["bold", 1, 2]}
            ranges[id(ancestor)] = [IMPORTANT_TAGS[ancestor.name], first, last]
        else:
            # a later text inside the same tag: the extent grows to here
            ranges[id(ancestor)][2] = last
            # Example: ranges = { 140219845120: ["bold", 1, 2], 140219845888: ["bold", 5, 6] }

def build_extents(ranges: dict) -> dict:
    """
    So we receive a dictionary of ranges in this format: ranges = {101: ["title", 1, 2], 202: ["h1", 3, 5], 303: ["bold", 4, 4]}

    To build the extent list we need to change the ancestor tag id to the field name
    to get this structure:  {field: sorted [(start, end), ...]} for one page.

    The indexer adds the doc_id later, so this parser output does not include it.

    """
    extents = {}
    for field, start, end in ranges.values(): # {id : [field, start, end]}
        extents.setdefault(field, []).append((start, end)) # {"field": [(start, end), ...] }
    
    for field in extents:
        extents[field].sort() # sort to ensure position start from first ones to last ones

    # important for the scoring function!!

    # return example{"title": [(1, 2)], "h1": [(3, 5)], "bold": [(4, 4), (9, 9)] }
    return extents 



def remove_noise_tags(soup: BeautifulSoup) -> None:
    """
    This function will remove the noise tags from the given soup object

    Runtime: O(n) where n is the length of nodes in an HTML tree
            - soup.find_all(): O(n)
            - tag.decompose(): O(n) 
    """
    try:
        for tag in soup(NOISE_TAGS):
            tag.decompose()  # remove noise tags / clean up tree
    # Source: https://stackoverflow.com/questions/73697849/beautiful-soup-how-to-get-visible-text
        #result = soup.body.get_text(' ', strip=True) # Get visible text and need to remove additional spaces and newlines
    except Exception as e:
        print(f"Error occurred while removing noise tags: {e}")



# used in ranking.py

def normalize_url(url: str) -> str:
    parsed = urlsplit(url.strip())
    return urlunsplit((
        parsed.scheme.lower(),
        parsed.netloc.lower(),
        parsed.path.rstrip("/"),
        parsed.query,
        "",
    ))

def id_outlinks(
    links_by_url: dict[str , list[str]],
    doc_map: dict[int, str],
) -> dict[int, list[int]]:
    """
    Convert parsed page-to-URL links into {source_doc_id: [destination_doc_id]}.
    """
    
    url_to_id = {
        normalize_url(url): int(doc_id)
        for doc_id, url in doc_map.items()
    }
    outlinks = {doc_id: set() for doc_id in url_to_id.values()}

    for src_url, dest_url in links_by_url.items():
        source_id = url_to_id.get(normalize_url(src_url))
        if source_id is None:
            continue

        for dst_url in dest_url:
            dest_id = url_to_id.get(normalize_url(dst_url))
            if dest_id is not None:
                outlinks[source_id].add(dest_id)

    return {
        doc_id: sorted(dest)
        for doc_id, dest in outlinks.items()
    }

def link_urls(outlink_partials: list[str]) -> dict[str, [str]]:
    linked = {}
    for outlink_partial in outlink_partials:
        with open(outlink_partial, "rb") as outlink_file:
            for line in outlink_file:
                src_url, dests = next(iter(json.loads(line).items()))
                linked[src_url] = dests
    return linked

