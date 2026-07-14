import asyncio
import logging
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from backend.database.engine import init_db
from backend.scanner.engine import run_scan
from backend.api.routes import router
from backend.telegram.bot import send_startup_message

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler()


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Initializing database...")
    await init_db()

    logger.info("Starting scanner scheduler (every 15s)...")
    scheduler.add_job(
        run_scan,
        "interval",
        seconds=15,
        id="scan_job",
        max_instances=1,
        coalesce=True,
    )
    scheduler.start()

    logger.info("Running initial scan...")
    asyncio.create_task(run_scan())

    asyncio.create_task(send_startup_message())

    yield

    scheduler.shutdown()
    logger.info("Shutdown complete")


app = FastAPI(
    title="SMA Crossover Scanner",
    description="Production-grade SMA 50/200 crossover scanner for Top 50 cryptos",
    lifespan=lifespan,
)

app.include_router(router)

# Serve React build
frontend_dist = os.path.join(os.path.dirname(os.path.dirname(__file__)), "frontend", "dist")
frontend_old = os.path.join(os.path.dirname(os.path.dirname(__file__)), "frontend-old")

if os.path.exists(frontend_dist):
    app.mount("/assets", StaticFiles(directory=os.path.join(frontend_dist, "assets")), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        file_path = os.path.join(frontend_dist, full_path)
        if os.path.isfile(file_path):
            return FileResponse(file_path)
        return FileResponse(os.path.join(frontend_dist, "index.html"))
elif os.path.exists(frontend_old):
    # Fallback to old vanilla frontend
    app.mount("/css", StaticFiles(directory=os.path.join(frontend_old, "css")), name="css")
    app.mount("/js", StaticFiles(directory=os.path.join(frontend_old, "js")), name="js")

    pages = {
        "/": "index.html",
        "/features.html": "features.html",
        "/dashboard.html": "dashboard.html",
        "/how-it-works.html": "how-it-works.html",
        "/about.html": "about.html",
    }

    for route, filename in pages.items():
        filepath = os.path.join(frontend_old, filename)
        app.add_api_route(
            route,
            lambda fp=filepath: FileResponse(fp),
            methods=["GET"],
            include_in_schema=False,
        )


if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("backend.main:app", host="0.0.0.0", port=port, reload=False)
