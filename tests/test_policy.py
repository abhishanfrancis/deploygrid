import pytest

from scripts.scan import evaluate


@pytest.mark.parametrize("severity,threshold,passes", [
    ("CRITICAL", "critical", False),
    ("CRITICAL", "high", False),
    ("HIGH", "high", False),
    ("MEDIUM", "high", True),
    ("LOW", "low", False),
])
def test_policy(severity, threshold, passes):
    report = {"ArtifactName": "image", "Results": [{"Vulnerabilities": [{"Severity": severity}]}]}
    summary = evaluate(report, threshold)
    assert summary[severity.lower()] == 1
    assert summary["passed"] is passes


@pytest.mark.parametrize("report", [{}, {"Results": []}, {"ArtifactName": "image", "Results": [{}]}])
def test_invalid_report_or_threshold(report):
    with pytest.raises(ValueError):
        evaluate(report, "disabled" if report.get("ArtifactName") else "high")
