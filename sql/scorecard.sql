-- Distributor scorecard views.
-- Inputs (registered by rtm/scorecard.py):
--   monthly(distributor_id, month, bookers, vans, booked_cases, delivered_cases, primary_cases,
--           opening_stock_cases, closing_stock_cases, secondary_value_rs, primary_value_rs, active_outlets)
--   distributors(distributor_id, name, ...)
--   territory(distributor_id, universe, covered, universe_a, covered_a)
--   params(key, value)

CREATE OR REPLACE VIEW p AS
SELECT
    max(value) FILTER (WHERE key = 'case_price_rs')        AS case_price_rs,
    max(value) FILTER (WHERE key = 'days_per_month')       AS days_per_month,
    max(value) FILTER (WHERE key = 'booker_salary_pm')     AS booker_salary_pm,
    max(value) FILTER (WHERE key = 'van_cost_pm')          AS van_cost_pm,
    max(value) FILTER (WHERE key = 'warehouse_cost_pm')    AS warehouse_cost_pm,
    max(value) FILTER (WHERE key = 'overhead_share')       AS overhead_share,
    max(value) FILTER (WHERE key = 'distributor_margin')   AS distributor_margin,
    max(value) FILTER (WHERE key = 'company_incentive')    AS company_incentive,
    max(value) FILTER (WHERE key = 'subsidy_share')        AS subsidy_share,
    max(value) FILTER (WHERE key = 'cash_float_days')      AS cash_float_days
FROM params;

-- one row per distributor per month
CREATE OR REPLACE VIEW monthly_kpi AS
SELECT
    m.distributor_id,
    m.month,
    m.delivered_cases,
    m.booked_cases,
    m.primary_cases,
    m.closing_stock_cases,
    m.secondary_value_rs,
    m.delivered_cases / nullif(m.booked_cases, 0)                         AS fill_rate,
    (m.primary_cases - m.delivered_cases) / nullif(m.delivered_cases, 0)  AS primary_secondary_gap,
    m.closing_stock_cases / nullif(m.delivered_cases / p.days_per_month, 0) AS stock_days,
    m.bookers * p.booker_salary_pm + coalesce(f.fuel_rs_pm, 0) + m.vans * p.van_cost_pm
        + p.warehouse_cost_pm + m.secondary_value_rs * p.overhead_share  AS opex_rs,
    m.secondary_value_rs * (p.distributor_margin + p.company_incentive)
        + m.bookers * p.booker_salary_pm * p.subsidy_share               AS income_rs,
    (m.opening_stock_cases + m.closing_stock_cases) / 2.0 * p.case_price_rs * (1 - p.distributor_margin)
        + m.secondary_value_rs / p.days_per_month * p.cash_float_days    AS investment_rs
FROM monthly m
CROSS JOIN p
LEFT JOIN fuel f USING (distributor_id);

-- the latest quarter against the one before it (each distributor's own latest months)
CREATE OR REPLACE VIEW scorecard AS
WITH ranked AS (
    SELECT *, row_number() OVER (PARTITION BY distributor_id ORDER BY month DESC) AS r FROM monthly_kpi
), q AS (
    SELECT
        distributor_id,
        CASE WHEN r <= 3 THEN 'last' WHEN r <= 6 THEN 'prev' END AS qtr,
        sum(delivered_cases)                                    AS cases,
        sum(delivered_cases) / sum(booked_cases)                AS fill_rate,
        (sum(primary_cases) - sum(delivered_cases)) / sum(delivered_cases) AS gap,
        avg(stock_days) FILTER (WHERE r IN (1, 4))              AS stock_days,
        sum(opex_rs) / sum(delivered_cases)                     AS cost_per_case,
        (sum(income_rs) - sum(opex_rs)) * 4 / avg(investment_rs) AS roi_annual,
        sum(secondary_value_rs)                                 AS sales_rs
    FROM ranked
    WHERE r <= 6
    GROUP BY 1, 2
)
SELECT
    d.distributor_id,
    d.name,
    t.covered::DOUBLE / nullif(t.universe, 0)     AS numeric_distribution,
    t.covered_a::DOUBLE / nullif(t.universe_a, 0) AS nd_class_a,
    coalesce(t.universe - t.covered, 0)           AS uncovered_outlets,
    l.sales_rs / 3                                AS sales_rs_pm,
    l.fill_rate,
    l.gap                                         AS primary_secondary_gap,
    l.stock_days,
    l.cost_per_case,
    l.roi_annual,
    l.fill_rate - pv.fill_rate                    AS fill_rate_change,
    l.gap - pv.gap                                AS gap_change,
    l.stock_days - pv.stock_days                  AS stock_days_change,
    l.cost_per_case - pv.cost_per_case            AS cost_per_case_change,
    l.roi_annual - pv.roi_annual                  AS roi_change
FROM distributors d
LEFT JOIN territory t USING (distributor_id)
LEFT JOIN q l  ON l.distributor_id  = d.distributor_id AND l.qtr  = 'last'
LEFT JOIN q pv ON pv.distributor_id = d.distributor_id AND pv.qtr = 'prev'
ORDER BY d.distributor_id;
