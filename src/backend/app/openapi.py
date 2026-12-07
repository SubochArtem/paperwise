import json
import sys

from app.main import create_app
from app.shared.config import Settings


def main() -> None:
    schema = create_app(Settings(app_env="test")).openapi()
    json.dump(schema, sys.stdout, indent=2)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
