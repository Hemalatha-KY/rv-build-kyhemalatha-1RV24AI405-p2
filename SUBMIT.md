# Shadowfax P2 – Rider COD Reconciliation

## 1. How to Run

1. Clone the GitHub repository.
2. Install the dependencies:

   `pip install -r requirements.txt`

3. Run the application:

   `python -m streamlit run app.py`

4. Open the application at:

   `http://localhost:8501`

## 2. My First Prompt

AI tool used: ChatGPT.

I used ChatGPT to help understand the COD reconciliation requirements, inspect the CSV data, identify exceptional shipment records, and develop the Streamlit application.

The exact first prompt should be added here if available.

## 3. Assumptions I Made

- SF3005: Two identical collection records were found. Counted one ₹2,100 collection provisionally and flagged the duplicate.
- SF3009: Two ₹299 collections were recorded at different timestamps. Counted the earliest provisionally and flagged the later record for verification.
- SF3007: The expected rider R3 recorded ₹799, while R4 had a negative ₹200 transaction. Kept the negative transaction separate.
- SF3022: Expected rider R3 and ₹299, but the collection was recorded under R1 for ₹1,250. Did not reassign it.
- SF3003: Expected ₹499 but recorded ₹399. Flagged the ₹100 shortfall.
- SF3023: No collection was recorded for the expected ₹299.
- SF3024: No collection was recorded for the expected ₹299.
- SF3100: Expected COD was ₹0. Tracked separately without treating it as a financial shortfall.
- SF3999: A ₹650 collection existed without a matching expected shipment. Flagged it as unexpected.

## 4. One Thing the AI Got Wrong and How I Caught It

An initial reconciliation approach used raw collection totals, which included duplicate and unresolved transactions. I compared the shipment-level records with the expected COD data and identified that raw totals should not be treated as confirmed collections. I introduced provisional reconciliation rules while preserving the original records.

## 5. One Bug I Hit and How I Fixed It

Some collection amounts contained commas, such as `1,250`, which could cause numeric calculations to fail. I removed commas and converted the amount column to numeric values using Pandas before performing reconciliation.

## 6. What I Would Do With More Time

- Add automated anomaly detection for unusual collection patterns.
- Add user authentication and role-based access.
- Improve the dashboard with charts and date filters.
- Add an audit log for manually verified exceptions.
- Add automated tests for reconciliation rules.