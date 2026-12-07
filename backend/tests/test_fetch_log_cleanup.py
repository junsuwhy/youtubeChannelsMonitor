from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from youtube_monitor.collector.jobs.fetch_log_cleanup import (
    run_fetch_log_payload_cleanup,
)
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
