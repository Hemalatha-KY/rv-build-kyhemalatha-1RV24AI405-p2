
import streamlit as st
import pandas as pd
from pathlib import Path

# --------------------------------------------------
# 1. PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="Rider COD Reconciliation",
    page_icon="📦",
    layout="wide"
)

st.title("📦 Rider COD Reconciliation")
st.caption(
    "COD monitoring, shipment-level exception detection "
    "and rider-wise reconciliation"
)

# --------------------------------------------------
# 2. LOAD DATA
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent

expected_path = BASE_DIR / "p2_expected_cod.csv"
collections_path = BASE_DIR / "p2_collections.csv"


@st.cache_data
def load_data():
    expected = pd.read_csv(expected_path)
    collections = pd.read_csv(collections_path)

    required_expected = {
        "shipment_id", "rider_id", "expected_amount"
    }

    required_collections = {
        "rider_id", "shipment_id", "amount",
        "mode", "collected_at"
    }

    if not required_expected.issubset(expected.columns):
        raise ValueError("Expected COD CSV has missing columns.")

    if not required_collections.issubset(collections.columns):
        raise ValueError("Collections CSV has missing columns.")

    # Clean amounts such as 1,250
    collections["amount"] = (
        collections["amount"]
        .astype(str)
        .str.replace(",", "", regex=False)
    )

    collections["amount"] = pd.to_numeric(
        collections["amount"], errors="coerce"
    )

    expected["expected_amount"] = pd.to_numeric(
        expected["expected_amount"], errors="coerce"
    )

    if collections["amount"].isna().any():
        raise ValueError("Some collection amounts are missing or invalid.")

    if expected["expected_amount"].isna().any():
        raise ValueError("Some expected COD amounts are missing or invalid.")

    return expected, collections


try:
    if not expected_path.exists() or not collections_path.exists():
        st.error(
            "CSV files not found. Keep both CSV files "
            "in the same folder as app.py."
        )
        st.stop()

    expected, collections = load_data()

except Exception as error:
    st.error(f"Unable to load data: {error}")
    st.stop()


# --------------------------------------------------
# 3. BUILD SHIPMENT-LEVEL EXCEPTION REPORT
# --------------------------------------------------

