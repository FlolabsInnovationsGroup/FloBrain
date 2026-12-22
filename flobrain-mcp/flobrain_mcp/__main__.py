"""`python -m flobrain_mcp` serves HTTP; `python -m flobrain_mcp --stdio` serves one local client."""

import argparse
import logging
import sys

import uvicorn

from .auth import Caller
from .config import ConfigError, Settings
from .server import MCP_PATH, build_app, build_server

logger = logging.getLogger("flobrain_mcp")


def main() -> int:
    parser = argparse.ArgumentParser(prog="flobrain_mcp", description="FloBrain memory gateway (MCP server)")
    parser.add_argument("--stdio", action="store_true", help="serve over stdin/stdout instead of HTTP")
    args = parser.parse_args()

    # stdout belongs to the protocol in stdio mode, so all logs go to stderr.
    logging.basicConfig(stream=sys.stderr, level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    # At INFO these add a second line per call.
    for noisy in ("mcp", "httpx", "httpcore"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    try:
        settings = Settings.from_env()
        if args.stdio:
            settings.check_stdio()
            build_server(settings, local_caller=Caller(settings.owner)).run("stdio")
            return 0
        app = build_app(settings)
    except ConfigError as error:
        print(f"flobrain_mcp: {error}", file=sys.stderr)
        return 2

    if settings.store == "api" and settings.tokens:
        logger.warning("The configured tokens are not used with the api store: the backend checks each caller's token")
    logger.info("serving http://%s:%d%s store=%s", settings.host, settings.port, MCP_PATH, settings.store)
    # No access log: a client that wrongly puts a token in the URL must not get it logged.
    # No proxy headers: uvicorn trusts them from loopback by default, and build_app adds them if configured.
    uvicorn.run(
        app, host=settings.host, port=settings.port, log_config=None, access_log=False, proxy_headers=False
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
