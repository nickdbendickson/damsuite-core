"""Install-root rules. Nothing is installed."""

import pytest

from damsuite_core.install import InstallError, anuga_choice, check_root


def test_a_short_root_is_accepted():
    assert check_root(r"C:\dwr") is None
    assert check_root("/opt/dwr") is None


@pytest.mark.parametrize("path", [r"C:\Users\Me\My Dams", "~/dwr", "file:///C:/dwr", "C:\\" + ("a" * 80)])
def test_the_paths_that_failed_the_pc_install_are_refused(path):
    with pytest.raises(InstallError):
        check_root(path)


def test_anuga_flags():
    assert anuga_choice([]) == "both"
    assert anuga_choice(["-OnlyAnuga"]) == "anuga"
    assert anuga_choice(["-SkipAnuga"]) == "lisflood"
    with pytest.raises(InstallError):
        anuga_choice(["-OnlyAnuga", "-SkipAnuga"])
