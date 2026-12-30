import re
from typing import Any
import requests

def setup_song_index_db():
    """
    """
    import os
    import requests
    from dotenv import load_dotenv

    load_dotenv()
    
    OWNER = os.environ.get("GIT_USERNAME")
    REPO = os.environ.get("GIT_WORK_REPO")
    WORKFLOW_FILE = os.environ.get("GIT_WORKFLOW_FILE")
    TOKEN = os.environ.get("GIT_PAT_TOKEN")

    url = f"https://api.github.com/repos/{OWNER}/{REPO}/actions/workflows/{WORKFLOW_FILE}/dispatches"
    
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {TOKEN}",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    payload = {
        "ref": "main",
        "inputs": {"source": "all"},
    }

    resp = requests.post(url, headers=headers, json=payload, timeout=15)
    resp.raise_for_status()
    print("Triggered workflow (HTTP 204).")

def transliterate_kn_to_optitrans(text: str) -> str:
    """Transliterate Kannada text to OPTITRANS notation.

    Args:
        text: Kannada text to transliterate.

    Returns:
        Text in OPTITRANS notation.
    """
    from indic_transliteration import sanscript
    from indic_transliteration.sanscript import transliterate as to_en_transliterate

    return to_en_transliterate(text, sanscript.KANNADA, sanscript.OPTITRANS)


def transliterate_en_to_kn(text: str, max_suggestions: int = 1) -> str:
    """Convert Latin-script text to Kannada suggestions.

    Args:
        text: English text to transliterate.
        max_suggestions: Maximum number of suggestions to return.

    Returns:
        The first Kannada transliteration suggestion.
    """
    from google.transliteration import transliterate_word as to_kn_transliterate
    return to_kn_transliterate(text, lang_code="kn", max_suggestions=max_suggestions)[0]

def detect_lang(text: str) -> str:
    """Detect whether text contains Kannada script.

    Args:
        text: Text to inspect.

    Returns:
        "kn" for Kannada text or "en" otherwise.
    """
    
    kannada_re: re.Pattern[str] = re.compile(r"[\u0C80-\u0CFF]")
    return "kn" if kannada_re.search(text) else "en"

def normalize_text(text: str, *, collapse_whitespace: bool = True) -> str:
    """Normalize text to NFC, optionally collapsing whitespace.

    Args:
        text: The text to normalize.
        collapse_whitespace: Whether to collapse consecutive whitespace.

    Returns:
        An NFC-normalized string with the requested whitespace handling.
    """
    import unicodedata

    normalized = unicodedata.normalize("NFC", text)
    if collapse_whitespace:
        return " ".join(normalized.split())
    return normalized.strip()

def get_lyrics_madhwa_festivals(url: str) -> dict:
    """Fetch Kannada and English lyrics from a Madhwa Festivals page.

    Args:
        url: URL of the Madhwa Festivals page containing lyrics.

    Returns:
        A dictionary containing 
            en_lyrics: English lyrics
            trnslit_en_title_ind: Whether the english lyrics is a result of transliterating kannada lyrics
            kn_lyrics: Kannada lyrics
            trnslit_kn_title_ind: Whether the kannada lyrics is a result of transliterating english lyrics
    """
    from bs4 import BeautifulSoup

    response: requests.Response = requests.get(url)
    response.raise_for_status()

    soup: BeautifulSoup = BeautifulSoup(response.content, "html.parser")

    lyrics_container = soup.find("div", class_= "entry-content")
    
    result = {}
    kannada_lyrics: str = ""
    english_lyrics: str = ""

    for p in lyrics_container.find_all("p"):
        lyrics_text: str = p.get_text(strip=True)
        if detect_lang(lyrics_text) == "kn":
            kannada_lyrics += lyrics_text + "\n"
        else:
            english_lyrics += lyrics_text + "\n"
    
    if kannada_lyrics:
        result['kn_lyrics'] = normalize_text(kannada_lyrics, collapse_whitespace=False)
        result['trnslit_kn_title_ind'] = False
        if not english_lyrics:
            result['en_lyrics'] = transliterate_kn_to_optitrans(kannada_lyrics)
            result['trnslit_en_title_ind'] = True

    if english_lyrics:
        result['en_lyrics'] = english_lyrics
        result['trnslit_en_title_ind'] = False
        if not kannada_lyrics:
            result['kn_lyrics'] = normalize_text(transliterate_en_to_kn(english_lyrics), collapse_whitespace=False)
            result['trnslit_kn_title_ind'] = True

    return result

def get_lyrics_dasasahitya(url: str) -> dict:
    """Download an image, run Kannada OCR, and return normalized lyrics.

    Args:
        url: URL of the source image.

    Returns:
        
    Returns:
        A dictionary containing 
            en_lyrics: English lyrics
            trnslit_en_title_ind: Whether the english lyrics is a result of transliterating kannada lyrics
            kn_lyrics: Kannada lyrics
            trnslit_kn_title_ind: Whether the kannada lyrics is a result of transliterating english lyrics
    """
    import easyocr
    
    def n_column_lyrics_order(results: list[Any]) -> str:
        """Combine EasyOCR paragraph results in natural left-to-right column order.

        Args:
            results: EasyOCR result groups containing bounding boxes and text.

        Returns:
            The detected text joined into paragraphs.
        """
        import numpy as np
        order = np.argsort([b[0][0][0] for b in results])
        xs = np.array([results[i][0][0][0] for i in order])
        cuts = np.where(np.diff(xs) > np.percentile(np.diff(xs), 75) * 2)[0] + 1
        texts = [sorted((results[i] for i in grp), key=lambda x: x[0][0][1]) for grp in np.split(order, cuts)]
        return "\n\n".join(["\n".join([line[1] for line in para]) for para in texts])


    reader: easyocr.Reader = easyocr.Reader(["kn"])
    with requests.get(url) as resp:
        resp.raise_for_status()
        results: list[Any] = reader.readtext(resp.content, paragraph=True, decoder="greedy")

    result = {}

    lyrics: str = n_column_lyrics_order(results)
    lyrics = re.sub(r"[\s]*[_-][\s]*", "", lyrics)
    lyrics_lang = detect_lang(lyrics)
    if lyrics_lang == 'kn':
        result['kn_lyrics'] = normalize_text(lyrics, collapse_whitespace=False)
        result['trnslit_kn_title_ind'] = False
        result['en_lyrics'] = transliterate_kn_to_optitrans(lyrics)
        result['trnslit_en_title_ind'] = True

    elif lyrics_lang == 'en':
        result['en_lyrics'] = lyrics
        result['trnslit_en_title_ind'] = False
        result['kn_lyrics'] = normalize_text(transliterate_en_to_kn(lyrics), collapse_whitespace=False)
        result['trnslit_kn_title_ind'] = True

    return result

def get_lyrics_from_url(url: str) -> dict:
    """
    Routes getting lyrics task to the appropriate function

    Args:
        url: Accepts a url having madhwafestivals or dasasahitya domains
    
    Returns:
        A dictionary containing 
            en_lyrics: English lyrics
            trnslit_en_title_ind: Whether the english lyrics is a result of transliterating kannada lyrics
            kn_lyrics: Kannada lyrics
            trnslit_kn_title_ind: Whether the kannada lyrics is a result of transliterating english lyrics
            source: domain from which the lyrics was obtained
    """
    if 'madhwafestivals' in url:
        result = get_lyrics_madhwa_festivals(url)
        if result:
            result['source'] = 'madhwafestivals'
    elif 'dasasahitya' in url:
        result = get_lyrics_dasasahitya(url)
        if result:
            result['source'] = 'dasasahitya'


