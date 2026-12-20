import pytest
from pydantic import ValidationError

from app.core.config import DEV_JWT_SECRET_KEY, DEV_MASTER_KEY, Settings

REAL_JWT = "a-real-secret-that-is-long-enough-0123456789"
REAL_MASTER = "q8lJ2r1d0lXxS9dJ5vQh4mWm6c2jYc7qk3Q0p9n8Z1A="


def test_dev_defaults_are_allowed_locally():
    settings = Settings(environment="local", _env_file=None)

    assert settings.jwt_secret_key == DEV_JWT_SECRET_KEY
    assert settings.master_key == DEV_MASTER_KEY


@pytest.mark.parametrize(
    ("jwt_secret_key", "master_key", "named"),
    [
        (DEV_JWT_SECRET_KEY, REAL_MASTER, "CAREERPILOT_JWT_SECRET_KEY"),
        (REAL_JWT, DEV_MASTER_KEY, "CAREERPILOT_MASTER_KEY"),
    ],
)
def test_dev_secrets_are_rejected_outside_dev(jwt_secret_key, master_key, named):
    with pytest.raises(ValidationError, match=named):
        Settings(
            environment="production",
            jwt_secret_key=jwt_secret_key,
            master_key=master_key,
            _env_file=None,
        )


def test_real_secrets_are_accepted_in_production():
    settings = Settings(
        environment="production",
        jwt_secret_key=REAL_JWT,
        master_key=REAL_MASTER,
        _env_file=None,
    )

    assert settings.environment == "production"
