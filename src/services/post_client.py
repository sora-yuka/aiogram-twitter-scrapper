import logging
import re
from typing import Any

import aiohttp

from utils.config import settings
from utils.exceptions import InvalidUrlError
from utils.models import PostSchema

log = logging.getLogger(__name__)

timeout = aiohttp.ClientTimeout(total=settings.request_timeout)


def get_post_id(url: str) -> str | Any:
    match = re.search(r"/status/(\d+)", url)
    if not match:
        raise InvalidUrlError(f"No post id found in url: {url}")
    return match.group(1)


async def get_file_size(url: str) -> int | None:
    try:
        async with (
            aiohttp.ClientSession(timeout=timeout) as session,
            session.head(url) as response,
        ):
            content_length = response.headers.get("Content-Length")
            if content_length:
                return int(content_length)
    except TimeoutError, aiohttp.ClientError, ValueError:
        return None


async def media_info(post_id: str) -> PostSchema:
    url = settings.api_url + post_id
    async with (
        aiohttp.ClientSession(timeout=timeout) as session,
        session.get(url) as response,
    ):
        response.raise_for_status()
        data = await response.json()
    return PostSchema(**data)
