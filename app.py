
import streamlit as st
import pandas as pd
from pathlib import Path

# Page configuration
st.set_page_config(
    page_title="Rider COD Reconciliation",
    page_icon="📦",
    layout="wide"
)

# Load CSV files from the project folder
BASE_DIR = Path(__file__).resolve().parent

expected_path = BASE_DIR / "p2_expected_cod.csv"
collections_path = BASE_DIR / "p2_collections.csv"

@st.cache_data
def load_data():
    expected = pd.read_csv(expected_path)
    collections = pd.read_csv(collections_path)

    # Clean collection amounts such as "1,250"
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

    return expected, collections


try:
    expected, collections = load_data()

except Exception as error:
    st.error(f"Unable to load CSV files: {error}")
    st.stop()


# Dashboard heading
st.title("📦 Rider COD Reconciliation")
st.caption("Cash collection monitoring and shipment-level reconciliation")

# Raw summary totals
total_expected = expected["expected_amount"].sum()
total_collected = collections["amount"].sum()
difference = total_collected - total_expected

# Summary cards
col1, col2, col3 = st.columns(3)

col1.metric("Total Expected COD", f"₹{total_expected:,.2f}")
col2.metric("Total Collected", f"₹{total_collected:,.2f}")
col3.metric("Difference", f"₹{difference:,.2f}")

st.divider()

# Rider-wise raw reconciliation
st.subheader("Rider-wise Reconciliation")

expected_summary = (
    expected.groupby("rider_id")["expected_amount"]
    .sum()
    .reset_index()
)

collected_summary = (
    collections.groupby("rider_id")["amount"]
    .sum()
    .reset_index()
)

rider_summary = expected_summary.merge(
    collected_summary,
    on="rider_id",
    how="outer"
).fillna(0)

rider_summary["difference"] = (
    rider_summary["amount"] -
    rider_summary["expected_amount"]
)

rider_summary = rider_summary.rename(columns={
    "rider_id": "Rider ID",
    "expected_amount": "Expected COD",
    "amount": "Collected COD",
    "difference": "Difference"
})

st.dataframe(
    rider_summary,
    use_container_width=True,
    hide_index=True
)

st.divider()

# Original collection records
st.subheader("Collection Transactions")
st.dataframe(collections, use_container_width=True, hide_index=True)

# Original expected records
st.subheader("Expected COD Records")
st.dataframe(expected, use_container_width=True, hide_index=True)
