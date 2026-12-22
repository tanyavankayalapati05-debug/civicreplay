"""Serve the local CivicReplay dashboard and API from one origin."""
from pathlib import Path
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse

from api import create_app


def create_dashboard(data_dir=None):
    app = create_app(data_dir)
    from insights import attach as attach_insights
    attach_insights(app, data_dir)
    # The combined app opens its website rather than the API landing JSON.
    # The standalone api:app keeps its original root route.
    app.router.routes[:] = [route for route in app.router.routes
                            if getattr(route, "path", None) != "/"]

    @app.get("/", include_in_schema=False)
    def home():
        return RedirectResponse("/dashboard/")

    app.mount("/dashboard", StaticFiles(
        directory=Path(__file__).resolve().parent / "dashboard",
        html=True,
    ), name="dashboard")
    return app


app = create_dashboard()
