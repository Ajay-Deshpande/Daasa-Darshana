CREATE TABLE IF NOT EXISTS song_lyrics (
    song_id ,
    en_lyrics TEXT,
    trnslit_en_title_ind BOOLEAN,
    kn_lyrics TEXT,
    trnslit_kn_title_ind BOOLEAN,
    source TEXT,
    song_lyrics_url TEXT,
    FOREIGN KEY (song_id) REFERENCES song_index(song_id)
);