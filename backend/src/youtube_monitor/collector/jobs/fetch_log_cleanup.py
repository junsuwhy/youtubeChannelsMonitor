"""清除舊 FetchLog 的 payload，避免資料庫無限長大。

紀錄本身（時間、狀態、處理數量、錯誤訊息、video_ids）都保留，
只把超過保留天數的 input_payload / output_payload 設成 NULL。
釋出的頁面會進 SQLite freelist，給之後新寫入的資料重複使用；
檔案本身不會變小，要縮小檔案需另外執行 VACUUM。
"""

import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from youtube_monitor.models.fetch_log import FetchLog

logger = logging.getLogger(__name__)

# 每批更新的筆數。分批 commit，讓 WAL 能在批次之間 checkpoint，不會一次暴增。
BATCH_SIZE = 1000


async def run_fetch_log_payload_cleanup(
    session: AsyncSession,
    retention_days: int,
    now: datetime | None = None,
    batch_size: int = BATCH_SIZE,
) -> int:
    """把 started_at 早於保留期限的 FetchLog payload 清成 NULL，回傳清除筆數。"""
    if retention_days < 1:
        raise ValueError("retention_days must be >= 1")

    now = now or datetime.now(UTC)
    # started_at 以不帶時區的 UTC 存入 SQLite
    cutoff = (now - timedelta(days=retention_days)).replace(tzinfo=None)

    total = 0
    while True:
        ids = (
            await session.execute(
                select(FetchLog.id)
                .where(
                    FetchLog.started_at < cutoff,
                    or_(
                        FetchLog.input_payload.is_not(None),
                        FetchLog.output_payload.is_not(None),
                    ),
                )
                .order_by(FetchLog.id)
                .limit(batch_size)
            )
        ).scalars().all()
        if not ids:
            break

        await session.execute(
            update(FetchLog)
            .where(FetchLog.id.in_(ids))
            .values(input_payload=None, output_payload=None)
        )
        await session.commit()
        total += len(ids)

    logger.info(
        "fetch_log payload cleanup: cleared %d rows older than %s (UTC)", total, cutoff
    )
    return total
