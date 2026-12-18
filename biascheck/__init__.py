"""biascheck: flag behavioural biases in a trade journal."""

__version__ = "2.0.0"

from .detectors import Config, Finding  # noqa: E402
from .journal import Trade, load_journal  # noqa: E402
from .report import analyze  # noqa: E402

__all__ = ["Config", "Finding", "Trade", "analyze", "load_journal", "__version__"]
