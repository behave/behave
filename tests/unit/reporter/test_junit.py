"""Tests for JUnitReporter."""

from unittest.mock import patch, mock_open
from xml.etree import ElementTree

import pytest

from behave.model_type import Status
from behave.parser import parse_feature
from behave.reporter.junit import JUnitReporter


def test_feature_closes_report_file(mock_config, feature):
    """Verify the report file handle is deterministically closed."""
    reporter = JUnitReporter(mock_config)
    m = mock_open()

    with patch("builtins.open", m):
        reporter.feature(feature)

    handle = m()
    handle.__exit__.assert_called()


def test_feature_writes_report_file(mock_config, feature, tmp_path):
    """Verify the report file is actually written."""
    reporter = JUnitReporter(mock_config)

    reporter.feature(feature)

    report_files = list(tmp_path.glob("TESTS-*.xml"))
    assert len(report_files) == 1
    content = report_files[0].read_bytes()
    assert b"Test Feature" in content


def test_feature_creates_missing_report_directory(mock_config, feature, tmp_path):
    """Verify that multiple directory levels are created at once."""
    report_dir = tmp_path / "reports" / "junit"
    mock_config.junit_directory = str(report_dir)
    reporter = JUnitReporter(mock_config)

    reporter.feature(feature)

    assert len(list(report_dir.glob("TESTS-*.xml"))) == 1


@pytest.mark.parametrize("show_skipped", [False, True])
def test_untested_scenario_after_stop(mock_config, tmp_path, show_skipped):
    mock_config.show_skipped = show_skipped
    feature = parse_feature("""
        Feature: Stop on failure
          Scenario: First
            Given a failing step
          Scenario: Second
            Given a step that never runs
    """, filename="features/stop.feature")
    feature.scenarios[0].steps[0].status = Status.failed

    JUnitReporter(mock_config).feature(feature)

    suite = ElementTree.parse(next(tmp_path.glob("TESTS-*.xml"))).getroot()
    assert suite.get("failures") == "1"
    assert suite.get("tests") == ("2" if show_skipped else "1")
    assert suite.get("skipped") == ("1" if show_skipped else "0")
    assert suite.find("testcase[@name='First']/failure") is not None
    second = suite.find("testcase[@name='Second']")
    if show_skipped:
        assert second.find("skipped") is not None
    else:
        assert second is None


@pytest.mark.parametrize("first, second", [("known", "missing"), ("missing", "known")])
def test_dry_run_reports_undefined_step_with_no_skipped(
        mock_config, tmp_path, first, second):
    mock_config.show_skipped = False
    feature = parse_feature(f"""
        Feature: Dry run
          Scenario: Probe
            Given {first}
            And {second}
    """, filename="features/dry_run.feature")
    scenario = feature.scenarios[0]
    scenario.was_dry_run = True
    for step in scenario.steps:
        step.status = Status.undefined if step.name == "missing" else Status.untested

    JUnitReporter(mock_config).feature(feature)

    suite = ElementTree.parse(next(tmp_path.glob("TESTS-*.xml"))).getroot()
    assert suite.get("tests") == "1"
    assert suite.get("errors") == "1"
    assert suite.get("failures") == "0"
    assert suite.get("skipped") == "0"
    case = suite.find("testcase")
    assert case.get("status") == "error"
    assert "missing" in case.find("error").text
    assert case.find("skipped") is None


def test_feature_tolerates_concurrently_created_report_directory(
        mock_config, feature, tmp_path):
    """Verify that a report directory, that another process creates between
    an existence check and its creation, does not cause an error.

    Several behave processes may use the same JUnit report directory.
    """
    reporter = JUnitReporter(mock_config)

    # -- SIMULATE RACE: Directory does not exist when checked, but exists
    # when it should be created (here: tmp_path exists already).
    with patch("os.path.exists", return_value=False):
        reporter.feature(feature)

    assert len(list(tmp_path.glob("TESTS-*.xml"))) == 1
