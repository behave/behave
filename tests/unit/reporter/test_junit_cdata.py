"""Tests for the CDATA support of the JUnitReporter XML serialization."""

from io import BytesIO
from xml.etree import ElementTree

from behave.reporter.junit import CDATA, ElementTreeWithCDATA


def test_write_xml_with_cdata_section():
    """Verify that CDATA sections and normal elements are serialized.

    Python 3.16 passes an additional argument to the XML serializer.
    """
    suite = ElementTree.Element("testsuite", name="Test Feature")
    case = ElementTree.SubElement(suite, "testcase", name="Scenario")
    stdout = ElementTree.SubElement(case, "system-out")
    stdout.append(CDATA("Captured stdout:\nHello <world> & ]]> done"))
    ElementTree.SubElement(case, "skipped")
    output = BytesIO()

    ElementTreeWithCDATA(suite).write(output, "UTF-8")

    assert output.getvalue().decode("UTF-8") == (
        '<testsuite name="Test Feature"><testcase name="Scenario">'
        "<system-out>\n<![CDATA[Captured stdout:\nHello <world> & ]]&gt; done]]>\n"
        "</system-out><skipped /></testcase></testsuite>"
    )
