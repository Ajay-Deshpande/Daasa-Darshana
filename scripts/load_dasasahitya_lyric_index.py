def load_dasa_sahitya_index(url: str) -> pd.DataFrame:
    """
    Load the Dasasahitya.net RSS feed for dasara-padagalu lyrics.

    Args:
        url: URL of the Dasasahitya's RSS Feed.

    Returns:
        A six-column DataFrame with 
            en_title, 
            trnslit_en_title_ind (is the english title a transliteration of kannada title),  and 
            kn_title, 
            trnslit_kn_title_ind (is the kannada title a transliteration of english title), 
            song_lyrics_url,
            source

    """
    from bs4 import XMLParsedAsHTMLWarning, BeautifulSoup
    import warnings
    import requests

    warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

    response: requests.Response = requests.get(url)
    response.raise_for_status()

    songs = []
    soup: BeautifulSoup = BeautifulSoup(response.content, "xml")
    for parts in soup.find_all("content:encoded"):
        song_list = BeautifulSoup(parts.get_text(), "html.parser")
        for song in song_list.find_all("li"):
            english_title, kn_title, song_lyrics_url = "", "", ""
            trnslit_en_title_ind, trnslit_kn_title_ind = False, False
            anchors = song.find_all('a', string='Lyrics')
            song_lyrics_url = anchors[0].get('href') if anchors else None
            if not song_lyrics_url:
                continue

            titles = song.find_all(string=True, recursive=True, limit=2)
            if titles:
                for title in titles:
                    if detect_lang(title) == 'en':
                        english_title = title.replace('(', '').strip()
                    elif detect_lang(title) == 'kn':
                        kn_title = title.replace('(', '').strip()
            if not english_title and not kn_title:
                continue
            elif not kn_title:
                kn_title = transliterate_en_to_kn(english_title)
                trnslit_kn_title_ind = True
            elif not english_title:
                english_title = transliterate_kn_to_optitrans(kn_title)
                trnslit_en_title_ind = True
            songs.append((english_title, trnslit_en_title_ind, kn_title, trnslit_kn_title_ind, song_lyrics_url))
    songs = pd.DataFrame(songs, columns = ['en_title', 'trnslit_en_title_ind', 'kn_title', 'trnslit_kn_title_ind', 'song_lyrics_url'])
    songs['source'] = 'Dasasahitya'
    return songs[['en_title', 'trnslit_en_title_ind', 'kn_title', 'trnslit_kn_title_ind', 'song_lyrics_url', 'source']]


if __name__ == '__main__':
    from utils import transliterate_en_to_kn, transliterate_kn_to_optitrans, detect_lang
    import pandas as pd
    url = "https://dasasahitya.net/feed/"
    load_dasa_sahitya_index(url)