
import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
from io import BytesIO

# =========================================================
# PAGE SETTINGS
# =========================================================
st.set_page_config(
    page_title="IT Support Smart Statistics",
    page_icon="📊",
    layout="wide"
)

st.title("📊 IT Support Smart Statistics")
st.write(
    "Upload the IT Support report to analyze repeated problems, "
    "daily and monthly statistics, and smart recommendations."
)

# =========================================================
# HELPER FUNCTIONS
# =========================================================
def normalize(text):
    return str(text).strip().lower().replace("_", " ").replace("-", " ")


def clean_dataframe(df):
    df = df.copy()

    # Remove completely empty rows and columns
    df = df.dropna(how="all")
    df = df.dropna(axis=1, how="all")

    # Clean column names
    df.columns = [str(c).strip() for c in df.columns]

    # Remove Unnamed columns
    df = df.loc[:, ~df.columns.astype(str).str.match(r"^Unnamed", case=False)]

    # Clean text fields
    for col in df.select_dtypes(include="object").columns:
        df[col] = df[col].astype(str).str.strip()
        df[col] = df[col].replace(
            {
                "nan": np.nan,
                "None": np.nan,
                "": np.nan
            }
        )

    return df


def find_column(df, candidates):
    """
    Automatically find a column.
    Candidate order matters: the first/best match is preferred.
    """
    normalized_cols = {normalize(c): c for c in df.columns}

    # Exact match first
    for candidate in candidates:
        key = normalize(candidate)
        if key in normalized_cols:
            return normalized_cols[key]

    # Partial match second
    for candidate in candidates:
        key = normalize(candidate)
        for norm_col, original in normalized_cols.items():
            if key in norm_col or norm_col in key:
                return original

    return None


HEADER_KEYWORDS = [
    "request status",
    "request type",
    "resolution",
    "resolved time",
    "approval status",
    "sla name",
    "sla resolution time",
    "service category",
    "category",
    "subcategory",
    "explanation",
    "description",
    "request description",
    "details",
    "technician",
    "employee",
    "assigned to",
    "assignee",
    "created time",
    "created date"
]


def row_score(row):
    score = 0
    values = [normalize(v) for v in row if pd.notna(v)]

    for value in values:
        for keyword in HEADER_KEYWORDS:
            if value == keyword:
                score += 5
            elif keyword in value or value in keyword:
                score += 1

    return score


def detect_excel_header(file, max_rows=30):
    file.seek(0)
    raw = pd.read_excel(file, header=None, nrows=max_rows)

    best_row = 0
    best_score = -1

    for i in range(len(raw)):
        score = row_score(raw.iloc[i].tolist())
        if score > best_score:
            best_score = score
            best_row = i

    file.seek(0)
    return best_row


def detect_csv_header(file, max_rows=30):
    file.seek(0)
    raw = pd.read_csv(file, header=None, nrows=max_rows)

    best_row = 0
    best_score = -1

    for i in range(len(raw)):
        score = row_score(raw.iloc[i].tolist())
        if score > best_score:
            best_score = score
            best_row = i

    file.seek(0)
    return best_row


def load_data(file):
    filename = file.name.lower()

    if filename.endswith(".csv"):
        header_row = detect_csv_header(file)
        file.seek(0)
        df = pd.read_csv(file, header=header_row)
        return df

    if filename.endswith(".xlsx") or filename.endswith(".xls"):
        header_row = detect_excel_header(file)
        file.seek(0)
        df = pd.read_excel(file, header=header_row)
        return df

    raise ValueError("Unsupported file type.")


