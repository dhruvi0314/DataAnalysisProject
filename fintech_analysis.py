"""
PROJECT: FinTech Customer & Transaction Data Analysis
TECHNOLOGIES: Python, Pandas, Matplotlib, Seaborn, MySQL

INPUT FILES (keep these beside this script):
    fintech_customers.csv
    fintech_transactions.csv

OUTPUTS (created automatically inside Output/):
    fintech_cleaned_success.csv 
    city_wise_spend.png
    monthly_revenue_trend.png
    payment_failure_rate.png
    category_payment_heatmap.png

INSTALL REQUIRED LIBRARIES:
    pip install pandas matplotlib seaborn

RUN:
    python fintech_analysis.py

NOTES:
- The transaction table is cleaned by removing exact duplicate rows.
- Successful revenue and the revenue heatmap use Success transactions only.
- Failure rate uses all cleaned transactions as its denominator.
- The customer-to-transaction merge is a LEFT JOIN on customer_id.
"""

from pathlib import Path
import sys

import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns


# ----------------------------- CONFIGURATION -----------------------------

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "Output"

CUSTOMERS_FILE = BASE_DIR / "fintech_customers.csv"
TRANSACTIONS_FILE = BASE_DIR / "fintech_transactions.csv"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

REQUIRED_CUSTOMER_COLUMNS = {
    "customer_id", "customer_name", "city", "membership_tier", "signup_date"
}

REQUIRED_TRANSACTION_COLUMNS = {
    "tx_id", "customer_id", "tx_date", "amount_inr", "cashback_inr",
    "tx_status", "payment_mode", "category"
}


def check_columns(dataframe, required_columns, file_label):
    """Check that the input CSV contains all required columns."""
    missing = required_columns - set(dataframe.columns)
    if missing:
        raise ValueError(
            f"{file_label} is missing required columns: {', '.join(sorted(missing))}"
        )


def load_data():
    """Task 1: Load both CSV files and inspect their shapes."""
    print("\n" + "=" * 65)
    print("TASK 1: DATA LOADING & INSPECTION")
    print("=" * 65)

    if not CUSTOMERS_FILE.exists():
        raise FileNotFoundError(f"File not found: {CUSTOMERS_FILE}")
    if not TRANSACTIONS_FILE.exists():
        raise FileNotFoundError(f"File not found: {TRANSACTIONS_FILE}")

    customers = pd.read_csv(CUSTOMERS_FILE)
    transactions = pd.read_csv(TRANSACTIONS_FILE)

    check_columns(customers, REQUIRED_CUSTOMER_COLUMNS, "fintech_customers.csv")
    check_columns(transactions, REQUIRED_TRANSACTION_COLUMNS, "fintech_transactions.csv")

    print(f"Customers shape    : {customers.shape[0]} rows × {customers.shape[1]} columns")
    print(f"Transactions shape : {transactions.shape[0]} rows × {transactions.shape[1]} columns")

    print("\nCustomers preview:")
    print(customers.head())

    print("\nTransactions preview:")
    print(transactions.head())

    return customers, transactions


def clean_and_merge(customers, transactions):
    """Task 2: Clean both tables, merge them and create analysis columns."""
    print("\n" + "=" * 65)
    print("TASK 2: DATA CLEANING & MERGING")
    print("=" * 65)

    customers = customers.copy()
    transactions = transactions.copy()

    # Remove exact duplicate transaction rows.
    duplicate_count = transactions.duplicated().sum()
    transactions = transactions.drop_duplicates().copy()
    print(f"Exact duplicate transaction rows removed: {duplicate_count}")

    # Clean customer names: remove extra spaces and apply Title Case.
    customers["customer_name"] = (
        customers["customer_name"]
        .astype("string")
        .str.strip()
        .str.replace(r"\s+", " ", regex=True)
        .str.title()
    )

    # Convert date columns to datetime.
    customers["signup_date"] = pd.to_datetime(
        customers["signup_date"], errors="coerce"
    )
    transactions["tx_date"] = pd.to_datetime(
        transactions["tx_date"], errors="coerce"
    )

    # Convert numeric columns safely.
    for column in ["amount_inr", "cashback_inr"]:
        transactions[column] = pd.to_numeric(
            transactions[column], errors="coerce"
        )

    # LEFT JOIN: keep every customer, including customers with no transactions.
    df = pd.merge(
        customers,
        transactions,
        on="customer_id",
        how="left",
        suffixes=("_customer", "_transaction"),
        validate="one_to_many"
    )

    # Transaction month in YYYY-MM format.
    df["tx_month"] = df["tx_date"].dt.strftime("%Y-%m")

    # High Value when successful and amount is at least ₹5,000.
    high_value_condition = (
        df["tx_status"].eq("Success")
        & df["amount_inr"].ge(5000)
    )
    df["tx_flag"] = "Normal"
    df.loc[high_value_condition, "tx_flag"] = "High Value"

    # Only successful transactions.
    df_success = df.loc[df["tx_status"].eq("Success")].copy()

    print(f"Master DataFrame shape : {df.shape}")
    print(f"Successful transactions: {len(df_success)}")
    print("\nMaster DataFrame preview:")
    print(df.head())

    return df, df_success


