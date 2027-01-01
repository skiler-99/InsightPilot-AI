"""Manual opt-in check against an existing local-only daemon. Never downloads a model."""

import argparse

from insightpilot.ai.intent import recognize
from insightpilot.ai.providers import Engine, Provider, ProviderError, Source, propose


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local-model", required=True, metavar="MODEL:TAG")
    args = parser.parse_args()
    try:
        propose(
            Provider(Engine.LOCAL, args.local_model),
            Source.SAMPLE,
            recognize("total revenue by month"),
        )
    except ProviderError as error:
        raise SystemExit(str(error)) from None
    print("Loopback structured response validated.")


if __name__ == "__main__":
    main()
