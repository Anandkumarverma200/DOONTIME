"""Flask application factory for the DO0NTIME REST API."""

import logging
import os

from flask import Flask
from flask import request
from werkzeug.exceptions import HTTPException, InternalServerError

from backend.config import AuthConfig, DatabaseConfig, MaintenanceConfig
from backend.database.mysql_repository import MySQLRepository
from backend.routes.v1 import create_v1_blueprint
from backend.services.auth_service import AuthManager


def create_app(
    repository=None,
    *,
    database_config: DatabaseConfig | None = None,
    auth_config: AuthConfig | None = None,
    maintenance_config: MaintenanceConfig | None = None,
) -> Flask:
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 64 * 1024
    app.config["PROPAGATE_EXCEPTIONS"] = False
    logging.basicConfig(
        level=os.environ.get("DOONTIME_LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    allowed_origins = {
        origin.strip()
        for origin in os.environ.get("DOONTIME_ALLOWED_ORIGINS", "").split(",")
        if origin.strip()
    }

    @app.after_request
    def add_security_headers(response):
        origin = request.headers.get("Origin")
        if origin and origin in allowed_origins:
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Vary"] = "Origin"
            response.headers["Access-Control-Allow-Headers"] = "Authorization, Content-Type"
            response.headers["Access-Control-Allow-Methods"] = "GET, POST, PATCH, DELETE, OPTIONS"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        return response

    @app.before_request
    def log_request():
        app.logger.info(
            "API request started method=%s path=%s",
            request.method,
            request.path,
        )

    if repository is None:
        repository = MySQLRepository(
            database_config if database_config is not None else DatabaseConfig.from_env()
        )
    auth_manager = AuthManager(
        auth_config if auth_config is not None else AuthConfig.from_env()
    )
    maintenance = (
        maintenance_config
        if maintenance_config is not None
        else MaintenanceConfig.from_env()
    )
    app.extensions["doontime_repository"] = repository
    app.extensions["doontime_auth_manager"] = auth_manager
    app.extensions["doontime_maintenance_config"] = maintenance
    app.register_blueprint(
        create_v1_blueprint(repository, auth_manager, maintenance),
        url_prefix="/api/v1",
    )

    @app.errorhandler(HTTPException)
    def handle_http_error(error: HTTPException):
        return {
            "error": {
                "code": error.name.lower().replace(" ", "_"),
                "message": error.description,
            }
        }, error.code

    @app.errorhandler(InternalServerError)
    def handle_internal_server_error(error: InternalServerError):
        app.logger.exception("Unhandled internal server error path=%s", request.path)
        return {
            "error": {
                "code": "internal_server_error",
                "message": "An unexpected server error occurred.",
            }
        }, 500

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000, debug=False)
