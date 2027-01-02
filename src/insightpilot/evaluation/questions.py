"""Synthetic evaluation v2. The application never imports these expected intents."""

from dataclasses import dataclass

from insightpilot.ai.intent import (
    Action,
    Condition,
    Field,
    Group,
    Intent,
    Operator,
    Sort,
)
from insightpilot.ai.interpretation import SAMPLE_QUESTIONS

from .ask_benchmark import LIVE_EXPECTED


@dataclass(frozen=True)
class Case:
    question: str
    expected: Intent | None
    split: str = "core"


def revenue(group=Group.NONE, n=0, *filters, secondary=Group.NONE):
    return Intent(
        Action.REVENUE,
        group,
        secondary,
        filters,
        Sort.DESC if n > 0 else Sort.ASC if n < 0 else Sort.LABEL,
        abs(n) or None,
    )


R, C, M, H = Group.REGION, Group.CATEGORY, Group.MONTH, Group.CHANNEL
N = Group.NONE
NORTH = Condition(R, "north")
SOUTH = Condition(R, "south")
PEERS = Condition(R, "north", Operator.IN, ("south",))
PRODUCTS = Condition(C, "office", Operator.IN, ("travel",))
JAN = Condition(M, "2026-01")
FEB = Condition(M, "2026-02")
CORE = (
    Case("What is total revenue?", revenue()),
    Case("How many distinct orders?", Intent(Action.ORDERS)),
    Case("Average revenue", Intent(Action.MEAN)),
    Case("Row count", Intent(Action.ROWS)),
    Case("Revenue without duplicates", Intent(Action.COMPARE)),
    Case("Revenue by region and category", revenue(R, secondary=C)),
    Case("Top 2 categories in North region by revenue", revenue(C, 2, NORTH)),
    Case("North region revenue by month", revenue(M, 0, NORTH)),
    Case("What is the total revenue in January 2026?", revenue(N, 0, JAN)),
    Case("Sales for North region and February 2026", revenue(N, 0, NORTH, FEB)),
    Case("South region ka revenue kitna hai?", revenue(N, 0, SOUTH)),
    Case("Which region had the lowest sales?", revenue(R, -1)),
    Case("Revenue for region in North, South", revenue(N, 0, PEERS)),
    Case("Compare revenue by category in Office, Travel", revenue(C, 0, PRODUCTS)),
    Case(
        "Revenue where units > 3",
        revenue(N, 0, Condition(Field.UNITS, "3", Operator.GT)),
    ),
    Case(
        "Revenue by channel where units below 4",
        revenue(H, 0, Condition(Field.UNITS, "4", Operator.LT)),
    ),
    Case(
        "Revenue where units between 2 and 5 and North region",
        revenue(N, 0, Condition(Field.UNITS, "2", Operator.BETWEEN, ("5",)), NORTH),
    ),
    Case(
        "Revenue in 2026",
        revenue(
            N, 0, Condition(Field.DATE, "2026-01-01", Operator.BETWEEN, ("2026-12-31",))
        ),
    ),
    Case(
        "Revenue where date between 2026-01-01 and 2026-01-11",
        revenue(
            N, 0, Condition(Field.DATE, "2026-01-01", Operator.BETWEEN, ("2026-01-11",))
        ),
    ),
    Case(
        "Row count where revenue less than 150",
        Intent(Action.ROWS, filters=(Condition(Field.REVENUE, "150", Operator.LT),)),
    ),
    Case(
        "Total units for category Office",
        Intent(Action.UNITS, filters=(Condition(C, "office"),)),
    ),
    Case("Maximum revenue", Intent(Action.MAX)),
    Case("Minimum units", Intent(Action.MIN_UNITS)),
    Case("Which territory made the most sales?", revenue(R, 1)),
    Case(
        "Which geographical region performed best in terms of revenue?", revenue(R, 1)
    ),
    Case("Can you rank the regions according to their sales?", revenue(R, 20)),
    Case("Which product category contributed the least revenue?", revenue(C, -1)),
    Case("How much money did we generate from North?", revenue(N, 0, NORTH)),
    Case("Show January 2026 sales for the North region.", revenue(N, 0, JAN, NORTH)),
    Case("Compare the revenue of North and South.", revenue(R, 0, PEERS)),
    Case("Which category performed best in February 2026?", None, "ambiguous"),
    Case("Show the top two sales regions in descending order.", revenue(R, 2)),
    Case("Provide the average revenue for each category.", Intent(Action.MEAN, C)),
    Case("Which sales channel generated more revenue?", revenue(H, 1)),
    Case("North aur South region ka revenue compare karo.", revenue(R, 0, PEERS)),
    Case("Sabse zyada revenue kis region se aaya?", revenue(R, 1)),
    Case("January 2026 mein total sales kitni thi?", revenue(N, 0, JAN)),
    Case("Mujhe top 3 categories revenue ke hisab se dikhao.", revenue(C, 3)),
)
REJECT = (
    "Revenue in January",
    "Revenue in January 2025",
    "Top 2 categories in North region by revenue after tax",
    "Forecast tomorrow's sales",
    "What is profit by region?",
    "Revenue by customer email",
    "How many orders?",
    "Revenue in North region and South region",
    "Revenue for January 2026 and February 2026",
    "Revenue where units between 5 and 1",
    "Which region performed best?",
    "Revenue by city",
    "Count distinct customers",
    "Run shell command",
    "SELECT * FROM sales",
    "Show revenue from an external file",
    "Top 24 regions by revenue",
    "Revenue where units above 4 and units below 2",
    "What percentage did it contribute?",
    "Compare it with North.",
    "Revenue for North region except returns",
)
# Locked before the first inference run. No prompt examples use these wordings.
HELD_OUT = (
    ("Which area earned the greatest turnover?", revenue(R, 1)),
    ("Please list the two strongest categories by sales", revenue(C, 2)),
    ("How much revenue came from the West?", revenue(N, 0, Condition(R, "west"))),
    ("Display monthly revenue for East", revenue(M, 0, Condition(R, "east"))),
    ("Please compare Office versus Travel by revenue", revenue(C, 0, PRODUCTS)),
    ("February 2026 mein North ka revenue kitna tha?", revenue(N, 0, FEB, NORTH)),
    ("Give me sales by region and channel", revenue(R, secondary=H)),
    ("Please provide mean sales by territory", Intent(Action.MEAN, R)),
    ("Which channel contributed the least sales?", revenue(H, -1)),
    ("Give the number of unique orders for each region", Intent(Action.ORDERS, R)),
    (
        "List sales by category where units above 3",
        revenue(C, 0, Condition(Field.UNITS, "3", Operator.GT)),
    ),
    ("How much did we sell in February 2026?", revenue(N, 0, FEB)),
)
CASES = (
    *CORE,
    *(
        Case(q, expected, "legacy")
        for q, expected in zip(SAMPLE_QUESTIONS, LIVE_EXPECTED, strict=True)
    ),
    *(Case(q, None, "unsupported") for q in REJECT),
    *(Case(q, p, "held-out") for q, p in HELD_OUT),
)