def make_recommendation(problem, count):
    text = str(problem).lower()

    if any(x in text for x in ["password", "login", "account", "sign in"]):
        return (
            "Create a standard login/password troubleshooting guide and "
            "use self-service password reset where possible."
        )

    if any(x in text for x in ["printer", "printing", "print"]):
        return (
            "Create a standard printer troubleshooting checklist and "
            "investigate the common printer or network cause."
        )

    if any(x in text for x in ["network", "internet", "wifi", "wi-fi"]):
        return (
            "Review network reliability and create a standard "
            "network troubleshooting process."
        )

    if any(x in text for x in ["outlook", "email", "mail"]):
        return (
            "Prepare a standard Outlook/email troubleshooting guide "
            "for repeated email-related issues."
        )

    if any(x in text for x in ["software", "application", "system", "app"]):
        return (
            "Identify the common application failure and create "
            "a standard resolution procedure."
        )

    if count >= 20:
        return (
            "This issue is highly repeated. Investigate the root cause "
            "and consider a permanent fix or self-service solution."
        )

    if count >= 10:
        return (
            "Create a standard troubleshooting guide to reduce "
            "handling time for this recurring issue."
        )

    return (
        "Monitor this issue and document the successful resolution "
        "for future IT Support requests."
    )


# =========================================================
# 1. UPLOAD FILE
# =========================================================
st.header("1. Upload IT Support Report")

uploaded_file = st.file_uploader(
    "Upload Excel or CSV file",
    type=["xlsx", "xls", "csv"]
)

if uploaded_file is None:
    st.info("Upload the IT Support file to start the analysis.")
    st.stop()


# =========================================================
# 2. LOAD + CLEAN AUTOMATICALLY
# =========================================================
try:
    df = load_data(uploaded_file)
    df = clean_dataframe(df)
except Exception as e:
    st.error(f"Could not read the file: {e}")
    st.stop()

if df.empty:
    st.warning("The uploaded file does not contain usable data.")
    st.stop()


# =========================================================
# 3. AUTOMATIC COLUMN DETECTION
# =========================================================

# IMPORTANT:
# Repeated problems use Explanation / Description.
# Subject is intentionally NOT used.
problem_col = find_column(
    df,
    [
        "Explanation",
        "Problem Explanation",
        "Request Explanation",
        "Description",
        "Request Description",
        "Issue Description",
        "Details",
        "Problem Details",
        "Request Details"
    ]
)

# Subject is detected separately so the user can choose
# whether repeated-problem analysis is based on Subject or Explanation.
subject_col = find_column(
    df,
    [
        "Subject",
        "Request Subject",
        "Ticket Subject"
    ]
)

explanation_col = problem_col

date_col = find_column(
    df,
    [
        "Created Time",
        "Created Date",
        "Request Date",
        "Resolved Time",
        "Resolved Date",
        "Date",
        "Closed Date"
    ]
)

status_col = find_column(
    df,
    [
        "Request Status",
        "Status",
        "Ticket Status"
    ]
)

employee_col = find_column(
    df,
    [
        "Assigned To",
        "Assignee",
        "Technician",
        "Employee",
        "Support Agent",
        "Resolved By",
        "Owner"
    ]
)


# =========================================================
# DATE FIELDS
# =========================================================
if date_col:
    df[date_col] = pd.to_datetime(df[date_col], errors="coerce")

    df["__date"] = df[date_col].dt.date
    df["__month"] = df[date_col].dt.to_period("M").astype(str)
    df["__day_name"] = df[date_col].dt.day_name()

else:
    df["__date"] = pd.NaT
    df["__month"] = np.nan
    df["__day_name"] = np.nan


# =========================================================
# 2. DATASET SUMMARY
# =========================================================
st.header("2. Dataset Summary")

total_requests = len(df)
missing_values = int(
    df.drop(
        columns=["__date", "__month", "__day_name"],
        errors="ignore"
    ).isna().sum().sum()
)

c1, c2, c3 = st.columns(3)

c1.metric("Total Requests", f"{total_requests:,}")
c2.metric(
    "Total Columns",
    f"{len(df.drop(columns=['__date', '__month', '__day_name'], errors='ignore').columns):,}"
)
c3.metric("Missing Values", f"{missing_values:,}")

with st.expander("Preview uploaded data"):
    st.dataframe(
        df.drop(
            columns=["__date", "__month", "__day_name"],
            errors="ignore"
        ),
        use_container_width=True,
        height=350
    )


# =========================================================
# 3. REPEATED PROBLEMS
# =========================================================
st.header("3. Repeated Problems Analysis")

available_analysis = []
if subject_col:
    available_analysis.append("Subject")
if explanation_col:
    available_analysis.append("Explanation")

