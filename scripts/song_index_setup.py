def setup_song_index_db():
    """
    """
    import os
    import requests
    from dotenv import load_dotenv

    load_dotenv(override=True)
    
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
        "ref": "master",
        "inputs": {"web_source": 'madhwafestivals, dasasahitya'}
    }

    resp = requests.post(url, headers=headers, json=payload, timeout=15)
    print(resp.text)
    resp.raise_for_status()
    print("Triggered workflow (HTTP 204).")

if __name__ == "__main__":
    setup_song_index_db()