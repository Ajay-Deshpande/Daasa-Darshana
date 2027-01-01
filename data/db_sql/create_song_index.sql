CREATE TABLE IF NOT EXISTS songs_index (
    song_id INTEGER PRIMARY KEY AUTOINCREMENT,
    en_title TEXT,
    trnslit_en_title_ind BOOLEAN,
    kn_title TEXT,
    trnslit_kn_title_ind BOOLEAN,
    song_lyrics_url TEXT,
    source TEXT
);
