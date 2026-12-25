USE dhruvi;

-- 1. Duplicate Check (Data Quality Audit)
SELECT tx_id, COUNT(*) AS duplicate_count
FROM fintech_transactions
GROUP BY tx_id
HAVING COUNT(*) > 1;

-- 2. Total Successful Revenue & Cashback
SELECT 
    COUNT(*) AS total_success_tx,
    ROUND(SUM(amount_inr), 2) AS total_revenue_inr,
    ROUND(SUM(cashback_inr), 2) AS total_cashback_inr
FROM fintech_transactions
WHERE tx_status = 'Success';

-- 3. City-wise Successful Spend (INNER JOIN)
SELECT 
    c.city,
    COUNT(t.tx_id) AS total_orders,
    ROUND(SUM(t.amount_inr), 2) AS total_spend_inr
FROM fintech_customers c
INNER JOIN fintech_transactions t ON c.customer_id = t.customer_id
WHERE t.tx_status = 'Success'
GROUP BY c.city
ORDER BY total_spend_inr DESC;

-- 4. Membership Tier Performance
SELECT 
    c.membership_tier,
    COUNT(t.tx_id) AS total_tx,
    ROUND(AVG(t.amount_inr), 2) AS avg_tx_value,
    ROUND(SUM(t.cashback_inr), 2) AS total_cashback_inr
FROM fintech_customers c
INNER JOIN fintech_transactions t ON c.customer_id = t.customer_id
WHERE t.tx_status = 'Success'
GROUP BY c.membership_tier
ORDER BY total_cashback_inr DESC;

-- 5. Payment Mode Failure Rate (CASE WHEN)
SELECT 
    payment_mode,
    COUNT(*) AS total_tx,
    SUM(CASE WHEN tx_status = 'Failed' THEN 1 ELSE 0 END) AS failed_tx,
    ROUND(SUM(CASE WHEN tx_status = 'Failed' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS failure_rate_pct
FROM fintech_transactions
GROUP BY payment_mode
ORDER BY failure_rate_pct DESC;

-- 6. Top 5 Spending Customers
SELECT 
    c.customer_id,
    c.customer_name,
    c.city,
    ROUND(SUM(t.amount_inr), 2) AS total_spend_inr
FROM fintech_customers c
INNER JOIN fintech_transactions t ON c.customer_id = t.customer_id
WHERE t.tx_status = 'Success'
GROUP BY c.customer_id, c.customer_name, c.city
ORDER BY total_spend_inr DESC
LIMIT 5;

-- 7. Monthly Revenue Trend
SELECT 
    DATE_FORMAT(tx_date, '%Y-%m') AS tx_month,
    COUNT(*) AS order_count,
    ROUND(SUM(amount_inr), 2) AS monthly_revenue_inr
FROM fintech_transactions
WHERE tx_status = 'Success'
GROUP BY tx_month
ORDER BY tx_month;

-- 8. Top 2 Merchants per Category (Window Function: DENSE_RANK)
WITH MerchantSales AS (
    SELECT 
        category,
        merchant_name,
        ROUND(SUM(amount_inr), 2) AS merchant_revenue,
        DENSE_RANK() OVER (PARTITION BY category ORDER BY SUM(amount_inr) DESC) AS rnk
    FROM fintech_transactions
    WHERE tx_status = 'Success'
    GROUP BY category, merchant_name
)
SELECT category, merchant_name, merchant_revenue, rnk
FROM MerchantSales
WHERE rnk <= 2
ORDER BY category, rnk;