# E-Commerce SQL ETL & Analytics Dashboard

## Overview
This project demonstrates an end-to-end **SQL-first ETL pipeline** and analytics workflow, culminating in an executive-style PDF dashboard.

The pipeline ingests raw e-commerce CSV data, cleans and standardizes it using PostgreSQL, builds analytics-ready marts, and visualizes KPIs using Python.

## Architecture
**PostgreSQL (ETL & Warehousing)**
- Staging layer (`stg`): raw CSV ingestion
- Clean layer (`clean`): data typing, validation, normalization
- Mart layer (`mart`): analytics-ready fact tables and KPIs

**Python (Analytics & Visualization)**
- Queries Postgres marts
- Generates charts using matplotlib
- Builds a multi-page PDF dashboard via reportlab

## Data Model
- `mart.sales_monthly`: monthly revenue & profit trends
- `mart.category_performance`: revenue, profit, and margin by category
- `mart.sales_vs_target`: actual vs target sales with variance

## Dashboard Pages
1. Monthly Revenue Trend
2. Monthly Profit Trend
3. Revenue & Profit by Category with Profit Margin
4. Sales vs Target (tabular summary)
5. Monthly Variance vs Target by Category (Clothing, Electronics, Furniture)

## Tech Stack
- PostgreSQL
- SQL (CTEs, joins, aggregations, date normalization)
- Python (pandas, matplotlib, SQLAlchemy)
- ReportLab (PDF generation)

## Key Skills Demonstrated
- SQL-based ETL pipeline design
- Data cleaning & validation
- Analytical SQL and KPI development
- Data visualization and executive reporting
- End-to-end analytics workflow

## How to Run
1. Create Postgres schemas and marts using the SQL files in `/sql`
2. Set environment variable:
   ```bash
   DB_PASS=your_postgres_password