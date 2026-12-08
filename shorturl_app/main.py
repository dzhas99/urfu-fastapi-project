import os
import secrets
import sqlite3
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, HttpUrl, Field, field_validator


class URLInput(BaseModel):
    url: str = Field(min_length=1, max_length=2083)

    @field_validator("url")
    @classmethod
    def valid_http_url(cls, value: str) -> str:
        value = value.strip()
        HttpUrl(value)
        return value


class LinkInfo(BaseModel):
    short_id: str
    full_url: str


class ShortLink(LinkInfo):
    short_url: str


def create_app(data_dir: Path | str | None = None) -> FastAPI:
    data = Path(data_dir or os.environ.get("DATA_DIR", Path(__file__).parent / "data"))
    db_path = data / "shorturl.sqlite3"

    @contextmanager
    def connect():
        connection = sqlite3.connect(db_path, timeout=10)
        connection.row_factory = sqlite3.Row
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        data.mkdir(parents=True, exist_ok=True)
        with connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS links (
                short_id TEXT PRIMARY KEY,
                full_url TEXT NOT NULL
            )""")
        yield

    app = FastAPI(title="ShortURL API", version="1.0.0", lifespan=lifespan)

    def get_link(short_id: str) -> dict:
        with connect() as db:
            row = db.execute("SELECT short_id, full_url FROM links WHERE short_id = ?", (short_id,)).fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="Short link not found")
            return dict(row)

    @app.post("/shorten", response_model=ShortLink, status_code=201)
    def shorten(item: URLInput, request: Request):
        with connect() as db:
            for _ in range(10):
                short_id = secrets.token_hex(4)
                cursor = db.execute(
                    "INSERT OR IGNORE INTO links(short_id, full_url) VALUES (?, ?)",
                    (short_id, item.url),
                )
                if cursor.rowcount == 1:
                    return {"short_id": short_id, "full_url": item.url,
                            "short_url": str(request.url_for("redirect_to_original", short_id=short_id))}
        raise HTTPException(status_code=503, detail="Could not generate a unique short link; try again")

    @app.get("/stats/{short_id}", response_model=LinkInfo)
    def stats(short_id: str):
        return get_link(short_id)

    @app.get("/{short_id}", response_class=RedirectResponse, status_code=307)
    def redirect_to_original(short_id: str):
        return RedirectResponse(url=get_link(short_id)["full_url"], status_code=307)

    return app


app = create_app()
