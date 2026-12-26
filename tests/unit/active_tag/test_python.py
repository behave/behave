"""
Unit tests for :mod:`behave.active_tag.python`.
"""

import logging
import operator
import pytest

from behave.active_tag.python import (
    ACTIVE_TAG_VALUE_PROVIDER,
    PYTHON_VERSION,
    VersionValueObject,
)
from behave.tag_matcher import ActiveTagMatcher


class TestVersionValueObject:
    @pytest.mark.parametrize(
        "raw_value, expected_tuple",
        [
            ("3.12", (3, 12)),
            ("1.10.2", (1, 10, 2)),
            ((3, 12), (3, 12)),
            ((1, 10, 2), (1, 10, 2)),
        ],
    )
    def test_init_converts_string_version_to_tuple(self, raw_value, expected_tuple):
        value_obj = VersionValueObject(raw_value)
        assert value_obj.value == expected_tuple
        assert value_obj.compare is operator.eq

    def test_init_with_compare_none_uses_operator_eq(self):
        value_obj = VersionValueObject("3.12", None)
        assert value_obj.value == (3, 12)
        assert value_obj.compare is operator.eq
        assert value_obj.matches("3.12") is True
        assert value_obj.matches("3.11") is False

    def test_init_accepts_compare_keyword_argument(self):
        value_obj = VersionValueObject("3.12", compare=operator.le)
        assert value_obj.value == (3, 12)
        assert value_obj.compare is operator.le
        assert value_obj.matches("3.12") is True
        assert value_obj.matches("3.13") is True
        assert value_obj.matches("3.11") is False

    def test_init_with_callable_value(self):
        value_obj = VersionValueObject(lambda: (3, 12), operator.ge)
        assert value_obj.value == (3, 12)
        assert value_obj.matches("3.10") is True
        assert value_obj.matches("3.13") is False

    def test_init_with_invalid_string_raises_value_error(self):
        with pytest.raises(ValueError):
            VersionValueObject("not-a-version")

    def test_init_with_non_callable_compare_raises_type_error(self):
        with pytest.raises(TypeError):
            VersionValueObject("3.12", "not-callable")

    def test_does_not_define_broken_dunder_int(self):
        value_obj = VersionValueObject((3, 12))
        assert not hasattr(VersionValueObject, "__int__")
        with pytest.raises(TypeError, match="int\\(\\) argument"):
            int(value_obj)

    @pytest.mark.parametrize(
        "current_version, compare, tag_value, expected",
        [
            ("1.10", operator.ge, "1.2", True),
            ("1.10", operator.ge, "1.10", True),
            ("1.10", operator.ge, "1.11", False),
            ("1.10", operator.le, "1.10", True),
            ("1.10", operator.le, "2.0", True),
            ("1.10", operator.le, "1.9", False),
            ("3.12", operator.eq, "3.12", True),
            ("3.12", operator.eq, "3.13", False),
            ((3, 12), operator.ge, (3, 10), True),
            ((3, 12), operator.ge, (3, 13), False),
        ],
    )
    def test_matches_version_comparisons(
        self, current_version, compare, tag_value, expected
    ):
        value_obj = VersionValueObject(current_version, compare)
        result = value_obj.matches(tag_value)
        assert result is expected

    @pytest.mark.parametrize("bad_tag_value", ["not-a-version", "", "3.x", 123, None])
    def test_matches_returns_false_on_conversion_error(self, bad_tag_value, caplog):
        value_obj = VersionValueObject("3.12", operator.ge)
        with caplog.at_level(logging.ERROR, logger="behave.active_tags"):
            result = value_obj.matches(bad_tag_value)
        assert result is False
        assert "TYPE CONVERSION ERROR" in caplog.text

    def test_to_version_tuple_rejects_unsupported_type(self):
        with pytest.raises(TypeError):
            VersionValueObject.to_version_tuple(312)


class TestVersionValueObjectWithActiveTagMatcher:
    @pytest.mark.parametrize(
        "tags, expected_should_run",
        [
            (["use.with_app.min_version=1.2"], True),
            (["use.with_app.min_version=1.10"], True),
            (["use.with_app.min_version=1.11"], False),
            (["use.with_app.max_version=2.0"], True),
            (["use.with_app.max_version=1.10"], True),
            (["use.with_app.max_version=1.9"], False),
            (["use.with_app.version=1.10"], True),
            (["use.with_app.version=1.9"], False),
            (["not.with_app.min_version=1.2"], False),
            (["not.with_app.min_version=2.0"], True),
            (["use.with_app.min_version=invalid"], False),
        ],
    )
    def test_active_tag_matcher_with_string_version_provider(
        self, tags, expected_should_run
    ):
        value_provider = {
            "app.version": VersionValueObject("1.10"),
            "app.min_version": VersionValueObject("1.10", operator.ge),
            "app.max_version": VersionValueObject("1.10", operator.le),
        }
        matcher = ActiveTagMatcher(value_provider)
        assert matcher.should_run_with_tags(tags) is expected_should_run
        assert matcher.should_skip_with_tags(tags) is (not expected_should_run)

    def test_builtin_python_version_provider(self):
        matcher = ActiveTagMatcher(ACTIVE_TAG_VALUE_PROVIDER)
        current = "%d.%d" % PYTHON_VERSION
        next_major = "%d.0" % (PYTHON_VERSION[0] + 1)
        min_current = "use.with_python.min_version=%s" % current
        min_next = "use.with_python.min_version=%s" % next_major
        max_current = "use.with_python.max_version=%s" % current
        assert matcher.should_run_with_tags([min_current]) is True
        assert matcher.should_run_with_tags([min_next]) is False
        assert matcher.should_run_with_tags([max_current]) is True
        assert matcher.should_run_with_tags(["use.with_python.max_version=2.7"]) is False
