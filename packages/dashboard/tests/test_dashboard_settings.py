import pytest
from pydantic import ValidationError

from conftest import ENVIRONMENT
from dashboard.settings import DashboardSettings


def test_all_settings_fields_have_isolated_test_environment_values():
    for field_name in DashboardSettings.model_fields:
        variable_name = field_name.upper()
        assert variable_name in ENVIRONMENT, (
            f"missing test environment variable: {variable_name}"
        )


def test_refresh_interval_must_be_positive():
    values = {
        field: ENVIRONMENT[field.upper()]
        for field in DashboardSettings.model_fields
    }
    values["dashboard_refresh_seconds"] = 0
    with pytest.raises(ValidationError):
        DashboardSettings(**values)
