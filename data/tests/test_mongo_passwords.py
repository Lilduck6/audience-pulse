"""The preparation command only accepts MongoDB settings that are safe to use."""

import pytest

from pulse_data.__main__ import main
from pulse_data.mongo import AlertsAdmin, MongoSettingsError, mongo_passwords_from_env

BOREAL = "PULSE_MONGO_PASSWORD_BOREAL"
SEXTANT = "PULSE_MONGO_PASSWORD_SEXTANT"
GOOD = {BOREAL: "boreal-test-passphrase", SEXTANT: "sextant-test-passphrase"}
# Local only: the values written in .env.example, therefore known to anyone who reads it.
PUBLISHED = {
    BOREAL: "pulse_mongo_boreal_local_only",  # pragma: allowlist secret
    SEXTANT: "pulse_mongo_sextant_local_only",  # pragma: allowlist secret
}


def test_each_organisation_gets_its_own_password() -> None:
    assert mongo_passwords_from_env(GOOD) == {
        "boreal": GOOD[BOREAL],
        "sextant": GOOD[SEXTANT],
    }


def test_a_missing_password_is_refused_by_name() -> None:
    with pytest.raises(MongoSettingsError, match=SEXTANT):
        mongo_passwords_from_env({BOREAL: GOOD[BOREAL]})


@pytest.mark.parametrize(
    "value",
    [
        "",
        "short-one",
        "with@at-sign-inside",
        "with:colon-sign-inside",
        "with/slash-sign-inside",
        "with%41percent-inside",
        "with space-inside-it",
        "ends-with-a-newline\n",
    ],
)
def test_an_unusable_password_is_refused_without_quoting_it(value: str) -> None:
    with pytest.raises(MongoSettingsError, match=SEXTANT) as error:
        mongo_passwords_from_env(GOOD | {SEXTANT: value})
    assert not value or value not in str(error.value)


def test_two_organisations_cannot_share_a_password() -> None:
    with pytest.raises(MongoSettingsError, match="PULSE_MONGO_PASSWORD_") as error:
        mongo_passwords_from_env({BOREAL: GOOD[BOREAL], SEXTANT: GOOD[BOREAL]})
    assert GOOD[BOREAL] not in str(error.value)


@pytest.mark.parametrize("name", [BOREAL, SEXTANT])
def test_a_published_example_needs_a_declared_local_demonstration(name: str) -> None:
    environ = GOOD | {name: PUBLISHED[name]}
    with pytest.raises(MongoSettingsError, match=name) as error:
        mongo_passwords_from_env(environ)
    assert PUBLISHED[name] not in str(error.value)
    assert mongo_passwords_from_env(environ | {"PULSE_LOCAL_DEMO": "true"})


def test_the_published_administrator_example_is_not_an_organisation_password() -> None:
    published = "pulse_mongo_local_dev_only"  # pragma: allowlist secret
    with pytest.raises(MongoSettingsError, match=BOREAL):
        mongo_passwords_from_env(GOOD | {BOREAL: published})


@pytest.mark.parametrize(
    "written",
    ["pulse_mongo_local_dev_only", "pulse%5Fmongo%5Flocal%5Fdev%5Fonly"],
)
def test_the_published_administrator_password_needs_a_declared_local_demonstration(
    written: str,
) -> None:
    address = f"mongodb://pulse_admin:{written}@127.0.0.1:27017/?authSource=admin"
    environ = GOOD | {"MONGO_ADMIN_URL": address}
    with pytest.raises(MongoSettingsError, match="MONGO_ADMIN_URL") as error:
        mongo_passwords_from_env(environ)
    # Under Compose the address is built from this variable: it is the one to change.
    assert "PULSE_MONGO_ADMIN_PASSWORD" in str(error.value)
    assert written not in str(error.value)
    assert mongo_passwords_from_env(environ | {"PULSE_LOCAL_DEMO": "true"})


def test_an_organisation_cannot_reuse_the_administrator_password() -> None:
    address = f"mongodb://pulse_admin:{GOOD[BOREAL]}@127.0.0.1:27017"
    with pytest.raises(MongoSettingsError, match=BOREAL) as error:
        mongo_passwords_from_env(GOOD | {"MONGO_ADMIN_URL": address, "PULSE_LOCAL_DEMO": "true"})
    assert GOOD[BOREAL] not in str(error.value)


def test_an_unreadable_administrator_address_is_refused_without_quoting_it() -> None:
    address = "http://pulse_admin:do-not-print-me@localhost"  # pragma: allowlist secret
    with pytest.raises(MongoSettingsError, match="MONGO_ADMIN_URL") as error:
        AlertsAdmin.from_env({"MONGO_ADMIN_URL": address})
    assert "do-not-print-me" not in str(error.value)


def test_the_command_refuses_a_bad_password_before_connecting(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("PULSE_LOCAL_DEMO", raising=False)
    monkeypatch.setenv("MONGO_ADMIN_URL", "mongodb://127.0.0.1:1")
    monkeypatch.setenv(BOREAL, GOOD[BOREAL])
    monkeypatch.setenv(SEXTANT, "with@sign-and-more")
    assert main(["setup-alerts"]) == 2
    printed = capsys.readouterr().err
    assert SEXTANT in printed
    assert "with@sign" not in printed


def test_the_command_needs_the_administrator_address(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("MONGO_ADMIN_URL", raising=False)
    for name, value in GOOD.items():
        monkeypatch.setenv(name, value)
    assert main(["setup-alerts"]) == 2
    assert "MONGO_ADMIN_URL" in capsys.readouterr().err
