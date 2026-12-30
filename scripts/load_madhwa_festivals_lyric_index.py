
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
    result['kn_title'] = result['english_title'].apply(transliterate_en_to_kn)
    result['trnslit_kn_title_ind'] = True
    result['source'] = 'Madhwa Festivals'
    return result[['en_title', 'trnslit_en_title_ind', 'kn_title', 'trnslit_kn_title_ind', 'song_lyrics_url', 'source']]

if __name__ == '__main__':
    from utils import transliterate_en_to_kn
    import pandas as pd
    url = "https://madhwafestivals.com/2017/04/15/index-dasara-padagalu-lyrics/"
    load_madhwa_festivals_index(url)