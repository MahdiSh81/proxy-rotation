import asyncio
import platform
from functools import reduce

import aiohttp
import aiostream

from ..common import batch_response_parsing
from ..modelling import Proxy
from ..repository import URL_freesources, URL_sanity, abc_Repository


# https://github.com/MagicStack/uvloop/issues/14
if platform.system().lower() != "windows":
    import uvloop

    _loop_factory = uvloop.new_event_loop
else:
    _loop_factory = asyncio.SelectorEventLoop


async def _batch_download(session: aiohttp.ClientSession, endpoint: str) -> set[Proxy]:
    """downloads batch of proxy addresses from a free public source"""
    try:
        async with session.get(endpoint) as response:
            if response.status != 200:
                return set()

            text = await response.text()
    except TimeoutError:
        return set()

    return batch_response_parsing(text)


async def _is_proxy_working(
    session: aiohttp.ClientSession, proxy: Proxy, timeout: float = 5.0
) -> bool:
    """If proxy address is reachable and working"""
    try:
        async with session.get(
            URL_sanity.format(scheme=proxy.scheme),
            proxy=f"http://{proxy.peername}",
            allow_redirects=False,
            timeout=aiohttp.ClientTimeout(total=timeout),
        ) as response:
            peername = response.connection.transport.get_extra_info("peername")

            if not peername:
                return False

            return peername[0] == proxy.host
    except (
        AttributeError,
        aiohttp.ClientError,
        TimeoutError,
    ):
        return False


class Repository(abc_Repository):
    def batch_download(self) -> set[Proxy]:
        return asyncio.run(self._batch_download(), loop_factory=_loop_factory)

    def reachability(self, available: set[Proxy]) -> tuple[set[Proxy], set[Proxy]]:
        return asyncio.run(self._reachability(available), loop_factory=_loop_factory)

    async def _batch_download(self) -> set[Proxy]:
        timeout = aiohttp.ClientTimeout(
            sock_connect=self._timeout, sock_read=self._timeout
        )

        async with aiohttp.ClientSession(timeout=timeout) as session:
            available = await asyncio.gather(
                *[_batch_download(session, endpoint) for endpoint in URL_freesources]
            )

        return reduce(lambda x, y: x | y, available)

    async def _reachability(
        self, available: set[Proxy]
    ) -> tuple[set[Proxy], set[Proxy]]:
        timeout = aiohttp.ClientTimeout(
            sock_connect=self._timeout, sock_read=self._timeout
        )

        positive: set[Proxy] = set()
        negative: set[Proxy] = set()

        batchsize = self._batchsize if self._batchsize > 0 else len(available)
        batchsize = min(batchsize, len(available))

        async with aiohttp.ClientSession(timeout=timeout) as session:
            iterator = aiostream.stream.iterate(available)
            iterator = aiostream.stream.chunks(iterator, batchsize)

            async with iterator.stream() as chunkset:
                async for batchset in chunkset:
                    response = await asyncio.gather(
                        *[
                            _is_proxy_working(session, proxy, self._timeout)
                            for proxy in batchset
                        ]
                    )

                    for is_working, proxy in zip(response, batchset):
                        positive.add(proxy) if is_working else negative.add(proxy)

        return positive, negative
