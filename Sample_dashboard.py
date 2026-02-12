import streamlit as st
import pandas as pd
import plotly.express as px

# =====================================================
# PAGE CONFIG
# =====================================================
st.set_page_config(page_title="MAASHISH Dashboard", layout="wide")
st.title("🧶 MAASHISH Dashboard")

# =====================================================
# LOAD DATA
# =====================================================
@st.cache_data
def load_data():
    file = "Knitting_Factory_Full_Year_2025_Sample_Data.xlsx"

    daily = pd.read_excel(file, sheet_name="Daily_Summary")
    machine = pd.read_excel(file, sheet_name="Machine_Production")
    breakdown = pd.read_excel(file, sheet_name="Breakdown_Log")
    quality = pd.read_excel(file, sheet_name="Quality_Report")
    yarn = pd.read_excel(file, sheet_name="Yarn_Consumption")
    remarks = pd.read_excel(file, sheet_name="Remarks")

    dfs = [daily, machine, breakdown, quality, yarn, remarks]

    for df in dfs:
        if "Date" in df.columns:
            df["Date"] = pd.to_datetime(df["Date"])
            df["Year"] = df["Date"].dt.year
            df["Month"] = df["Date"].dt.month
            df["Month_Name"] = df["Date"].dt.strftime("%B")
            df["Week"] = df["Date"].dt.isocalendar().week

    return daily, machine, breakdown, quality, yarn, remarks


daily, machine, breakdown, quality, yarn, remarks = load_data()

# =====================================================
# SIDEBAR FILTERS
# =====================================================
st.sidebar.header("🔍 Filters")

year_sel = st.sidebar.multiselect(
    "Year",
    sorted(daily["Year"].unique()),
    default=sorted(daily["Year"].unique())
)

shift_sel = st.sidebar.multiselect(
    "Shift",
    sorted(daily["Shift"].unique()),
    default=sorted(daily["Shift"].unique())
)

date_range = st.sidebar.date_input("Date Range", [])

def apply_filters(df):
    if "Date" in df.columns:
        if len(date_range) == 2:
            start = pd.to_datetime(date_range[0])
            end = pd.to_datetime(date_range[1])
            df = df[(df["Date"] >= start) & (df["Date"] <= end)]
        else:
            df = df[df["Year"].isin(year_sel)]

    if "Shift" in df.columns and shift_sel:
        df = df[df["Shift"].isin(shift_sel)]

    return df

daily_f = apply_filters(daily)
machine_f = apply_filters(machine)
quality_f = apply_filters(quality)
remarks_f = apply_filters(remarks)

# =====================================================
# SMART AGGREGATION
# =====================================================
aggregation_level = "monthly"
if len(date_range) == 2:
    days_diff = (pd.to_datetime(date_range[1]) - pd.to_datetime(date_range[0])).days + 1
    if days_diff <= 31:
        aggregation_level = "daily"
    elif days_diff <= 90:
        aggregation_level = "weekly"
    else:
        aggregation_level = "monthly"

# =====================================================
# TABS
# =====================================================
tab_prod, tab_machine, tab_quality = st.tabs(
    ["📊 Production", "⚙️ Machine", "🧪 Quality"]
)

