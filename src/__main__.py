import asyncio

from .configuration import load_settings
from .runner import run_pipeline


def main() -> None:
    settings = load_settings()
    summary = asyncio.run(run_pipeline(settings))
    print(summary.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
