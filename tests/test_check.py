from tablebrief.check import CLOSE, UNVERIFIED, VERIFIED, WRONG, check, claims, matches
from tablebrief.table import from_rows


def table():
    rows = [["Region", "Segment", "Sales", "Discount", "Member"]]
    data = [
        ("North", "Retail", 1200.0, 0.1, "Yes"),
        ("North", "Retail", 800.0, 0.2, "No"),
        ("South", "Business", 3000.0, 0.0, "Yes"),
        ("South", "Retail", 500.0, 0.3, "No"),
        ("East", "Business", 1500.0, 0.1, "Yes"),
    ]
    for _ in range(2):
        rows += [list(r) for r in data]
    return from_rows(rows, "sales.csv")


def verdicts(answer):
    return [(r.claim.raw, r.verdict, r.computation) for r in check(answer, table())]


def test_claims_skip_list_markers_years_and_dates():
    found = claims("1. In 2024 sales were $14,000 on 03/05.\n2. Margin was 12.5%.")
    assert [(c.raw, c.value, c.percent) for c in found] == [
        ("$14,000", 14000.0, False),
        ("12.5%", 12.5, True),
    ]


def test_units_and_negative():
    found = claims("Revenue hit $1.2M while losses were -$3k.")
    assert [c.value for c in found] == [1_200_000.0, -3000.0]


def test_rounding():
    c = claims("about $14,000")[0]
    assert matches(c, 14000.4) == VERIFIED
    assert matches(c, 13990) == VERIFIED  # 14,000 is a round number
    assert matches(c, 13600) == CLOSE
    assert matches(c, 10000) is None


def test_total_group_and_share():
    result = verdicts("Total sales were $14,000. The South region sold $7,000, about 50% of all sales.")
    assert result[0][1] == VERIFIED and result[0][2] == "sum of Sales"
    assert result[1] == ("$7,000", VERIFIED, "sum of Sales where Region = South")
    assert result[2][1] == VERIFIED and result[2][2].startswith("share of Sales total where Region = South")


def test_wrong_number_shows_the_real_one():
    result = check("North sales were $4,500.", table())[0]
    assert result.verdict == WRONG and result.actual == 4000.0
    assert result.computation == "sum of Sales where Region = North"


def test_average_rate_said_as_percent():
    assert verdicts("The average discount was 14%.")[0][1] == VERIFIED


def test_bool_column_by_name():
    assert verdicts("Members bought $11,400 in total.")[0] == (
        "$11,400",
        VERIFIED,
        "sum of Sales where Member = Yes",
    )


def test_count_of_rows():
    assert verdicts("There are 10 orders, 4 of them from Business customers.")[0][1] == VERIFIED


def test_small_number_without_context_is_not_verified_by_chance():
    assert verdicts("We had 3 great ideas.")[0][1] == UNVERIFIED
