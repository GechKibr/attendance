from app.models.api import ScanResult


def test_every_result_has_severity_and_message():
    for result in ScanResult:
        assert result.severity in {"success", "info", "warning", "error"}
        assert result.default_message


def test_retryable_results_are_warnings():
    for result in (ScanResult.NO_FACE, ScanResult.LOW_QUALITY, ScanResult.LIVENESS_FAILED):
        assert result.severity == "warning"
