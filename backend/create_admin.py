"""Create the first administrator interactively; the password is not echoed."""

from getpass import getpass

from mysql.connector.errors import Error as MySQLError

from backend.config import DatabaseConfig
from backend.database.mysql_repository import MySQLRepository
from backend.services.auth_service import create_user, validate_password


def main() -> None:
    try:
        repository = MySQLRepository(DatabaseConfig.from_env())
        user_count = repository.count_users()
    except RuntimeError:
        raise
    except MySQLError as error:
        if getattr(error, "errno", None) == 1045:
            raise RuntimeError(
                "MySQL authentication failed (error 1045). Verify the "
                "DOONTIME_DB_USER and DOONTIME_DB_PASSWORD values, the "
                "database account host grant, and DOONTIME_DB_HOST."
            ) from error
        raise RuntimeError(
            f"MySQL connection failed (error {getattr(error, 'errno', 'unknown')}). "
            "Verify MySQL availability, host, port, database name, and account grants."
        ) from error
    if user_count != 0:
        raise RuntimeError(
            "Administrator bootstrap is allowed only when the users table is empty."
        )
    email = input("Administrator email: ")
    password = getpass("Administrator password (12+ characters): ")
    confirmation = getpass("Confirm administrator password: ")
    if password != confirmation:
        raise ValueError("Passwords do not match.")
    validate_password(password)
    user = create_user(repository, email, password, role="admin")
    print(f"Administrator created: {user['email']}")


if __name__ == "__main__":
    main()