# =====================================================
# ================= PRODUCTION =======================
# =====================================================
with tab_prod:

    st.subheader("📊 Production Dashboard")

    total_prod = daily_f["Total Production (kg)"].sum()
    total_target = daily_f["Target Production (kg)"].sum()
    achievement = total_prod / total_target if total_target > 0 else 0

    peak_day = (
        daily_f.groupby("Date")["Total Production (kg)"].sum().idxmax()
        if not daily_f.empty else None
    )

    lowest_output_day = (
        daily_f.groupby("Date")["Total Production (kg)"].sum().idxmin()
        if not daily_f.empty else None
    )

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Production (kg)", f"{total_prod:,.0f}")
    c2.metric("Target Production (kg)", f"{total_target:,.0f}")
    c3.metric("Target Achievement (%)", f"{achievement:.1%}")
    c4.metric(
        "Peak Production Day",
        peak_day.strftime("%d %b %Y") if peak_day is not None else "N/A"
    )

    st.divider()

    # ----- Production Trend -----
    st.subheader("📈 Production Trend (Actual vs Target)")
    df = daily_f.copy()

    if aggregation_level == "daily":
        grp = df.groupby("Date").agg(
            Actual=("Total Production (kg)", "sum"),
            Target=("Target Production (kg)", "sum")
        ).reset_index()
        grp["Label"] = grp["Date"].dt.strftime("%d %b")

    elif aggregation_level == "weekly":
        df["Week_Start"] = df["Date"] - pd.to_timedelta(df["Date"].dt.weekday, unit="D")
        grp = df.groupby("Week_Start").agg(
            Actual=("Total Production (kg)", "sum"),
            Target=("Target Production (kg)", "sum")
        ).reset_index()
        grp["Label"] = "Week of " + grp["Week_Start"].dt.strftime("%d %b")

    else:
        grp = df.groupby(["Year", "Month", "Month_Name"]).agg(
            Actual=("Total Production (kg)", "sum"),
            Target=("Target Production (kg)", "sum")
        ).reset_index().sort_values(["Year", "Month"])
        grp["Label"] = grp["Month_Name"] + " " + grp["Year"].astype(str)

    fig = px.bar(grp, x="Label", y="Actual", text_auto=True)
    fig.add_scatter(x=grp["Label"], y=grp["Target"],
                    mode="lines+markers", name="Target Production")

    st.markdown(
        "<div style='text-align:right;font-size:13px;color:#1f77b4;'>🔵 Target Production</div>",
        unsafe_allow_html=True
    )

    st.plotly_chart(fig, use_container_width=True)

    # ----- Efficiency -----
    st.subheader("📈 Efficiency Trend")
    st.caption("Efficiency = Actual Production ÷ Target Production")

    grp["Efficiency"] = grp["Actual"] / grp["Target"]
    fig = px.line(grp, x="Label", y="Efficiency",
                  markers=True,
                  text=grp["Efficiency"].apply(lambda x: f"{x:.0%}"))
    fig.update_yaxes(tickformat=".0%")
    st.plotly_chart(fig, use_container_width=True)

    # ----- Bottom Machines -----
    st.subheader("⚠️ Bottom Producing Machines")
    bottom_n = st.number_input("Show least producing machines",
                               min_value=1, max_value=100, value=5)

    least = machine_f.groupby("Machine No")["Kg Produced"]\
        .sum().reset_index().sort_values("Kg Produced").head(bottom_n)

    fig = px.bar(least, x="Kg Produced", y="Machine No",
                 orientation="h", text_auto=True)
    st.plotly_chart(fig, use_container_width=True)

# =====================================================
# ================= MACHINE ==========================
# =====================================================
with tab_machine:

    st.subheader("⚙️ Machine Dashboard")

    total_running = machine_f["Running Hours"].sum()
    total_idle = machine_f["Idle Hours"].sum()
    utilization = total_running / (total_running + total_idle) if (total_running + total_idle) > 0 else 0

    m1, m2, m3 = st.columns(3)
    m1.metric("Total Running Hours", f"{total_running:,.0f}")
    m2.metric("Total Idle Hours", f"{total_idle:,.0f}")
    m3.metric("Overall Utilization (%)", f"{utilization:.1%}")

    st.divider()

    

    # ----- Machine Table -----
    st.subheader("Machine Running & Idle Summary")

    st.markdown("### 🔧 Machine Filter")

    machine_selection = st.multiselect(
        "Select Machine No",
        options=sorted(machine_f["Machine No"].dropna().unique()),
        placeholder="All Machines"
    )

    if machine_selection:
        machine_filtered = machine_f[
            machine_f["Machine No"].isin(machine_selection)
        ]
    else:
        machine_filtered = machine_f.copy()

    machine_summary = machine_filtered.groupby("Machine No").agg(
        Running_Hours=("Running Hours", "sum"),
        Idle_Hours=("Idle Hours", "sum")
    ).reset_index()

    machine_summary["Utilization (%)"] = (
        machine_summary["Running_Hours"] /
        (machine_summary["Running_Hours"] + machine_summary["Idle_Hours"])
    ) * 100

    st.data_editor(machine_summary,
                   use_container_width=True,
                   hide_index=True,
                   disabled=True)

    st.divider()

    # ----- Utilization Trend -----
    st.subheader("📈 Machine Utilization Trend")

    selected_machines = st.multiselect(
        "Select Machine(s) for Trend",
        options=sorted(machine_f["Machine No"].unique())
    )

    util_df = machine_f[machine_f["Machine No"].isin(selected_machines)] \
        if selected_machines else machine_f.copy()

    if aggregation_level == "daily":
        grp = util_df.groupby("Date").agg(
            Running=("Running Hours", "sum"),
            Idle=("Idle Hours", "sum")
        ).reset_index()
        grp["Label"] = grp["Date"].dt.strftime("%d %b")

    elif aggregation_level == "weekly":
        util_df["Week_Start"] = util_df["Date"] - \
            pd.to_timedelta(util_df["Date"].dt.weekday, unit="D")
        grp = util_df.groupby("Week_Start").agg(
            Running=("Running Hours", "sum"),
            Idle=("Idle Hours", "sum")
        ).reset_index()
        grp["Label"] = "Week of " + grp["Week_Start"].dt.strftime("%d %b")

    else:
        grp = util_df.groupby(["Year", "Month", "Month_Name"]).agg(
            Running=("Running Hours", "sum"),
            Idle=("Idle Hours", "sum")
        ).reset_index().sort_values(["Year", "Month"])
        grp["Label"] = grp["Month_Name"] + " " + grp["Year"].astype(str)

    grp["Utilization"] = grp["Running"] / (grp["Running"] + grp["Idle"])

    fig = px.line(grp, x="Label", y="Utilization",
                  markers=True,
                  text=grp["Utilization"].apply(lambda x: f"{x:.0%}"))
    fig.update_yaxes(tickformat=".0%")
    st.plotly_chart(fig, use_container_width=True)

