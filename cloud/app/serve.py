"""Runs the VisitX cloud for development: one app, one process.

- https://localhost:<port> with the mkcert certificate, for the Studio (an
  https page) and for this computer.
- With --tunnel-port, ALSO plain http on 127.0.0.1:<tunnel-port>, for a
  tunnel (ngrok) to forward to. It listens on 127.0.0.1 only, so nothing on
  the network reaches it except through the tunnel, and the tunnel never
  meets the mkcert certificate. The tunnel's X-Forwarded-* headers are
  trusted on this port only, so a phone's own address is the one the reply
  rate limit sees.

Both listeners serve the SAME app, so a cue from the Studio (https port)
reaches phones streaming through the tunnel (http port).

    python -m app.serve --cert certs/localhost.pem --key certs/localhost-key.pem
    python -m app.serve ... --tunnel-port 8788
"""

from __future__ import annotations

import argparse
import asyncio
import signal

import uvicorn

from .main import create_app


class Listener(uvicorn.Server):
    """A uvicorn server that stops with its siblings: Ctrl+C stops every
    listener (twice forces it), instead of one listener re-raising it."""

    group: list[Listener]

    def handle_exit(self, sig, frame) -> None:
        stopping = all(server.should_exit for server in self.group)
        for server in self.group:
            server.should_exit = True
            if stopping and sig == signal.SIGINT:
                server.force_exit = True


def listeners(app, port: int, cert: str | None, key: str | None,
              tunnel_port: int = 0) -> list[Listener]:
    """The https listener (plain http when cert is None, for tests) and,
    with tunnel_port, the local-only http listener for a tunnel."""
    first = Listener(uvicorn.Config(
        app, host="127.0.0.1", port=port, ssl_certfile=cert, ssl_keyfile=key,
        proxy_headers=False, log_level="info"))
    group = [first]
    if tunnel_port:
        # lifespan="off": the first listener already runs the app's start-up.
        group.append(Listener(uvicorn.Config(
            app, host="127.0.0.1", port=tunnel_port,
            proxy_headers=True, forwarded_allow_ips="127.0.0.1",
            lifespan="off", log_level="info")))
    for server in group:
        server.group = group
    return group


# A phone that drops its connection (a tunnel closing an SSE stream, a tab
# going to sleep) makes Windows' event loop print a full traceback for
# ConnectionResetError [WinError 10054] from a transport callback. It is
# harmless and floods the window during a demo; every other error still
# reaches the default handler.
QUIET_ERRORS = (ConnectionResetError, ConnectionAbortedError, BrokenPipeError)


def quiet_resets(loop: asyncio.AbstractEventLoop, context: dict) -> None:
    if isinstance(context.get("exception"), QUIET_ERRORS):
        return
    loop.default_exception_handler(context)


async def run(group: list[Listener]) -> None:
    """Starts the first listener, then (once the app has started) the rest."""
    asyncio.get_running_loop().set_exception_handler(quiet_resets)
    first = asyncio.create_task(group[0].serve())
    if len(group) == 1:
        await first
        return
    while not group[0].started and not first.done():
        await asyncio.sleep(0.05)
    if first.done():                      # the first listener failed to start
        await first
        return
    for server in group[1:]:
        print(f"VisitX cloud: tunnel listener on http://127.0.0.1:{server.config.port} "
              "(local only; point the tunnel here)", flush=True)
    await asyncio.gather(first, *(server.serve() for server in group[1:]))


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the VisitX cloud for development.")
    parser.add_argument("--port", type=int, default=8787)
    parser.add_argument("--cert", required=True)
    parser.add_argument("--key", required=True)
    parser.add_argument("--tunnel-port", type=int, default=0,
                        help="also listen on http://127.0.0.1:<port> for a tunnel")
    args = parser.parse_args()
    asyncio.run(run(listeners(create_app(), args.port, args.cert, args.key, args.tunnel_port)))


if __name__ == "__main__":
    main()
