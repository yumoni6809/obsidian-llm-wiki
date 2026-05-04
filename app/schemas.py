from pydantic import BaseModel


class SearchRequest(BaseModel):
    query: str
    top_k: int = 5


class SearchItem(BaseModel):
    title: str
    source_path: str
    wiki_path: str
    snippet: str


class SearchResponse(BaseModel):
    query: str
    results: list[SearchItem]


class PageRequest(BaseModel):
    wiki_path: str


class PageResponse(BaseModel):
    wiki_path: str
    content: str


class SyncResponse(BaseModel):
    status: str
    git: dict
    files_total: int
    files_changed: int
    wiki_generated: int
    errors: list[str]


class HealthResponse(BaseModel):
    status: str = "ok"
