import streamlit as st
import pandas as pd
import plotly.express as px
import re
from datetime import date
from supabase import create_client


# =========================================================
# PAGE CONFIG
# =========================================================

st.set_page_config(
    page_title="Smart Budget Tracker",
    page_icon="💰",
    layout="wide"
)


# =========================================================
# CUSTOM CSS
# =========================================================

st.markdown("""
<style>

.main {
    background-color: #f7f9fc;
}

.block-container {
    padding-top: 2rem;
}

h1 {
    font-size: 2.5rem;
}

.metric-card {
    padding: 20px;
    border-radius: 12px;
    background: white;
    box-shadow: 0 2px 8px rgba(0,0,0,0.08);
}

</style>
""", unsafe_allow_html=True)


# =========================================================
# SUPABASE CONNECTION
# =========================================================

SUPABASE_URL = st.secrets["SUPABASE_URL"]
SUPABASE_KEY = st.secrets["SUPABASE_KEY"]

supabase = create_client(
    SUPABASE_URL,
    SUPABASE_KEY
)


# =========================================================
# TITLE
# =========================================================

st.title("💰 Smart Monthly Budget Tracker")

st.caption(
    "Track expenses • Monitor budget • Categorize spending • "
    "Analyze your monthly expenses"
)

st.divider()


# =========================================================
# SIDEBAR
# =========================================================

st.sidebar.title("⚙️ Settings")

username = st.sidebar.text_input(
    "👤 Username"
)

if not username:
    st.info("👈 Enter your username from the sidebar to continue.")
    st.stop()


# =========================================================
# CREATE USER IF NOT EXISTS
# =========================================================

user_response = (
    supabase
    .table("users")
    .select("*")
    .eq("username", username)
    .execute()
)

if user_response.data:

    user = user_response.data[0]

    salary = float(user.get("salary") or 0)
    budget_limit = float(user.get("budget_limit") or 0)

else:

    try:

        supabase.table("users").insert({
            "username": username,
            "salary": 0,
            "budget_limit": 0
        }).execute()

        salary = 0
        budget_limit = 0

    except Exception as e:

        st.error("Could not create user.")
        st.exception(e)
        st.stop()


# =========================================================
# MONTHLY SETTINGS
# =========================================================

st.sidebar.divider()

st.sidebar.subheader("💵 Monthly Settings")

new_salary = st.sidebar.number_input(
    "Monthly Salary (₹)",
    min_value=0.0,
    value=float(salary),
    step=1000.0
)

new_budget = st.sidebar.number_input(
    "Monthly Expense Limit (₹)",
    min_value=0.0,
    value=float(budget_limit),
    step=500.0
)


if st.sidebar.button("💾 Save Monthly Settings"):

    try:

        supabase.table("users").update({
            "salary": float(new_salary),
            "budget_limit": float(new_budget)
        }).eq(
            "username",
            username
        ).execute()

        st.sidebar.success("Settings saved!")

        st.rerun()

    except Exception as e:

        st.sidebar.error("Could not save settings.")
        st.sidebar.exception(e)


# =========================================================
# CATEGORY LIST
# =========================================================

CATEGORIES = [
    "Food",
    "Travel",
    "Entertainment",
    "Shopping",
    "Bills",
    "Mobile",
    "Education",
    "Medical",
    "Groceries",
    "Other"
]


# =========================================================
# AUTOMATIC CATEGORY DETECTION
# =========================================================

def detect_category(description):

    text = str(description).lower()

    if any(word in text for word in [
        "uber", "ola", "rapido", "metro", "bus",
        "train", "cab", "auto", "travel"
    ]):
        return "Travel"

    if any(word in text for word in [
        "restaurant", "hotel", "food", "swiggy",
        "zomato", "cafe", "biryani", "pizza",
        "dominos", "mcdonald", "kfc"
    ]):
        return "Food"

    if any(word in text for word in [
        "movie", "cinema", "bookmyshow",
        "netflix", "spotify", "entertainment"
    ]):
        return "Entertainment"

    if any(word in text for word in [
        "amazon", "flipkart", "myntra",
        "shopping", "meesho"
    ]):
        return "Shopping"

    if any(word in text for word in [
        "electricity", "water bill", "gas bill",
        "bill payment", "utility"
    ]):
        return "Bills"

    if any(word in text for word in [
        "jio", "airtel", "vi ", "recharge",
        "mobile recharge"
    ]):
        return "Mobile"

    if any(word in text for word in [
        "college", "university", "education",
        "exam", "fees", "course"
    ]):
        return "Education"

    if any(word in text for word in [
        "hospital", "medical", "pharmacy",
        "medicine", "doctor"
    ]):
        return "Medical"

    if any(word in text for word in [
        "grocery", "groceries", "dmart",
        "vegetables", "supermarket"
    ]):
        return "Groceries"

    return "Other"


