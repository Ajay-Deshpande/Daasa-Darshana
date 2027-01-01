from scripts.song_utils import transliterate_en_to_kn, transliterate_kn_to_optitrans, detect_lang
import pandas as pd

def load_madhwa_festivals_index(url: str) -> pd.DataFrame:
    """
    Load the Madhwa Festivals dasara-padagalu index table.

    Args:
        url: URL of the Madhwa Festival's index page.

    Returns:
        A six-column DataFrame with 
            en_title, 
            trnslit_en_title_ind (is the english title a transliteration of kannada title),  and 
            kn_title, 
            trnslit_kn_title_ind (is the kannada title a transliteration of english title), 
            song_lyrics_url,
            source
    """
    df: list[pd.DataFrame] = pd.read_html(url, header=0, extract_links="all")
    result: pd.DataFrame = df[0]
    result = result.iloc[:, 1].apply(pd.Series)
    result.columns = ["en_title", "song_lyrics_url"]
    result['trnslit_en_title_ind'] = False
    result['kn_title'] = result['en_title'].apply(transliterate_en_to_kn)
    result['trnslit_kn_title_ind'] = True
    result['source'] = 'Madhwa Festivals'
    return result[['en_title', 'trnslit_en_title_ind', 'kn_title', 'trnslit_kn_title_ind', 'song_lyrics_url', 'source']]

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
    from tqdm import tqdm

    warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

    response: requests.Response = requests.get(url)
    response.raise_for_status()

    songs = []
    soup: BeautifulSoup = BeautifulSoup(response.content, "xml")
    for parts in soup.find_all("content:encoded"):
        song_list = BeautifulSoup(parts.get_text(), "html.parser")
        for song in tqdm(song_list.find_all("li")):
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

def load_song_index() -> str:
    df = pd.DataFrame()
    url = "https://dasasahitya.net/feed/"
    temp = load_dasa_sahitya_index(url)
    df = pd.concat([df, temp])
    print(df.shape)
    url = "https://madhwafestivals.com/2017/04/15/index-dasara-padagalu-lyrics/"
    temp = load_madhwa_festivals_index(url)
    df = pd.concat([df, temp])

    from scripts.db_utils import insert_records, get_or_create_database, query_d1

    db = get_or_create_database(os.environ.get('SONG_DB'))
    with open('data/db_sql/schema_song_index_table.sql', 'r') as f:
        query_d1(db, f.read())
    try:
        import traceback
        insert_records(db, os.environ.get('SONG_INDEX_TABLE'), df)
    except Exception as e:
        print(traceback.print_exc(), end='-'*6 + '\n')
        print(f"Error occurred while inserting songs index: {e}")

    print(df.shape[0], "songs loaded from Madhwa Festivals and Dasasahitya.net")
    return "Success"

if __name__ == '__main__':
    import os
    from dotenv import load_dotenv
    
    load_dotenv(override=True)
    print(os.environ.get("CLOUDFLARE_DB_TOKEN", "abcdefghijklmnopqr")[4:-4])
    load_song_index()