def build_exception_report(expected, collections):

    exceptions = []

    def get_expected(shipment_id):
        rows = expected[
            expected["shipment_id"] == shipment_id
        ]
        return rows.iloc[0] if not rows.empty else None

    def get_collections(shipment_id):
        return collections[
            collections["shipment_id"] == shipment_id
        ].copy()

    def add_exception(
        shipment_id,
        expected_rider,
        recorded_rider,
        expected_amount,
        raw_amount,
        counted_amount,
        difference,
        status,
        reason
    ):
        exceptions.append({
            "Shipment ID": shipment_id,
            "Expected Rider": expected_rider,
            "Recorded Rider": recorded_rider,
            "Expected Amount (₹)": expected_amount,
            "Raw Collected (₹)": raw_amount,
            "Counted Provisionally (₹)": counted_amount,
            "Difference (₹)": difference,
            "Status": status,
            "Reason": reason
        })

    # 1. SF3005 - Exact duplicate collection
    shipment_id = "SF3005"
    exp = get_expected(shipment_id)
    records = get_collections(shipment_id)

    if exp is not None and len(records) > 1:

        duplicate_mask = records.duplicated(
            subset=[
                "rider_id", "shipment_id",
                "amount", "mode", "collected_at"
            ],
            keep="first"
        )

        if duplicate_mask.any():

            counted = records.loc[
                ~duplicate_mask, "amount"
            ].sum()

            add_exception(
                shipment_id,
                exp["rider_id"],
                ", ".join(
                    records["rider_id"].astype(str).unique()
                ),
                exp["expected_amount"],
                records["amount"].sum(),
                counted,
                counted - exp["expected_amount"],
                "Exact duplicate",
                "Identical collection record found more than once. "
                "Counted once provisionally."
            )

    # 2. SF3009 - Repeated collection at different timestamps
    shipment_id = "SF3009"
    exp = get_expected(shipment_id)
    records = get_collections(shipment_id)

    if exp is not None and len(records) > 1:

        records["collected_at"] = pd.to_datetime(
            records["collected_at"], errors="coerce"
        )

        records = records.sort_values("collected_at")

        earliest_amount = records.iloc[0]["amount"]

        add_exception(
            shipment_id,
            exp["rider_id"],
            ", ".join(
                records["rider_id"].astype(str).unique()
            ),
            exp["expected_amount"],
            records["amount"].sum(),
            earliest_amount,
            earliest_amount - exp["expected_amount"],
            "Repeated collection - verify",
            "Multiple collections have different timestamps. "
            "Earliest payment counted provisionally; later payment "
            "requires verification."
        )

    # 3. SF3007 - Negative collection under a different rider
    shipment_id = "SF3007"
    exp = get_expected(shipment_id)
    records = get_collections(shipment_id)

    if exp is not None:

        negative_records = records[
            records["amount"] < 0
        ]

        for _, record in negative_records.iterrows():

            add_exception(
                shipment_id,
                exp["rider_id"],
                record["rider_id"],
                exp["expected_amount"],
                record["amount"],
                0,
                None,
                "Negative collection / rider mismatch",
                "Negative transaction recorded under a different rider. "
                "Kept separate and not netted against the expected "
                "rider's collection."
            )

    # 4. SF3022 - Rider and amount mismatch
    shipment_id = "SF3022"
    exp = get_expected(shipment_id)
    records = get_collections(shipment_id)

    if exp is not None and not records.empty:

        add_exception(
            shipment_id,
            exp["rider_id"],
            ", ".join(
                records["rider_id"].astype(str).unique()
            ),
            exp["expected_amount"],
            records["amount"].sum(),
            0,
            -exp["expected_amount"],
            "Rider and amount mismatch",
            "Collection is recorded under a different rider "
            "and does not match the expected amount. "
            "Not reassigned."
        )

    # 5. SF3003 - Under-collection
    shipment_id = "SF3003"
    exp = get_expected(shipment_id)
    records = get_collections(shipment_id)

    if exp is not None and not records.empty:

        collected = records["amount"].sum()

        if collected < exp["expected_amount"]:

            add_exception(
                shipment_id,
                exp["rider_id"],
                ", ".join(
                    records["rider_id"].astype(str).unique()
                ),
                exp["expected_amount"],
                collected,
                collected,
                collected - exp["expected_amount"],
                "Under-collection",
                "Collected amount is less than expected COD."
            )

    # 6 and 7. SF3023 and SF3024 - Missing collections
    for shipment_id in ["SF3023", "SF3024"]:

        exp = get_expected(shipment_id)
        records = get_collections(shipment_id)

        if exp is not None and records.empty:

            add_exception(
                shipment_id,
                exp["rider_id"],
                "Not recorded",
                exp["expected_amount"],
                0,
                0,
                -exp["expected_amount"],
                "Missing collection",
                "Expected COD shipment has no corresponding "
                "collection record."
            )

    # 8. SF3100 - Zero-value shipment
    shipment_id = "SF3100"
    exp = get_expected(shipment_id)

    if exp is not None and exp["expected_amount"] == 0:

        add_exception(
            shipment_id,
            exp["rider_id"],
            "Not recorded",
            0,
            0,
            0,
            0,
            "Zero-value shipment",
            "Expected COD is zero. Tracked separately "
            "and not treated as a financial shortfall."
        )

    # 9. SF3999 - Unexpected collection
    shipment_id = "SF3999"
    exp = get_expected(shipment_id)
    records = get_collections(shipment_id)

    if exp is None and not records.empty:

        add_exception(
            shipment_id,
            "Not found",
            ", ".join(
                records["rider_id"].astype(str).unique()
            ),
            0,
            records["amount"].sum(),
            0,
            None,
            "Unexpected collection",
            "Collection exists without a matching expected "
            "COD shipment."
        )

    return pd.DataFrame(exceptions)


# --------------------------------------------------
# 4. PREPARE PROVISIONAL COLLECTIONS
# --------------------------------------------------

def prepare_provisional_collections(collections):

    provisional = collections.copy()

    # SF3005: Count exact duplicate only once
    sf3005 = provisional[
        provisional["shipment_id"] == "SF3005"
    ]

    duplicate_mask = sf3005.duplicated(
        subset=[
            "rider_id", "shipment_id",
            "amount", "mode", "collected_at"
        ],
        keep="first"
    )

    duplicate_indices = sf3005.index[duplicate_mask]

    provisional.loc[
        duplicate_indices, "amount"
    ] = 0

    # SF3009: Count earliest collection provisionally
    sf3009 = provisional[
        provisional["shipment_id"] == "SF3009"
    ].copy()

    if len(sf3009) > 1:

        sf3009["collected_at"] = pd.to_datetime(
            sf3009["collected_at"], errors="coerce"
        )

        later_rows = sf3009.sort_values(
            "collected_at"
        ).iloc[1:]

        provisional.loc[
            later_rows.index, "amount"
        ] = 0

    # SF3007: Exclude negative transaction
    provisional.loc[
        (provisional["shipment_id"] == "SF3007") &
        (provisional["amount"] < 0),
        "amount"
    ] = 0

    # SF3022: Do not reassign mismatched collection
    provisional.loc[
        provisional["shipment_id"] == "SF3022",
        "amount"
    ] = 0

    # SF3999: Exclude unexpected collection
    provisional.loc[
        provisional["shipment_id"] == "SF3999",
        "amount"
    ] = 0

    return provisional


# --------------------------------------------------
# 5. CALCULATE RAW AND PROVISIONAL TOTALS
# --------------------------------------------------

total_expected = expected["expected_amount"].sum()

total_raw_collected = collections["amount"].sum()

raw_difference = total_raw_collected - total_expected

provisional = prepare_provisional_collections(collections)

total_provisional = provisional["amount"].sum()

provisional_difference = total_provisional - total_expected


# --------------------------------------------------
# 6. RAW SUMMARY
# --------------------------------------------------