# =====================================================
# ================= QUALITY ==========================
# =====================================================
with tab_quality:

    st.subheader("🧪 Quality Dashboard")

    total_rej = quality_f.loc[quality_f["Status"] == "Rejected", "Kg Affected"].sum()
    total_prod = machine_f["Kg Produced"].sum()
    rej_rate = total_rej / total_prod if total_prod > 0 else 0

    q1, q2 = st.columns(2)
    q1.metric("Total Rejected Quantity (kg)", f"{total_rej:,.0f}")
    q2.metric("Rejection Rate (%)", f"{rej_rate:.2%}")

    st.divider()

    # ----- Rejection Trend -----
    st.subheader("📉 Rejection Trend")

    df = quality_f.copy()

    if aggregation_level == "daily":
        grp = df.groupby("Date")["Kg Affected"].sum().reset_index()
        grp["Label"] = grp["Date"].dt.strftime("%d %b")

    elif aggregation_level == "weekly":
        df["Week_Start"] = df["Date"] - \
            pd.to_timedelta(df["Date"].dt.weekday, unit="D")
        grp = df.groupby("Week_Start")["Kg Affected"].sum().reset_index()
        grp["Label"] = "Week of " + grp["Week_Start"].dt.strftime("%d %b")

    else:
        grp = df.groupby(["Year", "Month", "Month_Name"])["Kg Affected"]\
            .sum().reset_index().sort_values(["Year", "Month"])
        grp["Label"] = grp["Month_Name"] + " " + grp["Year"].astype(str)

    fig = px.line(grp, x="Label", y="Kg Affected", markers=True)
    st.plotly_chart(fig, use_container_width=True)

    st.divider()

   # =====================================================
    # 🚨 OPEN ISSUES (WITH COLUMN FILTERS)
    # =====================================================

    st.subheader("🚨 Open Issues")

    # Work on a copy
    open_issues = remarks_f.copy()

    # Remove closed issues
    open_issues = open_issues[open_issues["Status"] != "Closed"]

    if open_issues.empty:
        st.info("No open issues for selected filters.")
    else:

        # ----------------------------
        # COLUMN FILTERS (EXCEL STYLE)
        # ----------------------------
        f1, f2, f3, f4 = st.columns(4)

        with f1:
            issue_type_filter = st.multiselect(
                "Issue Type",
                options=sorted(open_issues["Issue Type"].dropna().unique()),
                placeholder="All"
            )

        with f2:
            shift_filter = st.multiselect(
                "Shift",
                options=sorted(open_issues["Shift"].dropna().unique()),
                placeholder="All"
            )

        with f3:
            status_filter = st.multiselect(
                "Status",
                options=sorted(open_issues["Status"].dropna().unique()),
                placeholder="All"
            )

        with f4:
            responsible_filter = st.multiselect(
                "Responsible Person",
                options=sorted(open_issues["Responsible Person"].dropna().unique()),
                placeholder="All"
            )

        # ----------------------------
        # APPLY FILTERS
        # ----------------------------
        if issue_type_filter:
            open_issues = open_issues[
                open_issues["Issue Type"].isin(issue_type_filter)
            ]

        if shift_filter:
            open_issues = open_issues[
                open_issues["Shift"].isin(shift_filter)
            ]

        if status_filter:
            open_issues = open_issues[
                open_issues["Status"].isin(status_filter)
            ]

        if responsible_filter:
            open_issues = open_issues[
                open_issues["Responsible Person"].isin(responsible_filter)
            ]

        # ----------------------------
        # CLEAN VIEW (HIDE EXTRA COLUMNS)
        # ----------------------------
        columns_to_hide = ["Year", "Month", "Week"]
        open_issues_view = open_issues.drop(
            columns=columns_to_hide,
            errors="ignore"
        )

        # ----------------------------
        # DISPLAY TABLE
        # ----------------------------
        st.data_editor(
            open_issues_view,
            use_container_width=True,
            hide_index=True,
            disabled=True
        )
