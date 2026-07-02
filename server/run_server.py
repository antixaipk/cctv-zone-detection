"""Entry point for the VMS demo server."""

import uvicorn

from app.config_loader import load_config


def main() -> None:
  config = load_config()
  uvicorn.run(
    "app.main:app",
    host=config.server.host,
    port=config.server.port,
    reload=False,
    log_level="info",
  )


if __name__ == "__main__":
  main()
