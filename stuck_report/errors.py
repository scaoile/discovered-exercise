class StuckReportError(Exception):
    """A handled failure that should be shown to the Office Manager."""


class ConfigError(StuckReportError):
    pass


class ExportError(StuckReportError):
    pass


class EvaluationError(StuckReportError):
    pass
