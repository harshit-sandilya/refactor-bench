"""Behavioural tests for levels.py and reports.py (read-only)."""

from levels import on_hand, reorder_list
from reports import daily_net, movement_report


def mv(mid, sku, kind, qty, date="2024-03-01", wh="North", voided=False):
    return {"id": mid, "sku": sku, "kind": kind, "qty": qty,
            "warehouse": wh, "date": date, "voided": voided}


JOURNAL = [
    mv("M1", "bolt-6", "receipt", 40),
    mv("M2", " nut-6 ", "receipt", "25"),
    mv("M3", "BOLT-6", "issue", 12, date="2024-03-02"),
    mv("M4", "washer", "transfer_in", 10, date="2024-03-02", wh=" north "),
    mv("M5", "washer", "transfer_out", 4, date="2024-03-03"),
    mv("M6", "nut-6", "adjust", -3, date="2024-03-03"),
    mv("M7", "bolt-6", "receipt", 100, wh="South"),
    mv("M8", "bolt-6", "issue", 5, voided=True),
    mv("M3", "bolt-6", "issue", 12, date="2024-03-02"),   # duplicate id
    mv("M9", "nut-6", "issue", "lots"),                     # unparseable
    mv("M10", "nut-6", "scrap", 2),                         # unknown kind
    mv("M11", "nut-6", "issue", 0),                         # zero issue
    mv("M12", "nut-6", "adjust", 0),                        # zero adjust
    mv("M13", "gear", "receipt", -5),                       # negative receipt
    {"id": "M14", "sku": None, "kind": "receipt", "qty": 1, "warehouse": "north"},
    {"id": "M15", "sku": "gear", "kind": "receipt", "qty": 1},
    mv("M16", "washer", "adjust", 2, date="2024-03-01"),
]


def test_on_hand_levels():
    assert on_hand(JOURNAL, "north") == {"BOLT-6": 28, "NUT-6": 22, "WASHER": 8}


def test_on_hand_other_warehouse():
    assert on_hand(JOURNAL, " SOUTH") == {"BOLT-6": 100}


def test_on_hand_preserves_first_seen_order():
    assert list(on_hand(JOURNAL, "north")) == ["BOLT-6", "NUT-6", "WASHER"]


def test_on_hand_voided_does_not_claim_id():
    journal = [mv("X", "a", "receipt", 5, voided=True), mv("X", "a", "receipt", 7)]
    assert on_hand(journal, "north") == {"A": 7}


def test_on_hand_duplicate_id_in_other_warehouse_still_blocks():
    journal = [mv("Y", "a", "receipt", 5, wh="south"), mv("Y", "a", "receipt", 7)]
    assert on_hand(journal, "north") == {}


def test_on_hand_empty():
    assert on_hand([], "north") == {}


def test_reorder_list_worst_first():
    mins = {"BOLT-6": 50, "NUT-6": 20, "WASHER": 10, "GEAR": 5}
    assert reorder_list(JOURNAL, "north", mins) == [
        ("BOLT-6", 28, 22),
        ("GEAR", 0, 5),
        ("WASHER", 8, 2),
    ]


def test_reorder_list_ties_by_sku():
    mins = {"ZIP": 3, "AXLE": 3}
    assert reorder_list([], "north", mins) == [("AXLE", 0, 3), ("ZIP", 0, 3)]


def test_reorder_list_default_has_no_minimums():
    assert reorder_list(JOURNAL, "north") == []


def test_reorder_list_negative_stock():
    journal = [mv("A", "cog", "adjust", -4)]
    assert reorder_list(journal, "north", {"COG": 0}) == [("COG", -4, 4)]


def test_movement_report_lines():
    assert movement_report(JOURNAL, " North ") == (
        "Journal\n"
        "warehouse: north\n"
        "2024-03-01 BOLT-6   receipt        +40 -> 40\n"
        "2024-03-01 NUT-6    receipt        +25 -> 25\n"
        "2024-03-02 BOLT-6   issue          -12 -> 28\n"
        "2024-03-02 WASHER   transfer_in    +10 -> 10\n"
        "2024-03-03 WASHER   transfer_out    -4 -> 6\n"
        "2024-03-03 NUT-6    adjust          -3 -> 22\n"
        "2024-03-01 WASHER   adjust          +2 -> 8\n"
    )


def test_movement_report_missing_date():
    journal = [{"id": "Q", "sku": "pin", "kind": "receipt", "qty": 3, "warehouse": "north"}]
    assert movement_report(journal, "north") == (
        "Journal\nwarehouse: north\n? PIN      receipt         +3 -> 3\n"
    )


def test_movement_report_empty():
    assert movement_report([], "east") == "Journal\nwarehouse: east\n"


def test_daily_net_sorted_by_date():
    assert daily_net(JOURNAL, "north") == [
        ("2024-03-01", 67, 0),
        ("2024-03-02", 10, 12),
        ("2024-03-03", 0, 7),
    ]


def test_daily_net_other_warehouse():
    assert daily_net(JOURNAL, "south") == [("2024-03-01", 100, 0)]


def test_daily_net_empty():
    assert daily_net([], "north") == []