# =========================================================
# PHONEPE PDF EXTRACTION
# =========================================================

def extract_phonepe_pdf(uploaded_file):

    from pypdf import PdfReader

    reader = PdfReader(uploaded_file)

    all_text = ""

    for page in reader.pages:

        text = page.extract_text()

        if text:
            all_text += "\n" + text

    if not all_text.strip():
        return pd.DataFrame()

    lines = [
        line.strip()
        for line in all_text.splitlines()
        if line.strip()
    ]

    transactions = []

    # -----------------------------------------------------
    # Pattern for dates
    # -----------------------------------------------------

    date_pattern = re.compile(
        r"^(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)"
        r"\s+\d{1,2},?\s+\d{4}$",
        re.IGNORECASE
    )

    # -----------------------------------------------------
    # Search through PDF text
    # -----------------------------------------------------

    for i, line in enumerate(lines):

        if not date_pattern.match(line):
            continue

        transaction_date = line

        # Look at next few lines
        nearby = lines[i:i + 8]

        block = " ".join(nearby)

        # -------------------------------------------------
        # Amount
        # -------------------------------------------------

        amount_matches = re.findall(
            r"₹\s*([\d,]+(?:\.\d+)?)",
            block
        )

        if not amount_matches:
            continue

        try:

            amount = float(
                amount_matches[-1].replace(",", "")
            )

        except:

            continue

        # -------------------------------------------------
        # Transaction type
        # -------------------------------------------------

        upper_block = block.upper()

        if "CREDIT" in upper_block:

            transaction_type = "CREDIT"

        elif "DEBIT" in upper_block:

            transaction_type = "DEBIT"

        else:

            # If type cannot be identified,
            # don't assume it is an expense.
            continue

        # -------------------------------------------------
        # Time
        # -------------------------------------------------

        time_match = re.search(
            r"\b\d{1,2}:\d{2}\s?(AM|PM)\b",
            block,
            re.IGNORECASE
        )

        if time_match:

            transaction_time = time_match.group(0)

        else:

            transaction_time = ""

        # -------------------------------------------------
        # Description
        # -------------------------------------------------

        description = block

        description = re.sub(
            r"₹\s*[\d,]+(?:\.\d+)?",
            "",
            description
        )

        description = re.sub(
            r"\b(DEBIT|CREDIT)\b",
            "",
            description,
            flags=re.IGNORECASE
        )

        description = re.sub(
            r"\b\d{1,2}:\d{2}\s?(AM|PM)\b",
            "",
            description,
            flags=re.IGNORECASE
        )

        description = description.strip()

        if len(description) > 150:
            description = description[:150]

        # -------------------------------------------------
        # Date conversion
        # -------------------------------------------------

        try:

            dt = pd.to_datetime(
                transaction_date
                + " "
                + transaction_time
            )

        except:

            try:

                dt = pd.to_datetime(
                    transaction_date
                )

            except:

                continue

        # -------------------------------------------------
        # Transaction ID
        # -------------------------------------------------

        transaction_id = (
            f"PHONEPE_{dt.strftime('%Y%m%d%H%M%S')}_"
            f"{amount}_{i}"
        )

        # -------------------------------------------------
        # Category
        # -------------------------------------------------

        if transaction_type == "DEBIT":

            category = detect_category(
                description
            )

        else:

            category = "Income"

        transactions.append({

            "transaction_id": transaction_id,

            "username": username,

            "transaction_date": dt.date(),

            "amount": amount,

            "type": transaction_type,

            "category": category,

            "description": description,

            "source": "PhonePe"

        })

    # -----------------------------------------------------
    # DataFrame
    # -----------------------------------------------------

    df = pd.DataFrame(transactions)

    if not df.empty:

        df = df.drop_duplicates(
            subset=["transaction_id"]
        )

    return df


