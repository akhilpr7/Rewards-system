

import logging
import os

import pdb
import builtins

builtins.st = pdb.set_trace

from fastapi import FastAPI

from app import cache
from app.config import get_policy
from app.routes import router

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
)
logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    app = FastAPI(
        title="Reward Decision Service",
        version="1.0.0",
        docs_url="/docs",
    )

    @app.on_event("startup")
    def startup():
        backend = cache.init()
        logger.info("Cache backend : %s", backend)

        policy = get_policy()
        logger.info("Policy loaded : version=%s", policy["policy_version"])

    app.include_router(router)
    return app


app = create_app()
