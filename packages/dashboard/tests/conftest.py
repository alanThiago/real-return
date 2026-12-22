import os


ENVIRONMENT = {
    "POSTGRES_HOST": "localhost",
    "POSTGRES_PORT": "5432",
    "REALRETURN_DB_NAME": "realreturn",
    "DASHBOARD_DB_USER": "dashboard_reader",
    "DASHBOARD_DB_PASSWORD": "dashboard_reader",
    "DASHBOARD_REFRESH_SECONDS": "60",
}

for name, value in ENVIRONMENT.items():
    os.environ[name] = value


from dashboard.settings import DashboardSettings  # noqa: E402


DashboardSettings.model_config["env_file"] = None