# =========================================================
# PHONEPE UPLOAD
# =========================================================

st.header("📱 Import PhonePe Transactions")

uploaded_file = st.file_uploader(
    "Upload your PhonePe transaction statement",
    type=["pdf"]
)


if uploaded_file:

    if st.button("🔍 Extract PhonePe Transactions"):

        try:

            extracted_df = extract_phonepe_pdf(
                uploaded_file
            )

            if extracted_df.empty:

                st.error(
                    "❌ No transactions were extracted."
                )

                st.info(
                    "The PDF text format is different from "
                    "the pattern currently supported."
                )

            else:

                st.session_state[
                    "phonepe_transactions"
                ] = extracted_df

                st.success(
                    f"✅ {len(extracted_df)} transactions found."
                )

        except Exception as e:

            st.error(
                "❌ Error while reading the PDF."
            )

            st.exception(e)


# =========================================================
# SHOW IMPORTED PHONEPE TRANSACTIONS
# =========================================================

if "phonepe_transactions" in st.session_state:

    phonepe_df = st.session_state[
        "phonepe_transactions"
    ].copy()

    st.subheader("📄 PhonePe Transactions")

    st.dataframe(
        phonepe_df[
            [
                "transaction_date",
                "description",
                "type",
                "amount",
                "category"
            ]
        ],
        use_container_width=True,
        hide_index=True
    )

    st.info(
        "💡 Unknown payments can be categorized manually "
        "below. This does NOT create another transaction."
    )


    # =====================================================
    # EDIT PHONEPE CATEGORY
    # =====================================================

    debit_phonepe = phonepe_df[
        phonepe_df["type"] == "DEBIT"
    ].copy()

    if not debit_phonepe.empty:

        st.subheader(
            "🏷️ Categorize Unknown PhonePe Payments"
        )

        selected_id = st.selectbox(
            "Select a transaction",
            debit_phonepe["transaction_id"],
            format_func=lambda x: (
                debit_phonepe.loc[
                    debit_phonepe["transaction_id"] == x,
                    "description"
                ].iloc[0]
                + " — ₹"
                + str(
                    debit_phonepe.loc[
                        debit_phonepe["transaction_id"] == x,
                        "amount"
                    ].iloc[0]
                )
            )
        )

        selected_row = debit_phonepe[
            debit_phonepe["transaction_id"]
            == selected_id
        ].iloc[0]

        new_category = st.selectbox(
            "Choose the correct category",
            CATEGORIES,
            index=(
                CATEGORIES.index(
                    selected_row["category"]
                )
                if selected_row["category"] in CATEGORIES
                else 0
            )
        )

        if st.button("💾 Update Category"):

            try:

                # Update local dataframe
                phonepe_df.loc[
                    phonepe_df["transaction_id"]
                    == selected_id,
                    "category"
                ] = new_category

                st.session_state[
                    "phonepe_transactions"
                ] = phonepe_df

                # Update cloud record
                supabase.table(
                    "transactions"
                ).update({
                    "category": new_category
                }).eq(
                    "username",
                    username
                ).eq(
                    "transaction_id",
                    selected_id
                ).execute()

                st.success(
                    "✅ Category updated!"
                )

                st.rerun()

            except Exception as e:

                st.error(
                    "Could not update category."
                )

                st.exception(e)


    # =====================================================
    # SAVE PHONEPE DATA
    # =====================================================

    if st.button(
        "☁️ Save PhonePe Transactions to Cloud"
    ):

        records = []

        for _, row in phonepe_df.iterrows():

            records.append({

                "username":
                    username,

                "transaction_id":
                    row["transaction_id"],

                "transaction_date":
                    str(row["transaction_date"]),

                "amount":
                    float(row["amount"]),

                "type":
                    row["type"],

                "category":
                    row["category"],

                "description":
                    row["description"],

                "source":
                    "PhonePe"

            })

        try:

            supabase.table(
                "transactions"
            ).upsert(
                records,
                on_conflict="username,transaction_id"
            ).execute()

            st.success(
                f"☁️ {len(records)} PhonePe transactions "
                "saved to cloud."
            )

        except Exception as e:

            st.error(
                "❌ Could not save PhonePe transactions."
            )

            st.exception(e)


