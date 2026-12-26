import argparse
import os
import sys
import threading
import webbrowser
from pathlib import Path

import uvicorn

from .app import create_app


def main():
    parser = argparse.ArgumentParser(description="P201 Studio Engine — local production workspace")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8201)
    parser.add_argument("--data-dir", type=Path, default=None)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    if args.data_dir:
        data_dir = args.data_dir
    elif os.environ.get("P201_DATA_DIR"):
        data_dir = Path(os.environ["P201_DATA_DIR"])
    elif getattr(sys, "frozen", False):
        data_dir = Path(sys.executable).resolve().parent / "data"
    else:
        data_dir = Path.cwd() / "data"
    app = create_app(data_dir)
    if not args.no_browser:
        threading.Timer(1.5, lambda: webbrowser.open(f"http://127.0.0.1:{args.port}")).start()
    print(f"P201 Studio Engine | http://127.0.0.1:{args.port} | data: {data_dir.resolve()}")
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