def print_kpis(df):
    """Task 3: Calculate and print the five requested KPIs."""
    print("\n" + "=" * 65)
    print("TASK 3: SUMMARY KPIs")
    print("=" * 65)

    # Count actual transaction records, not customer rows with no transaction.
    transaction_rows = df.loc[df["tx_id"].notna()].copy()
    total_transactions = len(transaction_rows)

    successful_rows = transaction_rows.loc[
        transaction_rows["tx_status"].eq("Success")
    ]
    failed_rows = transaction_rows.loc[
        transaction_rows["tx_status"].eq("Failed")
    ]

    successful_revenue = successful_rows["amount_inr"].sum()
    total_cashback = successful_rows["cashback_inr"].sum()
    average_transaction_value = transaction_rows["amount_inr"].mean()

    failure_rate = (
        len(failed_rows) / total_transactions * 100
        if total_transactions else 0
    )

    print(f"Total Cleaned Transactions : {total_transactions:,}")
    print(f"Total Successful Revenue   : ₹{successful_revenue:,.2f}")
    print(f"Total Cashback Given       : ₹{total_cashback:,.2f}")
    print(f"Average Transaction Value  : ₹{average_transaction_value:,.2f}")
    print(f"Overall Failure Rate       : {failure_rate:.2f}%")


def save_city_wise_spend(df_success):
    """Chart 1: City-wise successful spend, sorted highest to lowest."""
    city_spend = (
        df_success.groupby("city", dropna=False)["amount_inr"]
        .sum()
        .sort_values(ascending=False)
    )

    plt.figure(figsize=(11, 6))
    city_spend.plot(kind="bar")
    plt.title("City-wise Total Successful Spend")
    plt.xlabel("City")
    plt.ylabel("Successful Spend (INR)")
    plt.xticks(rotation=45, ha="right")
    plt.tight_layout()
    plt.savefig(OUTPUT_DIR / "city_wise_spend.png", dpi=300, bbox_inches="tight")
    plt.close()


def save_monthly_revenue_trend(df_success):
    """Chart 2: Monthly successful revenue trend."""
    monthly_revenue = (
        df_success.dropna(subset=["tx_month"])
        .groupby("tx_month")["amount_inr"]
        .sum()
        .sort_index()
    )

    plt.figure(figsize=(11, 6))
    plt.plot(monthly_revenue.index, monthly_revenue.values, marker="o")
    plt.title("Monthly Successful Revenue Trend")
    plt.xlabel("Transaction Month")
    plt.ylabel("Successful Revenue (INR)")
    plt.xticks(rotation=45, ha="right")
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(OUTPUT_DIR / "monthly_revenue_trend.png", dpi=300, bbox_inches="tight")
    plt.close()


def save_payment_failure_rate(df):
    """Chart 3: Payment-mode-wise failure rate, sorted highest to lowest."""
    transaction_rows = df.loc[df["tx_id"].notna()].copy()

    payment_summary = transaction_rows.groupby("payment_mode").agg(
        total_tx=("tx_id", "count"),
        failed_tx=("tx_status", lambda values: values.eq("Failed").sum())
    )

    payment_summary["failure_rate_pct"] = (
        payment_summary["failed_tx"] / payment_summary["total_tx"] * 100
    )
    payment_summary = payment_summary["failure_rate_pct"].sort_values(
        ascending=False
    )

    plt.figure(figsize=(10, 6))
    payment_summary.plot(kind="bar")
    plt.title("Payment Mode-wise Failure Rate")
    plt.xlabel("Payment Mode")
    plt.ylabel("Failure Rate (%)")
    plt.xticks(rotation=35, ha="right")
    plt.tight_layout()
    plt.savefig(OUTPUT_DIR / "payment_failure_rate.png", dpi=300, bbox_inches="tight")
    plt.close()


def save_category_payment_heatmap(df_success):
    """Chart 4: Successful revenue matrix by category and payment mode."""
    revenue_matrix = pd.pivot_table(
        df_success,
        index="category",
        columns="payment_mode",
        values="amount_inr",
        aggfunc="sum",
        fill_value=0
    )

    plt.figure(figsize=(12, 7))
    sns.heatmap(
        revenue_matrix,
        annot=True,
        fmt=",.0f",
        cmap="YlGnBu",
        linewidths=0.5
    )
    plt.title("Successful Revenue: Category vs Payment Mode")
    plt.xlabel("Payment Mode")
    plt.ylabel("Category")
    plt.tight_layout()
    plt.savefig(
        OUTPUT_DIR / "category_payment_heatmap.png",
        dpi=300,
        bbox_inches="tight"
    )
    plt.close()


