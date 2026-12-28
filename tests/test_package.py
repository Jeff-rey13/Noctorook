from importlib.metadata import version


def test_installed_package_reports_a_version():
    assert version("noctorook")