# =========================================================
# MANUAL EXPENSE ENTRY
# =========================================================

st.divider()

st.header("✍️ Add Expense Manually")

st.caption(
    "Use this for cash expenses or expenses that do not "
    "appear in your PhonePe statement."
)

with st.form("manual_expense_form"):

    col1, col2 = st.columns(2)

    with col1:

        manual_amount = st.number_input(
            "Amount (₹)",
            min_value=0.0,
            step=10.0
        )

        manual_date = st.date_input(
            "Date",
            value=date.today()
        )

        manual_category = st.selectbox(
            "Category",
            CATEGORIES
        )

    with col2:

        manual_paid_to = st.text_input(
            "Paid To / Person"
        )

        manual_description = st.text_input(
            "Description"
        )

    add_expense = st.form_submit_button(
        "➕ Add Expense"
    )


if add_expense:

    if manual_amount <= 0:

        st.error(
            "Please enter an amount greater than ₹0."
        )

    else:

        transaction_id = (
            f"MANUAL_{username}_"
            f"{pd.Timestamp.now().strftime('%Y%m%d%H%M%S%f')}"
        )

        description = manual_description

        if manual_paid_to:

            if description:

                description = (
                    manual_paid_to
                    + " - "
                    + description
                )

            else:

                description = manual_paid_to

        record = {

            "username":
                username,

            "transaction_id":
                transaction_id,

            "transaction_date":
                str(manual_date),

            "amount":
                float(manual_amount),

            "type":
                "DEBIT",

            "category":
                manual_category,

            "description":
                description,

            "source":
                "Manual"

        }

        try:

            supabase.table(
                "transactions"
            ).insert(record).execute()

            st.success(
                "✅ Expense added successfully!"
            )

            st.rerun()

        except Exception as e:

            st.error(
                "❌ Could not add expense."
            )

            st.exception(e)


# =========================================================
# GET ALL TRANSACTIONS FROM SUPABASE
# =========================================================

try:

    response = (
        supabase
        .table("transactions")
        .select("*")
        .eq("username", username)
        .execute()
    )

    if response.data:

        df = pd.DataFrame(
            response.data
        )

    else:

        df = pd.DataFrame()

except Exception as e:

    st.error(
        "Could not load transactions from cloud."
    )

    st.exception(e)

    df = pd.DataFrame()


# =========================================================
# PREPARE DATA
# =========================================================

if not df.empty:

    df["transaction_date"] = pd.to_datetime(
        df["transaction_date"],
        errors="coerce"
    )

    df["amount"] = pd.to_numeric(
        df["amount"],
        errors="coerce"
    ).fillna(0)

    df["type"] = df["type"].fillna("DEBIT")

    df["category"] = df["category"].fillna("Other")

    df = df.dropna(
        subset=["transaction_date"]
    )


# =========================================================
# CURRENT MONTH
# =========================================================

today = pd.Timestamp.today()

if not df.empty:

    current_month = df[
        (df["transaction_date"].dt.month == today.month)
        &
        (df["transaction_date"].dt.year == today.year)
    ].copy()

else:

    current_month = pd.DataFrame()


# =========================================================
# MONTHLY CALCULATIONS
# =========================================================

if not current_month.empty:

    expense_df = current_month[
        current_month["type"] == "DEBIT"
    ]

    income_df = current_month[
        current_month["type"] == "CREDIT"
    ]

    total_expenses = (
        expense_df["amount"].sum()
    )

    money_received = (
        income_df["amount"].sum()
    )

else:

    total_expenses = 0
    money_received = 0


salary_remaining = (
    salary - total_expenses
)


# =========================================================
# MONTHLY DASHBOARD
# =========================================================

st.divider()

st.header("📊 Monthly Dashboard")

st.caption(
    f"Showing transaction activity for "
    f"{today.strftime('%B %Y')}"
)


col1, col2, col3, col4, col5 = st.columns(5)


col1.metric(
    "💵 Monthly Salary",
    f"₹{salary:,.2f}"
)

