import shutil

import git

from app.config import settings


def clone_or_pull() -> dict:
    repo_path = settings.LOCAL_REPO_PATH
    git_dir = repo_path / ".git"

    if not git_dir.exists():
        if repo_path.exists():
            shutil.rmtree(repo_path)
        repo_path.mkdir(parents=True, exist_ok=True)
        url = _build_url()
        repo = git.Repo.clone_from(url, str(repo_path), branch=settings.GITHUB_BRANCH)
        return {"status": "cloned", "commit": repo.head.commit.hexsha}

    repo = git.Repo(str(repo_path))
    origin = repo.remotes.origin

    if settings.GITHUB_TOKEN:
        origin.set_url(_build_url())

    origin.pull(settings.GITHUB_BRANCH)
    return {"status": "pulled", "commit": repo.head.commit.hexsha}


def _build_url() -> str:
    url = settings.GITHUB_REPO_URL
    if settings.GITHUB_TOKEN and url.startswith("https://"):
        url = url.replace("https://", f"https://x-access-token:{settings.GITHUB_TOKEN}@")
    return url
