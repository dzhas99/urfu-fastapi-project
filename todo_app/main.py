import os
import sqlite3
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel, Field, field_validator


class ItemInput(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = None
    completed: bool = False

    @field_validator("title")
    @classmethod
    def nonblank_title(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Title must not be blank")
        return value


class Item(ItemInput):
    id: int


def create_app(data_dir: Path | str | None = None) -> FastAPI:
    data = Path(data_dir or os.environ.get("DATA_DIR", Path(__file__).parent / "data"))
    db_path = data / "todo.sqlite3"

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
            db.execute("""CREATE TABLE IF NOT EXISTS items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT,
                completed INTEGER NOT NULL DEFAULT 0 CHECK(completed IN (0, 1))
            )""")
        yield

    app = FastAPI(title="ToDo API", version="1.0.0", lifespan=lifespan)

    def find_item(db: sqlite3.Connection, item_id: int) -> dict:
        row = db.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Item not found")
        return dict(row)

    @app.post("/items", response_model=Item, status_code=201)
    def create_item(item: ItemInput):
        with connect() as db:
            cursor = db.execute(
                "INSERT INTO items(title, description, completed) VALUES (?, ?, ?)",
                (item.title, item.description, int(item.completed)),
            )
            return find_item(db, cursor.lastrowid)

    @app.get("/items", response_model=list[Item])
    def list_items():
        with connect() as db:
            return [dict(row) for row in db.execute("SELECT * FROM items ORDER BY id")]

    @app.get("/items/{item_id}", response_model=Item)
    def read_item(item_id: int):
        with connect() as db:
            return find_item(db, item_id)

    @app.put("/items/{item_id}", response_model=Item)
    def update_item(item_id: int, item: ItemInput):
        with connect() as db:
            cursor = db.execute(
                "UPDATE items SET title = ?, description = ?, completed = ? WHERE id = ?",
                (item.title, item.description, int(item.completed), item_id),
            )
            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail="Item not found")
            return find_item(db, item_id)

    @app.delete("/items/{item_id}", status_code=204, response_class=Response)
    def delete_item(item_id: int):
        with connect() as db:
            cursor = db.execute("DELETE FROM items WHERE id = ?", (item_id,))
            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail="Item not found")
        return Response(status_code=204)

    return app


app = create_app()
