"""Load a trade journal (CSV or JSON) into a list of closed trades."""

from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path


class JournalError(ValueError):
    """Raised when a journal cannot be read or a row is malformed."""


# Canonical field -> accepted column names (after normalisation).
ALIASES: dict[str, list[str]] = {
    "id": ["id", "trade_id", "trade", "no", "#"],
    "symbol": ["symbol", "ticker", "instrument", "asset", "market", "pair"],
    "side": ["side", "direction", "long_short", "position"],
    "entry_time": ["entry_time", "entry_date", "entry_datetime", "open_time", "opened", "opened_at", "date_in", "time_in"],
    "exit_time": ["exit_time", "exit_date", "exit_datetime", "close_time", "closed", "closed_at", "date_out", "time_out"],
    "entry_price": ["entry_price", "entry", "open_price", "price_in", "avg_entry"],
    "exit_price": ["exit_price", "exit", "close_price", "price_out", "avg_exit"],
    "quantity": ["quantity", "qty", "size", "shares", "contracts", "units", "lots"],
    "fees": ["fees", "fee", "commission", "commissions", "costs"],
    "pnl": ["pnl", "p&l", "p/l", "profit", "net_pnl", "realized_pnl", "profit_loss"],
    "stop": ["stop", "stop_loss", "sl", "planned_stop", "initial_stop"],
    "target": ["target", "take_profit", "tp", "planned_target"],
    "setup": ["setup", "strategy", "playbook", "tag", "tags"],
    "notes": ["notes", "note", "comment", "comments", "journal", "reason", "thoughts", "emotions"],
}

_DATE_FORMATS = [
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%d",
    "%Y/%m/%d %H:%M:%S",
    "%Y/%m/%d %H:%M",
    "%Y/%m/%d",
    "%m/%d/%Y %H:%M:%S",
    "%m/%d/%Y %H:%M",
    "%m/%d/%Y %I:%M %p",
    "%m/%d/%Y",
    "%d.%m.%Y %H:%M",
    "%d.%m.%Y",
]


@dataclass
class Trade:
    """One closed round-trip trade."""

    id: str
    symbol: str
    side: str  # "long" or "short"
    entry_time: datetime
    exit_time: datetime
    entry_price: float | None
    exit_price: float | None
    quantity: float
    fees: float = 0.0
    stop: float | None = None
    target: float | None = None
    setup: str = ""
    notes: str = ""
    pnl_override: float | None = None

    @property
    def direction(self) -> int:
        return 1 if self.side == "long" else -1

    @property
    def pnl(self) -> float:
        if self.pnl_override is not None:
            return self.pnl_override
        assert self.entry_price is not None and self.exit_price is not None
        return (self.exit_price - self.entry_price) * self.quantity * self.direction - self.fees

    @property
    def is_win(self) -> bool:
        return self.pnl > 0

    @property
    def is_loss(self) -> bool:
        return self.pnl < 0

    @property
    def hold(self) -> timedelta:
        return self.exit_time - self.entry_time

    @property
    def notional(self) -> float:
        """Position size in money terms (falls back to raw quantity)."""
        if self.entry_price:
            return abs(self.entry_price * self.quantity)
        return abs(self.quantity)

    @property
    def planned_risk(self) -> float | None:
        if self.stop is None or self.entry_price is None:
            return None
        risk = abs(self.entry_price - self.stop) * self.quantity
        return risk or None

    @property
    def r_multiple(self) -> float | None:
        risk = self.planned_risk
        return self.pnl / risk if risk else None

    @property
    def planned(self) -> bool:
        """True when the trader tagged the trade #planned (in notes or setup): an intentional
        scale-in, a planned swing hold, a deliberate size change. Such trades are left out of
        the behaviour checks, except the stop check, because breaking a stop breaks the plan."""
        return bool(_PLANNED.search(f"{self.notes} {self.setup}"))

    def label(self) -> str:
        return f"#{self.id} {self.symbol}"


_PLANNED = re.compile(r"#planned\b", re.IGNORECASE)


def _norm_key(key: str) -> str:
    return re.sub(r"[\s\-]+", "_", key.strip().lower())


