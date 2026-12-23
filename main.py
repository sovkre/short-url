import sqlite3
from fastapi import BackgroundTasks, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse
from pydantic import BaseModel

app = FastAPI(title="Short URL Service")

DB_PATH = "urls.db"
BASE62 = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"

# 인메모리 캐시 (자료구조: 해시맵, O(1) 조회)
url_cache: dict[str, str] = {}


def encode_base62(num: int) -> str:
    if num == 0:
        return BASE62[0]
    chars = []
    while num > 0:
        num, rem = divmod(num, 62)
        chars.append(BASE62[rem])
    return "".join(reversed(chars))


def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS urls (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                original_url TEXT NOT NULL,
                short_code TEXT UNIQUE,
                clicks INTEGER DEFAULT 0
            )
        """)
        conn.commit()


def increment_click(short_code: str):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "UPDATE urls SET clicks = clicks + 1 WHERE short_code = ?",
            (short_code,),
        )
        conn.commit()


init_db()


class UrlRequest(BaseModel):
    url: str


# 대시보드 화면 반환 (http://127.0.0.1:8000/ 접속 시)
@app.get("/")
def serve_dashboard():
    return FileResponse("index.html")


@app.post("/api/shorten")
def shorten_url(body: UrlRequest, request: Request):
    original_url = body.url.strip()
    if not original_url.startswith(("http://", "https://")):
        original_url = "https://" + original_url

    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            "INSERT INTO urls (original_url) VALUES (?)",
            (original_url,),
        )
        new_id = cur.lastrowid
        if new_id is None:
            raise HTTPException(status_code=500, detail="ID 생성 실패")

        short_code = encode_base62(new_id + 100000)
        conn.execute(
            "UPDATE urls SET short_code = ? WHERE id = ?",
            (short_code, new_id),
        )
        conn.commit()

    url_cache[short_code] = original_url

    short_url = f"{request.base_url}{short_code}"
    return {
        "short_code": short_code,
        "short_url": short_url,
        "original_url": original_url,
    }


@app.get("/api/urls")
def list_urls():
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT id, original_url, short_code, clicks FROM urls ORDER BY id DESC"
        ).fetchall()
    return [dict(row) for row in rows]


@app.get("/{short_code}")
def redirect_to_url(short_code: str, background_tasks: BackgroundTasks):
    original_url = url_cache.get(short_code)

    if original_url is None:
        with sqlite3.connect(DB_PATH) as conn:
            row = conn.execute(
                "SELECT original_url FROM urls WHERE short_code = ?",
                (short_code,),
            ).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="존재하지 않는 단축 URL입니다.")
            original_url = row[0]
            url_cache[short_code] = original_url
        print(f"[CACHE MISS] {short_code} -> DB에서 조회 후 캐시 저장")
    else:
        print(f"[CACHE HIT]  {short_code} -> 메모리에서 즉시 반환")

    background_tasks.add_task(increment_click, short_code)
    return RedirectResponse(url=original_url, status_code=302)
