"""Create the first administrator interactively; the password is not echoed."""

from getpass import getpass

from backend.config import DatabaseConfig
from backend.database.mysql_repository import MySQLRepository
from backend.services.auth_service import create_user, validate_password


def main() -> None:
    repository = MySQLRepository(DatabaseConfig.from_env())
    if repository.count_users() != 0:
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