def parse_number(raw: object) -> float | None:
    if raw is None:
        return None
    if isinstance(raw, (int, float)):
        return float(raw)
    s = str(raw).strip()
    if not s or s.lower() in {"na", "n/a", "none", "null", "-"}:
        return None
    negative = s.startswith("(") and s.endswith(")")
    s = re.sub(r"[()$€£¥,\s]", "", s)
    try:
        value = float(s)
    except ValueError as exc:
        raise JournalError(f"not a number: {raw!r}") from exc
    return -value if negative else value


def parse_datetime(raw: object) -> datetime:
    s = str(raw or "").strip()
    if not s:
        raise JournalError("missing date/time")
    dt: datetime | None = None
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        for fmt in _DATE_FORMATS:
            try:
                dt = datetime.strptime(s, fmt)
                break
            except ValueError:
                continue
    if dt is None:
        raise JournalError(f"unrecognised date/time: {raw!r}")
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def _parse_side(raw: object, quantity: float | None) -> str:
    s = str(raw or "").strip().lower()
    if s in {"short", "sell", "s", "sell short", "short sell", "-1"}:
        return "short"
    if s in {"long", "buy", "l", "b", "1", ""}:
        if not s and quantity is not None and quantity < 0:
            return "short"
        return "long"
    raise JournalError(f"unrecognised side: {raw!r} (use long/short or buy/sell)")


def _canonicalise(row: dict) -> dict:
    lookup = {_norm_key(str(k)): v for k, v in row.items() if k is not None}
    out = {}
    for field, names in ALIASES.items():
        for name in names:
            if name in lookup and lookup[name] not in (None, ""):
                out[field] = lookup[name]
                break
    return out


def trade_from_row(row: dict, row_no: int) -> Trade:
    data = _canonicalise(row)
    try:
        quantity = parse_number(data.get("quantity"))
        entry_price = parse_number(data.get("entry_price"))
        exit_price = parse_number(data.get("exit_price"))
        pnl = parse_number(data.get("pnl"))
        if pnl is None and (entry_price is None or exit_price is None or quantity is None):
            raise JournalError("need entry_price, exit_price and quantity (or a pnl column)")
        entry_time = parse_datetime(data.get("entry_time"))
        exit_time = parse_datetime(data.get("exit_time") or data.get("entry_time"))
        if exit_time < entry_time:
            raise JournalError("exit_time is before entry_time")
        return Trade(
            id=str(data.get("id") or row_no),
            symbol=str(data.get("symbol") or "?").strip().upper(),
            side=_parse_side(data.get("side"), quantity),
            entry_time=entry_time,
            exit_time=exit_time,
            entry_price=entry_price,
            exit_price=exit_price,
            quantity=abs(quantity) if quantity is not None else 1.0,
            fees=abs(parse_number(data.get("fees")) or 0.0),
            stop=parse_number(data.get("stop")),
            target=parse_number(data.get("target")),
            setup=str(data.get("setup") or "").strip(),
            notes=str(data.get("notes") or "").strip(),
            pnl_override=pnl,
        )
    except JournalError as exc:
        raise JournalError(f"row {row_no}: {exc}") from None


def load_rows(rows: list[dict]) -> list[Trade]:
    trades = [trade_from_row(row, i) for i, row in enumerate(rows, start=1)]
    seen: dict[str, int] = {}
    for t in trades:  # make ids unique so findings can reference them
        if t.id in seen:
            seen[t.id] += 1
            t.id = f"{t.id}-{seen[t.id]}"
        else:
            seen[t.id] = 1
    return sorted(trades, key=lambda t: (t.entry_time, t.exit_time))


def load_journal(path: str | Path) -> list[Trade]:
    path = Path(path)
    if not path.exists():
        raise JournalError(f"file not found: {path}")
    text = path.read_text(encoding="utf-8-sig")
    if path.suffix.lower() == ".json":
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise JournalError(f"invalid JSON: {exc}") from None
        if isinstance(data, dict):
            data = data.get("trades", [])
        if not isinstance(data, list):
            raise JournalError("JSON must be a list of trades or {\"trades\": [...]}")
        rows = data
    else:
        sample = text[:4096]
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        except csv.Error:
            dialect = csv.excel
        rows = list(csv.DictReader(io.StringIO(text, newline=""), dialect=dialect))
    if not rows:
        raise JournalError("journal has no trades")
    return load_rows(rows)
