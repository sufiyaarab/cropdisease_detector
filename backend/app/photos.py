"""Where scan photos are kept when the app runs on a database.

  SupabasePhotos   a private Supabase Storage bucket (production). Photos never get public URLs;
                   the backend reads them with the service role key and serves them only to
                   their owner (GET /scans/{id}/photos/{n}).
  DatabasePhotos   a table in the same PostgreSQL database (local Postgres, tests, or when
                   Storage isn't set up). Fine for a demo; Storage is cheaper for many photos.
"""
from typing import Protocol

import requests


class PhotoStore(Protocol):
    def put(self, path: str, data: bytes) -> None: ...
    def get(self, path: str) -> bytes | None: ...
    def delete(self, paths: list[str]) -> None: ...


class DatabasePhotos:
    def __init__(self, pool) -> None:
        self.pool = pool

    def put(self, path: str, data: bytes) -> None:
        with self.pool.connection() as conn:
            conn.execute("insert into app.photos (path, data) values (%s, %s) "
                         "on conflict (path) do update set data = excluded.data", (path, data))

    def get(self, path: str) -> bytes | None:
        with self.pool.connection() as conn:
            row = conn.execute("select data from app.photos where path = %s", (path,)).fetchone()
        return bytes(row["data"]) if row else None

    def delete(self, paths: list[str]) -> None:
        if paths:
            with self.pool.connection() as conn:
                conn.execute("delete from app.photos where path = any(%s)", (paths,))


class SupabasePhotos:
    """Supabase Storage over its REST API (no extra package needed)."""

    def __init__(self, url: str, service_key: str, bucket: str, timeout: float = 20.0) -> None:
        self.base = f"{url.rstrip('/')}/storage/v1/object"
        self.bucket = bucket
        self.timeout = timeout
        self.http = requests.Session()
        self.http.headers.update({"Authorization": f"Bearer {service_key}", "apikey": service_key})

    def put(self, path: str, data: bytes) -> None:
        res = self.http.post(f"{self.base}/{self.bucket}/{path}", data=data, timeout=self.timeout,
                             headers={"Content-Type": "image/jpeg", "x-upsert": "true"})
        res.raise_for_status()

    def get(self, path: str) -> bytes | None:
        res = self.http.get(f"{self.base}/authenticated/{self.bucket}/{path}", timeout=self.timeout)
        if res.status_code in (400, 404):
            return None
        res.raise_for_status()
        return res.content

    def delete(self, paths: list[str]) -> None:
        if paths:
            res = self.http.delete(f"{self.base}/{self.bucket}", json={"prefixes": paths}, timeout=self.timeout)
            res.raise_for_status()
