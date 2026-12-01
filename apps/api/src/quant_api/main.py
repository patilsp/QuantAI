"""ASGI entrypoint for Quant AI FastAPI application."""

from quant_api.factory import create_app

app = create_app()

__all__ = ["app", "create_app"]