def create_charts(df, df_success):
    """Task 4: Generate and save all four charts."""
    print("\n" + "=" * 65)
    print("TASK 4: CREATING CHARTS")
    print("=" * 65)

    save_city_wise_spend(df_success)
    print("Saved: city_wise_spend.png")

    save_monthly_revenue_trend(df_success)
    print("Saved: monthly_revenue_trend.png")

    save_payment_failure_rate(df)
    print("Saved: payment_failure_rate.png")

    save_category_payment_heatmap(df_success)
    print("Saved: category_payment_heatmap.png")


def export_clean_data(df_success):
    """Task 5: Export successful transactions to CSV."""
    print("\n" + "=" * 65)
    print("TASK 5: CLEAN DATA EXPORT")
    print("=" * 65)

    output_file = OUTPUT_DIR / "fintech_cleaned_success.csv"
    df_success.to_csv(output_file, index=False)
    print(f"Successful transaction data exported to: {output_file}")


def main():
    try:
        customers, transactions = load_data()
        df, df_success = clean_and_merge(customers, transactions)

        print_kpis(df)
        create_charts(df, df_success)
        export_clean_data(df_success)

        print("\n" + "=" * 65)
        print("PROJECT COMPLETED SUCCESSFULLY!")
        print(f"All output files are available in: {OUTPUT_DIR}")
        print("=" * 65)

    except Exception as error:
        print(f"\nPROJECT ERROR: {error}")
        sys.exit(1)


if __name__ == "__main__":
    main()


# -------------------------------------------------------------------------
# MYSQL QUERY REFERENCE
# Run these queries separately in MySQL Workbench after selecting fintech_db.
# -------------------------------------------------------------------------

SQL_QUERIES = r"""
USE fintech_db;

-- 1. Duplicate Check
SELECT tx_id, COUNT(*) AS duplicate_count
FROM transactions
GROUP BY tx_id
HAVING COUNT(*) > 1;

-- 2. Total Successful Revenue & Cashback
SELECT COUNT(*) AS total_success_tx,
       ROUND(SUM(amount_inr), 2) AS total_revenue_inr,
       ROUND(SUM(cashback_inr), 2) AS total_cashback_inr
FROM transactions
WHERE tx_status = 'Success';

-- 3. City-wise Successful Spend
SELECT c.city,
       COUNT(t.tx_id) AS total_orders,
       ROUND(SUM(t.amount_inr), 2) AS total_spend_inr
FROM customers c
INNER JOIN transactions t ON c.customer_id = t.customer_id
WHERE t.tx_status = 'Success'
GROUP BY c.city
ORDER BY total_spend_inr DESC;

-- 4. Membership Tier Performance
SELECT c.membership_tier,
       COUNT(t.tx_id) AS total_tx,
       ROUND(AVG(t.amount_inr), 2) AS avg_tx_value,
       ROUND(SUM(t.cashback_inr), 2) AS total_cashback_inr
FROM customers c
INNER JOIN transactions t ON c.customer_id = t.customer_id
WHERE t.tx_status = 'Success'
GROUP BY c.membership_tier
ORDER BY total_cashback_inr DESC;

-- 5. Payment Mode Failure Rate
SELECT payment_mode,
       COUNT(*) AS total_tx,
       SUM(CASE WHEN tx_status = 'Failed' THEN 1 ELSE 0 END) AS failed_tx,
       ROUND(
           SUM(CASE WHEN tx_status = 'Failed' THEN 1 ELSE 0 END)
           * 100.0 / COUNT(*), 2
       ) AS failure_rate_pct
FROM transactions
GROUP BY payment_mode
ORDER BY failure_rate_pct DESC;

-- 6. Top 5 Spending Customers
SELECT c.customer_id,
       c.customer_name,
       c.city,
       ROUND(SUM(t.amount_inr), 2) AS total_spend_inr
FROM customers c
INNER JOIN transactions t ON c.customer_id = t.customer_id
WHERE t.tx_status = 'Success'
GROUP BY c.customer_id, c.customer_name, c.city
ORDER BY total_spend_inr DESC
LIMIT 5;

-- 7. Monthly Revenue Trend
SELECT DATE_FORMAT(tx_date, '%Y-%m') AS tx_month,
       COUNT(*) AS order_count,
       ROUND(SUM(amount_inr), 2) AS monthly_revenue_inr
FROM transactions
WHERE tx_status = 'Success'
GROUP BY tx_month
ORDER BY tx_month;

-- 8. Top 2 Merchants per Category
WITH MerchantSales AS (
    SELECT category,
           merchant_name,
           ROUND(SUM(amount_inr), 2) AS merchant_revenue,
           DENSE_RANK() OVER (
               PARTITION BY category
               ORDER BY SUM(amount_inr) DESC
           ) AS rnk
    FROM transactions
    WHERE tx_status = 'Success'
    GROUP BY category, merchant_name
)
SELECT category, merchant_name, merchant_revenue, rnk
FROM MerchantSales
WHERE rnk <= 2
ORDER BY category, rnk;
"""
