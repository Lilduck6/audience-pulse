"""After the tests, no account or database of theirs stays on the MongoDB server."""

import pytest
from infra.mongo_cleanup import remove_test_data

from pulse_data.mongo import AlertsAdmin


def test_the_test_accounts_roles_and_databases_are_removed(
    alerts_admin: AlertsAdmin, mongo_passwords: dict[str, str]
) -> None:
    try:
        remove_test_data(alerts_admin, mongo_passwords)

        for org_id in mongo_passwords:
            database = alerts_admin.database(org_id)
            assert database.command("usersInfo")["users"] == []
            assert database.command("rolesInfo")["roles"] == []
            assert database.name not in database.client.list_database_names()
    finally:
        # The tests that follow expect the accounts.
        alerts_admin.setup(mongo_passwords)


def test_anything_not_named_for_tests_is_left_alone(mongo_admin_url: str) -> None:
    admin = AlertsAdmin(mongo_admin_url, prefix="pulse", timeout_ms=5_000)
    try:
        with pytest.raises(RuntimeError, match="not a test"):
            remove_test_data(admin, ["boreal"])
    finally:
        admin.close()
