import rulecascade


def test_package_exposes_its_version() -> None:
    assert rulecascade.__version__.startswith("0.")
