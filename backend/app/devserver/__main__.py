"""`uv run python -m app.devserver [--port 8000] [--host-ip 192.168.1.23] [--data-dir DIR]`"""

import argparse
import asyncio
from pathlib import Path

import uvicorn

from app.devserver.server import (
    DEFAULT_DATA_DIR,
    build_dev_container,
    create_dev_app,
    dev_settings,
    lan_ip,
    prepare_database,
    seed,
    start_postgres,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Docker-free PosePilot development server")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--host-ip", default=None, help="LAN address the phone should use")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    args = parser.parse_args()

    data_dir: Path = args.data_dir.resolve()
    base_url = f"http://{args.host_ip or lan_ip()}:{args.port}"
    database_url = prepare_database(start_postgres(data_dir))
    settings = dev_settings(database_url, data_dir)
    container = build_dev_container(settings, data_dir, base_url)
    asyncio.run(seed(container))
    scene = "Gemini (free tier)" if container.ai.scene_trains_on_inputs else container.ai.name
    print(  # noqa: T201
        f"\n  API for the phone   {base_url}  (EXPO_PUBLIC_API_URL)\n"
        f"  Emails              {base_url}/dev-mailbox\n"
        f"  API docs            {base_url}/api/v1/docs\n"
        f"  Text / scene AI     {scene}\n"
        f"  Preview images      {container.ai.image_provider} (stamped MOCK)\n"
        f"  Data                {data_dir}\n"
    )
    # Listens on the network so a phone can connect: use it only on a trusted private Wi-Fi.
    # Access logs stay off because signed URLs would appear in them.
    uvicorn.run(
        create_dev_app(container),
        host="0.0.0.0",  # noqa: S104
        port=args.port,
        access_log=False,
        log_level="warning",
    )


if __name__ == "__main__":
    main()
