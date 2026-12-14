"""
HTTP / WebSocket server for the environment (OpenEnv create_app).

  uv run --project refactoring_environment server --port 8000
  uvicorn refactoring_environment.server.app:app --host 0.0.0.0 --port 8000
"""

import argparse
import os

from openenv.core.env_server.http_server import create_app

from ..environment import RefactorEnvironment
from ..models import RefactorAction, RefactorObservation

app = create_app(
    RefactorEnvironment,
    RefactorAction,
    RefactorObservation,
    env_name="refactoring_environment",
    max_concurrent_envs=int(os.environ.get("MAX_CONCURRENT_ENVS", 4)),
)


def main() -> None:
    import uvicorn

    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8000)
    args = ap.parse_args()
    uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
