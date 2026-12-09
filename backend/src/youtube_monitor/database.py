from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.pool import NullPool, StaticPool
from sqlalchemy import event
from typing import AsyncGenerator

from youtube_monitor.config import settings


def _get_engine_kwargs(url: str) -> dict:
    """NullPool for file-based SQLite; StaticPool for in-memory (tests)."""
    if ":memory:" in url:
        return {"poolclass": StaticPool, "connect_args": {"check_same_thread": False}}
    return {"poolclass": NullPool}


engine = create_async_engine(
    settings.database_url, **_get_engine_kwargs(settings.database_url)
)


def set_sqlite_pragmas(dbapi_conn, connection_record):
    """Set SQLite pragmas on every new connection."""
    cursor = dbapi_conn.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA synchronous=NORMAL")
    cursor.execute("PRAGMA busy_timeout=5000")
    cursor.execute("PRAGMA foreign_keys=ON")
    # Debian 編譯的 SQLite 預設 secure_delete=1：欄位清空或資料列刪除時，
    # 釋出的頁面會整頁寫零。清 fetch_logs payload 時等於把所有溢位頁重寫一遍。
    # FAST 只清本來就要改寫的頁面，不為釋出的頁面增加 I/O。
    # 檔案型資料庫用 NullPool，每次 commit 後都換新連線，所以必須設在這裡，
    # 不能只在清理工作開頭設一次。
    cursor.execute("PRAGMA secure_delete=FAST")
    cursor.close()


event.listen(engine.sync_engine, "connect", set_sqlite_pragmas)

# expire_on_commit=False is MANDATORY for async sessions
# If True (default), accessing attributes after commit raises MissingGreenlet
AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session
