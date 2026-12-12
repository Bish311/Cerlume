import json
import sys

from fastapi import FastAPI

from app.main import create_app

JSON_INDENT = 2


def render_schema(app: FastAPI) -> str:
    return json.dumps(app.openapi(), indent=JSON_INDENT, sort_keys=True) + "\n"


def main() -> None:
    sys.stdout.write(render_schema(create_app()))


if __name__ == "__main__":
    main()
