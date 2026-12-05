import asyncio
import logging
from pathlib import Path, PurePosixPath
from urllib.parse import urlparse

import aiohttp

from utils.config import settings

log = logging.getLogger(__name__)

CHUNK_SIZE = 1024 * 1024  # 1MB

_timeout = aiohttp.ClientTimeout(total=None, connect=15, sock_read=60)


def _unique_path(directory: Path, name: str) -> Path:
    path = directory / name
    counter = 1
    while path.exists():
        path = directory / f"{path.stem.split('__')[0]}__{counter}{Path(name).suffix}"
        counter += 1
    return path


async def download_video(url: str) -> Path:
    directory = settings.download_dir
    directory.mkdir(parents=True, exist_ok=True)

    name = PurePosixPath(urlparse(url).path).name
    target = _unique_path(directory, name)
    partial = target.with_name(target.name + ".part")

    try:
        async with (
            aiohttp.ClientSession(timeout=_timeout) as session,
            session.get(url) as response,
        ):
            response.raise_for_status()
            with partial.open("wb") as f:
                async for chunk in response.content.iter_chunked(CHUNK_SIZE):
                    await asyncio.to_thread(f.write, chunk)
        partial.rename(target)
    except BaseException:
        partial.unlink(missing_ok=True)
        raise

    log.info("Saved %s to %s", url, target)
    return target
