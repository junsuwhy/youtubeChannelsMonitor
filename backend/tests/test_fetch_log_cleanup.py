from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import event, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from youtube_monitor.collector.jobs.fetch_log_cleanup import (
    run_fetch_log_payload_cleanup,
)
from youtube_monitor.database import set_sqlite_pragmas
from youtube_monitor.models.base import Base
from youtube_monitor.models.fetch_log import FetchLog

NOW = datetime(2026, 12, 7, 12, 0, tzinfo=UTC)


def _log(days_ago: float, **kwargs) -> FetchLog:
    started = (NOW - timedelta(days=days_ago)).replace(tzinfo=None)
    defaults = {
        "job_name": "video_snapshot",
        "status": "success",
        "channels_processed": 0,
        "videos_processed": 1,
        "api_units_used": 0,
        "started_at": started,
        "finished_at": started,
        "input_payload": '{"video_ids": ["v1"]}',
        "output_payload": '[{"youtube_video_id": "v1"}]',
        "video_ids": '["v1"]',
    }
    defaults.update(kwargs)
    return FetchLog(**defaults)


async def _all_logs(session):
    return {
        log.id: log
        for log in (await session.execute(select(FetchLog).order_by(FetchLog.id))).scalars()
    }


@pytest.mark.asyncio
async def test_clears_only_payloads_older_than_retention(db_session):
    old = _log(10)
    edge_old = _log(7.01)
    recent = _log(6.99)
    db_session.add_all([old, edge_old, recent])
    await db_session.commit()

    cleared = await run_fetch_log_payload_cleanup(db_session, retention_days=7, now=NOW)
    assert cleared == 2

    db_session.expire_all()
    logs = await _all_logs(db_session)
    for log_id in (old.id, edge_old.id):
        assert logs[log_id].input_payload is None
        assert logs[log_id].output_payload is None
        # 紀錄本身與 video_ids 保留
        assert logs[log_id].video_ids == '["v1"]'
        assert logs[log_id].status == "success"
    assert logs[recent.id].input_payload is not None
    assert logs[recent.id].output_payload is not None


@pytest.mark.asyncio
async def test_processes_in_batches(db_session):
    db_session.add_all([_log(30) for _ in range(25)])
    await db_session.commit()

    cleared = await run_fetch_log_payload_cleanup(
        db_session, retention_days=7, now=NOW, batch_size=10
    )
    assert cleared == 25

    db_session.expire_all()
    logs = await _all_logs(db_session)
    assert all(log.output_payload is None for log in logs.values())


@pytest.mark.asyncio
async def test_second_run_is_noop(db_session):
    db_session.add_all([_log(30), _log(1, input_payload=None, output_payload=None)])
    await db_session.commit()

    assert await run_fetch_log_payload_cleanup(db_session, retention_days=7, now=NOW) == 1
    assert await run_fetch_log_payload_cleanup(db_session, retention_days=7, now=NOW) == 0


@pytest.mark.asyncio
async def test_rejects_zero_retention(db_session):
    with pytest.raises(ValueError):
        await run_fetch_log_payload_cleanup(db_session, retention_days=0, now=NOW)


async def test_cleanup_does_not_zero_fill_freed_pages(tmp_path):
    """清 payload 時不能把釋出的溢位頁寫零（secure_delete=1 的行為）。

    正式站曾有 60GB 的 payload；若每頁都寫零，清理等於把 60GB 重寫一遍。
    用跟正式環境一樣的檔案型資料庫＋NullPool，跨多個批次（每批換一條新連線）驗證：
    1. 清理期間用到的每條連線都是 secure_delete=FAST
    2. 清完後舊 payload 的位元組還留在檔案的空閒頁裡，代表沒有被寫零
    """
    db_path = tmp_path / "app.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}", poolclass=NullPool)
    event.listen(engine.sync_engine, "connect", set_sqlite_pragmas)

    seen_modes = []

    def record_mode(dbapi_conn, connection_record, connection_proxy):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA secure_delete")
        seen_modes.append(cursor.fetchone()[0])
        cursor.close()

    event.listen(engine.sync_engine, "checkout", record_mode)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    marker = "ZEROFILL_MARKER_"
    big_payload = marker * 4000  # 約 64KB，遠超過一頁，會放進溢位頁
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        session.add_all([_log(30, output_payload=big_payload) for _ in range(12)])
        await session.commit()

    seen_modes.clear()
    async with factory() as session:
        cleared = await run_fetch_log_payload_cleanup(
            session, retention_days=7, now=NOW, batch_size=5
        )
        assert cleared == 12
        remaining = (
            await session.execute(
                text("SELECT count(*) FROM fetch_logs WHERE output_payload IS NOT NULL")
            )
        ).scalar()
        assert remaining == 0
    await engine.dispose()

    # 3 個批次，每批 commit 後換新連線
    assert len(seen_modes) >= 3
    assert set(seen_modes) == {2}, f"secure_delete modes seen: {seen_modes}"

    # 所有連線關閉後 WAL 已 checkpoint 回主檔，直接看檔案內容
    raw = db_path.read_bytes()
    assert raw.count(marker.encode()) > 1000, "freed overflow pages were zero-filled"
