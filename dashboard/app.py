import os
import pandas as pd
import plotly.express as px
import psycopg
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

st.set_page_config(
    page_title="CloudScale Analytics",
    page_icon="📊",
    layout="wide"
)

st.title("CloudScale Enterprise Analytics Dashboard")

@st.cache_data(ttl=60)
def load_data():
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        revenue = pd.read_sql_query(
            "SELECT * FROM analytics.mart_daily_revenue ORDER BY order_date",
            conn
        )
        customers = pd.read_sql_query(
            "SELECT * FROM analytics.mart_customer_360",
            conn
        )
    return revenue, customers

try:
    revenue, customers = load_data()
except Exception as exc:
    st.error(f"Database connection failed: {exc}")
    st.stop()

tenants = sorted(revenue["tenant_id"].unique())
selected = st.sidebar.multiselect(
    "Select stores",
    tenants,
    default=tenants
)

filtered = revenue[revenue["tenant_id"].isin(selected)]

total_revenue = filtered["net_revenue"].sum()
total_orders = filtered["orders"].sum()
total_customers = customers[
    customers["tenant_id"].isin(selected)
].shape[0]

col1, col2, col3 = st.columns(3)
col1.metric("Net Revenue", f"{total_revenue:,.2f}")
col2.metric("Orders", f"{total_orders:,}")
col3.metric("Customers", f"{total_customers:,}")

st.subheader("Daily Revenue Trend")
daily = filtered.groupby("order_date", as_index=False)["net_revenue"].sum()

st.plotly_chart(
    px.line(daily, x="order_date", y="net_revenue", markers=True),
    use_container_width=True
)

st.subheader("Revenue by Store")
store = filtered.groupby("tenant_id", as_index=False)["net_revenue"].sum()

st.plotly_chart(
    px.bar(store, x="tenant_id", y="net_revenue"),
    use_container_width=True
)

st.subheader("Daily Revenue Data")
st.dataframe(filtered, use_container_width=True)
