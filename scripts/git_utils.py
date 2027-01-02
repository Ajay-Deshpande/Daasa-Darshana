def setup_song_index_db():
    """
    Dispatch the GitHub Actions workflow that builds the song index.

    Loads environment variables from `.env` with override enabled, then
    dispatches the configured workflow on the `master` ref.

    Requires `GIT_USERNAME`, `GIT_WORK_REPO`, `GIT_WORKFLOW_FILE`, and
    `GIT_PAT_TOKEN` to be configured.

    Returns:
        The workflow run ID from the dispatch response, or None if absent.

    Raises:
        Exception: If the dispatch request fails or returns
            an unsuccessful HTTP status.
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
        "X-GitHub-Api-Version": "2026-03-10",
    }
    payload = {
        "ref": "master",
        "inputs": {"web_source": 'madhwafestivals, dasasahitya'},
        "return_run_details": True
    }

    resp = requests.post(url, headers=headers, json=payload, timeout=15)
    try:
        resp.raise_for_status()
    except Exception as e:
        print(resp.text)
        raise e

    print("Triggered workflow (HTTP 204).")
    return resp.json().get("workflow_run_id", None)

def get_workflow_run_status(run_id: int) -> tuple[str, str]:
    """
    Get the status and conclusion of a GitHub Actions workflow run.

    Loads environment variables from `.env` with override enabled and queries
    the configured repository for the specified run.

    Args:
        run_id: GitHub Actions workflow run ID.

    Returns:
        A tuple containing the run status and conclusion. The conclusion is
        None while the run has no conclusion; missing fields use "unknown".

    Requires `GIT_USERNAME`, `GIT_WORK_REPO`, and `GIT_PAT_TOKEN` to be
    configured.

    Raises:
        Exception: If the request fails or returns an
            unsuccessful HTTP status.
    """
    import os
    import requests
    from dotenv import load_dotenv

    load_dotenv(override=True)
    
    OWNER = os.environ.get("GIT_USERNAME")
    REPO = os.environ.get("GIT_WORK_REPO")
    TOKEN = os.environ.get("GIT_PAT_TOKEN")

    url = f"https://api.github.com/repos/{OWNER}/{REPO}/actions/runs/{run_id}"
    
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {TOKEN}",
        "X-GitHub-Api-Version": "2026-03-10",
    }

    resp = requests.get(url, headers=headers, timeout=15)
    try:
        resp.raise_for_status()
    except Exception as e:
        print(resp.text)
        raise e
    data = resp.json()
    return data.get("status", "unknown"), data.get("conclusion", "unknown")