st.subheader("Overall Raw COD Summary")

col1, col2, col3 = st.columns(3)

col1.metric(
    "Expected COD",
    f"₹{total_expected:,.2f}"
)

col2.metric(
    "Raw Collected",
    f"₹{total_raw_collected:,.2f}"
)

col3.metric(
    "Raw Difference",
    f"₹{raw_difference:,.2f}"
)

st.caption(
    "Raw figures include all recorded transactions, "
    "including duplicates and unresolved entries."
)

st.divider()


# --------------------------------------------------
# 7. SHIPMENT-LEVEL EXCEPTION REPORT
# --------------------------------------------------

st.subheader("Shipment-Level Exception Report")

exception_report = build_exception_report(
    expected, collections
)

if not exception_report.empty:

    st.warning(
        f"{len(exception_report)} exception records require attention."
    )

    # Rider filter
    rider_options = ["All Riders"] + sorted(
        expected["rider_id"].dropna().unique().tolist()
    )

    selected_rider = st.selectbox(
        "Filter exceptions by rider",
        rider_options
    )

    if selected_rider == "All Riders":

        filtered_exceptions = exception_report.copy()

    else:

        expected_match = (
            exception_report["Expected Rider"].astype(str)
            == selected_rider
        )

        recorded_match = (
            exception_report["Recorded Rider"].astype(str)
            .str.contains(selected_rider, regex=False)
        )

        filtered_exceptions = exception_report[
            expected_match | recorded_match
        ]

    st.dataframe(
        filtered_exceptions,
        width="stretch",
        hide_index=True
    )

    # Download filtered exception report
    filtered_csv = filtered_exceptions.to_csv(
        index=False
    ).encode("utf-8")

    st.download_button(
        "Download Displayed Exception Report",
        data=filtered_csv,
        file_name="cod_exception_report.csv",
        mime="text/csv"
    )

    # Download all exceptions
    all_csv = exception_report.to_csv(
        index=False
    ).encode("utf-8")

    st.download_button(
        "Download All Exceptions",
        data=all_csv,
        file_name="all_cod_exceptions.csv",
        mime="text/csv"
    )

else:

    st.success("No exceptions found.")

st.divider()


# --------------------------------------------------
# 8. RIDER-WISE RECONCILIATION
# --------------------------------------------------

st.subheader("Rider-wise Reconciliation")

expected_summary = (
    expected.groupby("rider_id")["expected_amount"]
    .sum()
    .reset_index()
)

raw_summary = (
    collections.groupby("rider_id")["amount"]
    .sum()
    .reset_index()
    .rename(columns={
        "amount": "Raw Collected"
    })
)

provisional_summary = (
    provisional.groupby("rider_id")["amount"]
    .sum()
    .reset_index()
    .rename(columns={
        "amount": "Provisional Collected"
    })
)

rider_summary = expected_summary.merge(
    raw_summary,
    on="rider_id",
    how="outer"
).merge(
    provisional_summary,
    on="rider_id",
    how="outer"
).fillna(0)

rider_summary["Difference"] = (
    rider_summary["Provisional Collected"]
    - rider_summary["expected_amount"]
)

rider_summary["Status"] = rider_summary["Difference"].apply(
    lambda value: (
        "Balanced" if value == 0
        else "Shortfall" if value < 0
        else "Surplus"
    )
)

rider_summary = rider_summary.rename(columns={
    "rider_id": "Rider ID",
    "expected_amount": "Expected COD"
})

rider_summary = rider_summary[
    [
        "Rider ID",
        "Expected COD",
        "Raw Collected",
        "Provisional Collected",
        "Difference",
        "Status"
    ]
]

st.dataframe(
    rider_summary.round(2),
    width="stretch",
    hide_index=True
)

# Download rider-wise reconciliation
rider_csv = rider_summary.to_csv(
    index=False
).encode("utf-8")

st.download_button(
    "Download Rider Reconciliation",
    data=rider_csv,
    file_name="rider_reconciliation.csv",
    mime="text/csv"
)

st.divider()


# --------------------------------------------------
# 9. PROVISIONAL OVERALL SUMMARY
# --------------------------------------------------

st.subheader("Provisional Overall Summary")

c1, c2, c3 = st.columns(3)

c1.metric(
    "Expected COD",
    f"₹{total_expected:,.2f}"
)

c2.metric(
    "Provisional Collected",
    f"₹{total_provisional:,.2f}"
)

c3.metric(
    "Provisional Difference",
    f"₹{provisional_difference:,.2f}"
)

st.caption(
    "Provisional figures apply the documented assumptions. "
    "Unresolved transactions still require manual verification."
)

st.divider()


# --------------------------------------------------
# 10. ORIGINAL TRANSACTION RECORDS
# --------------------------------------------------

st.subheader("Original Collection Transactions")

st.dataframe(
    collections,
    width="stretch",
    hide_index=True
)

st.subheader("Original Expected COD Records")

st.dataframe(
    expected,
    width="stretch",
    hide_index=True
)

st.caption(
    "Original CSV records are displayed without modifying "
    "the source files."
)
