"""Flask application factory for the DO0NTIME REST API."""

from flask import Flask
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
        return {
            "error": {
                "code": "internal_server_error",
                "message": "An unexpected server error occurred.",
            }
        }, 500

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000, debug=False)