if len(available_analysis) > 1:
    analysis_choice = st.radio(
        "Analyze repeated problems by:",
        available_analysis,
        horizontal=True,
        key="repeated_problem_method"
    )
elif len(available_analysis) == 1:
    analysis_choice = available_analysis[0]
else:
    analysis_choice = None

if analysis_choice == "Subject":
    problem_col = subject_col
elif analysis_choice == "Explanation":
    problem_col = explanation_col
else:
    problem_col = None

if not problem_col:
    st.warning(
        "The system could not find a Subject or Explanation/Description column "
        "for repeated-problem analysis."
    )
else:
    repeated = (
        df[problem_col]
        .dropna()
        .astype(str)
        .value_counts()
        .reset_index()
    )

    repeated.columns = ["Problem", "Count"]

    top_repeated = repeated.head(10)

    left, right = st.columns([1.35, 1])

    with left:
        fig_repeat = px.bar(
            top_repeated.sort_values("Count"),
            x="Count",
            y="Problem",
            orientation="h",
            text_auto=True,
            title=f"Top 10 Repeated Problems by {analysis_choice}"
        )

        fig_repeat.update_layout(
            xaxis_title="Number of Requests",
            yaxis_title=analysis_choice
        )

        st.plotly_chart(
            fig_repeat,
            use_container_width=True
        )

    with right:
        st.subheader("Top Repeated Problems")

        st.dataframe(
            top_repeated,
            use_container_width=True,
            hide_index=True
        )

    if not top_repeated.empty:
        top_problem = top_repeated.iloc[0]

        st.success(
            f"Most repeated problem: "
            f"**{top_problem['Problem']}** "
            f"with **{int(top_problem['Count'])} requests**."
        )


# =========================================================
# 4. MONTHLY STATISTICS
# =========================================================
st.header("4. Monthly Statistics")

if not date_col:
    st.warning("No date column was detected for monthly statistics.")

else:
    monthly = (
        df.dropna(subset=["__month"])
        .groupby("__month")
        .size()
        .reset_index(name="Requests")
        .sort_values("__month")
    )

    if monthly.empty:
        st.info("No valid monthly data was found.")

    elif len(monthly) == 1:
        only_month = monthly.iloc[0]

        st.metric(
            f"Requests in {only_month['__month']}",
            f"{int(only_month['Requests'])}"
        )

        st.caption(
            "Only one month is available in this uploaded report, "
            "so a monthly comparison chart is not needed."
        )

    else:
        monthly_chart_type = st.radio(
            "Select monthly chart style",
            ["Line Chart", "Bar Chart"],
            horizontal=True,
            key="monthly_chart_style"
        )

        if monthly_chart_type == "Line Chart":
            fig_month = px.line(
                monthly,
                x="__month",
                y="Requests",
                markers=True,
                title="Number of IT Support Requests by Month"
            )
        else:
            fig_month = px.bar(
                monthly,
                x="__month",
                y="Requests",
                text_auto=True,
                title="Number of IT Support Requests by Month"
            )

        fig_month.update_layout(
            xaxis_title="Month",
            yaxis_title="Number of Requests"
        )

        st.plotly_chart(
            fig_month,
            use_container_width=True
        )

        busiest_month = monthly.loc[
            monthly["Requests"].idxmax()
        ]

        st.info(
            f"Highest request month: "
            f"**{busiest_month['__month']}** "
            f"with **{int(busiest_month['Requests'])} requests**."
        )


# =========================================================
# 5. DAILY STATISTICS
# =========================================================
st.header("5. Daily Statistics")

if not date_col:
    st.warning("No date column was detected for daily statistics.")