col2.metric(
    "💸 Total Expenses",
    f"₹{total_expenses:,.2f}"
)

col3.metric(
    "🎯 Expense Limit",
    f"₹{budget_limit:,.2f}"
)

col4.metric(
    "💰 Salary Remaining",
    f"₹{salary_remaining:,.2f}"
)

col5.metric(
    "📥 Money Received",
    f"₹{money_received:,.2f}"
)


# =========================================================
# BUDGET STATUS
# =========================================================

st.subheader("🎯 Budget Status")

if budget_limit <= 0:

    st.info(
        "Set your monthly expense limit from the sidebar."
    )

else:

    budget_percentage = (
        total_expenses / budget_limit
    ) * 100

    st.progress(
        min(budget_percentage / 100, 1.0)
    )

    st.write(
        f"Budget used: **{budget_percentage:.1f}%**"
    )

    remaining_budget = (
        budget_limit - total_expenses
    )

    if total_expenses > budget_limit:

        st.error(
            f"🚨 BUDGET EXCEEDED! "
            f"You spent ₹{total_expenses - budget_limit:,.2f} "
            f"more than your limit."
        )

    elif budget_percentage >= 80:

        st.warning(
            f"⚠️ Warning! You have already used "
            f"{budget_percentage:.1f}% of your budget."
        )

    else:

        st.success(
            f"✅ You are within your budget. "
            f"₹{remaining_budget:,.2f} remaining."
        )


# =========================================================
# SPENDING ANALYSIS
# =========================================================

st.divider()

st.header("🏷️ Where Is My Money Going?")

if not current_month.empty:

    expense_only = current_month[
        current_month["type"] == "DEBIT"
    ].copy()

    if not expense_only.empty:

        category_data = (
            expense_only
            .groupby("category")["amount"]
            .sum()
            .reset_index()
            .sort_values(
                "amount",
                ascending=False
            )
        )

        # -----------------------------------------------
        # Highest spending category
        # -----------------------------------------------

        highest_category = (
            category_data.iloc[0]["category"]
        )

        highest_amount = (
            category_data.iloc[0]["amount"]
        )

        st.info(
            f"💡 Your highest spending category this month "
            f"is **{highest_category}** — "
            f"₹{highest_amount:,.2f}"
        )

        col1, col2 = st.columns(2)

        with col1:

            fig_pie = px.pie(
                category_data,
                names="category",
                values="amount",
                title="💰 Spending by Category"
            )

            st.plotly_chart(
                fig_pie,
                use_container_width=True
            )

        with col2:

            fig_bar = px.bar(
                category_data,
                x="category",
                y="amount",
                title="📊 Category-wise Spending"
            )

            st.plotly_chart(
                fig_bar,
                use_container_width=True
            )

        st.subheader("📋 Category Summary")

        summary = category_data.copy()

        summary["Percentage"] = (
            summary["amount"]
            / total_expenses
            * 100
        ).round(1)

        summary = summary.rename(
            columns={
                "category": "Category",
                "amount": "Amount (₹)"
            }
        )

        st.dataframe(
            summary[
                [
                    "Category",
                    "Amount (₹)",
                    "Percentage"
                ]
            ],
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info(
            "No expenses available for this month."
        )

else:

    st.info(
        "No transactions available for this month."
    )


# =========================================================
# TRANSACTION HISTORY
# =========================================================

st.divider()

st.header("🧾 Current Month Transaction History")

if not current_month.empty:

    history = current_month[
        [
            "transaction_date",
            "description",
            "category",
            "amount",
            "type",
            "source"
        ]
    ].sort_values(
        "transaction_date",
        ascending=False
    )

    st.dataframe(
        history,
        use_container_width=True,
        hide_index=True
    )

else:

    st.info(
        "No transactions found for this month."
    )


# =========================================================
# DOWNLOAD REPORT
# =========================================================

st.divider()

st.header("📥 Download Monthly Report")

if not current_month.empty:

    csv_data = current_month.to_csv(
        index=False
    )

    st.download_button(
        "⬇️ Download CSV Report",
        data=csv_data,
        file_name=(
            f"budget_report_"
            f"{today.strftime('%B_%Y')}.csv"
        ),
        mime="text/csv"
    )

else:

    st.info(
        "There is no monthly data to download."
    )