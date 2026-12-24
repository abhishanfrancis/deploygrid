"""Turn a Trivy vulnerability report into the small, fail-closed release contract."""
import json
import sys
from collections import Counter
from pathlib import Path


def evaluate(report: dict, threshold: str) -> dict:
    if not report.get("Results") or not report.get("ArtifactName"):
        raise ValueError("Missing Trivy results")
    levels = ["critical", "high", "medium", "low"]
    if threshold not in levels:
        raise ValueError("Expected critical, high, medium or low")
    findings = Counter(
        vulnerability["Severity"].lower()
        for result in report["Results"]
        for vulnerability in result.get("Vulnerabilities", [])
    )
    counts = {level: findings[level] for level in levels}
    return {**counts, "passed": not any(counts[level] for level in levels[:levels.index(threshold) + 1])}


if __name__ == "__main__":
    summary = evaluate(json.loads(Path(sys.argv[1]).read_text(encoding="utf8")), sys.argv[2])
    print(json.dumps(summary))
    Path(sys.argv[3]).write_text(json.dumps(summary), encoding="utf8")
    if not summary["passed"]:
        sys.exit("Vulnerability policy rejected the image")