else:
    daily = (
        df.dropna(subset=["__date"])
        .groupby("__date")
        .size()
        .reset_index(name="Requests")
        .sort_values("__date")
    )

    if daily.empty:
        st.info("No valid daily data was found.")

    else:
        daily_chart_type = st.radio(
            "Select daily chart style",
            ["Line Chart", "Bar Chart"],
            horizontal=True,
            key="daily_chart_style"
        )

        if daily_chart_type == "Line Chart":
            fig_daily = px.line(
                daily,
                x="__date",
                y="Requests",
                markers=True,
                title="Number of IT Support Requests by Day"
            )
        else:
            fig_daily = px.bar(
                daily,
                x="__date",
                y="Requests",
                text_auto=True,
                title="Number of IT Support Requests by Day"
            )

        fig_daily.update_layout(
            xaxis_title="Date",
            yaxis_title="Number of Requests"
        )

        st.plotly_chart(
            fig_daily,
            use_container_width=True
        )

        busiest_day = daily.loc[
            daily["Requests"].idxmax()
        ]

        st.info(
            f"Busiest day: "
            f"**{busiest_day['__date']}** "
            f"with **{int(busiest_day['Requests'])} requests**."
        )

        # -------------------------------------------------
        # REQUESTS BY DAY OF WEEK
        # -------------------------------------------------
        st.subheader("Requests by Day of Week")

        day_order = [
            "Monday",
            "Tuesday",
            "Wednesday",
            "Thursday",
            "Friday",
            "Saturday",
            "Sunday"
        ]

        day_week = (
            df.dropna(subset=["__day_name"])
            .groupby("__day_name")
            .size()
            .reindex(day_order, fill_value=0)
            .reset_index(name="Requests")
        )

        day_week.columns = ["Day", "Requests"]

        day_chart_type = st.radio(
            "Select day-of-week chart style",
            ["Bar Chart", "Line Chart"],
            horizontal=True,
            key="day_week_chart_style"
        )

        if day_chart_type == "Bar Chart":
            fig_week = px.bar(
                day_week,
                x="Day",
                y="Requests",
                text_auto=True,
                title="IT Support Requests by Day of Week"
            )
        else:
            fig_week = px.line(
                day_week,
                x="Day",
                y="Requests",
                markers=True,
                title="IT Support Requests by Day of Week"
            )

        fig_week.update_layout(
            xaxis_title="Day",
            yaxis_title="Number of Requests"
        )

        st.plotly_chart(
            fig_week,
            use_container_width=True
        )


# =========================================================
# 6. SMART RECOMMENDATIONS
# =========================================================
st.header("6. Smart Recommendations")

if not problem_col:
    st.warning(
        "Recommendations need a Subject or Explanation/Description column."
    )

else:
    recommendations = repeated.head(10).copy()

    recommendations["Recommendation"] = recommendations.apply(
        lambda row: make_recommendation(
            row["Problem"],
            int(row["Count"])
        ),
        axis=1
    )

    st.dataframe(
        recommendations,
        use_container_width=True,
        hide_index=True
    )

    if not recommendations.empty:
        main = recommendations.iloc[0]

        st.success(
            f"Main recommendation for "
            f"**{main['Problem']}**: "
            f"{main['Recommendation']}"
        )


# =========================================================
# 7. DOWNLOAD RESULTS
# =========================================================
st.header("7. Download Results")

output = BytesIO()

with pd.ExcelWriter(
    output,
    engine="openpyxl"
) as writer:

    clean_export = df.drop(
        columns=[
            "__date",
            "__month",
            "__day_name"
        ],
        errors="ignore"
    )

    clean_export.to_excel(
        writer,
        index=False,
        sheet_name="Cleaned Data"
    )

    if problem_col:
        repeated.to_excel(
            writer,
            index=False,
            sheet_name="Repeated Problems"
        )

        recommendations.to_excel(
            writer,
            index=False,
            sheet_name="Recommendations"
        )

    if date_col and not monthly.empty:
        monthly.rename(
            columns={"__month": "Month"}
        ).to_excel(
            writer,
            index=False,
            sheet_name="Monthly Statistics"
        )

    if date_col and not daily.empty:
        daily.rename(
            columns={"__date": "Date"}
        ).to_excel(
            writer,
            index=False,
            sheet_name="Daily Statistics"
        )

output.seek(0)

st.download_button(
    "⬇️ Download Analysis Report",
    data=output,
    file_name="IT_Support_Smart_Statistics_Report.xlsx",
    mime=(
        "application/vnd.openxmlformats-officedocument."
        "spreadsheetml.sheet"
    )
)

st.caption(
    "IT Support Smart Statistics — repeated problems, "
    "daily/monthly analysis, and recommendations."
)