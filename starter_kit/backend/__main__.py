import argparse
import threading
import webbrowser
from time import sleep

import uvicorn


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the local hackathon starter.")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    config = uvicorn.Config("backend.main:app", host="127.0.0.1", port=args.port)
    server = uvicorn.Server(config)
    # Uvicorn reports itself ready only after startup and a successful bind.
    def open_when_ready() -> None:
        for _ in range(100):
            if server.started:
                webbrowser.open(f"http://127.0.0.1:{args.port}/")
                return
            sleep(0.1)

    if not args.no_browser:
        threading.Thread(target=open_when_ready, daemon=True).start()
    server.run()
    if not server.started:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
