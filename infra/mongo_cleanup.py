"""Remove what the test suite created on the MongoDB server."""

from collections.abc import Iterable

from pulse_data.mongo import AlertsAdmin

_TEST_NAMES = "pulse_test_"


def remove_test_data(admin: AlertsAdmin, org_ids: Iterable[str]) -> None:
    """Delete the test accounts, roles and databases; refuse anything not named for tests."""
    for org_id in org_ids:
        database = admin.database(org_id)
        if not database.name.startswith(_TEST_NAMES):
            raise RuntimeError(f"Refusing to delete {database.name!r}: not a test database")
        database.command("dropAllUsersFromDatabase")
        database.command("dropAllRolesFromDatabase")
        database.client.drop_database(database.name)
