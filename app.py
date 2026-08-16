import sqlite3
import csv
import io

from flask import Flask, render_template, request, redirect, Response

from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
from reportlab.lib.styles import getSampleStyleSheet

app = Flask(__name__)

DATABASE = "smartbudget.db"


def create_table():
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            amount REAL NOT NULL,
            category TEXT NOT NULL,
            date TEXT NOT NULL
        )
    """)

    conn.commit()
    conn.close()

def update_database():

    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()

    try:
        cursor.execute(
            "ALTER TABLE expenses ADD COLUMN category TEXT"
        )

    except:
        pass


    try:
        cursor.execute(
            "ALTER TABLE expenses ADD COLUMN date TEXT"
        )

    except:
        pass


    conn.commit()
    conn.close()

@app.route("/")
def home():
    from datetime import datetime

    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()

    # Fetch all expenses
    cursor.execute("""
        SELECT id, name, amount, category, date
        FROM expenses
        ORDER BY date DESC, id DESC
    """)
    expenses = cursor.fetchall()

    # Calculate total spending
    cursor.execute("SELECT SUM(amount) FROM expenses")
    total = cursor.fetchone()[0] or 0

    # Category-wise spending for the chart
    cursor.execute("""
        SELECT category, SUM(amount)
        FROM expenses
        WHERE category IS NOT NULL
        GROUP BY category
    """)
    category_data = cursor.fetchall()

    categories = []
    amounts = []

    for category, amount in category_data:
        if category:
            categories.append(category)
            amounts.append(amount)

    # Get current month in YYYY-MM format
    current_month = datetime.now().strftime("%Y-%m")

    # Current month's total spending
    cursor.execute("""
        SELECT SUM(amount)
        FROM expenses
        WHERE date LIKE ?
    """, (current_month + "%",))

    monthly_total = cursor.fetchone()[0] or 0

    # Current month's transaction count
    cursor.execute("""
        SELECT COUNT(*)
        FROM expenses
        WHERE date LIKE ?
    """, (current_month + "%",))

    monthly_transaction_count = cursor.fetchone()[0]

    if monthly_transaction_count > 0:
        average_expense = monthly_total / monthly_transaction_count
    else:
        average_expense = 0

    # Total number of transactions
    cursor.execute("SELECT COUNT(*) FROM expenses")
    transaction_count = cursor.fetchone()[0]

    # Highest single expense
    cursor.execute("SELECT MAX(amount) FROM expenses")
    highest_expense = cursor.fetchone()[0] or 0

    # Most frequently used category
    cursor.execute("""
        SELECT category, COUNT(*) AS category_count
        FROM expenses
        WHERE category IS NOT NULL
        GROUP BY category
        ORDER BY category_count DESC
        LIMIT 1
    """)

    top_category_result = cursor.fetchone()

    if top_category_result:
        top_category = top_category_result[0]
    else:
        top_category = "None"

    # Current month's category-wise spending
    cursor.execute("""
        SELECT category, SUM(amount)
        FROM expenses
        WHERE date LIKE ?
        AND category IS NOT NULL
        GROUP BY category
    """, (current_month + "%",))

    monthly_category_data = cursor.fetchall()

    conn.close()

    # -------------------------------------------------
    # BUDGET RECOMMENDATION ENGINE
    # -------------------------------------------------

    recommendations = []

    if monthly_total == 0:
        recommendations.append({
            "type": "info",
            "title": "Start recording expenses",
            "message": (
                "No expenses have been recorded for the current month. "
                "Add a few transactions to receive personalized recommendations."
            )
        })

    else:
        category_percentages = {}

        for category, category_amount in monthly_category_data:
            if category:
                percentage = (category_amount / monthly_total) * 100
                category_percentages[category.lower()] = {
                    "name": category,
                    "amount": category_amount,
                    "percentage": percentage
                }

        # Food recommendation
        food_data = category_percentages.get("food")

        if food_data and food_data["percentage"] >= 35:
            recommendations.append({
                "type": "warning",
                "title": "High food spending",
                "message": (
                    f"Food represents {food_data['percentage']:.1f}% of your "
                    "monthly expenses. Consider reducing restaurant orders "
                    "or planning meals in advance."
                )
            })

        # Entertainment recommendation
        entertainment_data = category_percentages.get("entertainment")

        if entertainment_data and entertainment_data["percentage"] >= 20:
            recommendations.append({
                "type": "warning",
                "title": "Review entertainment expenses",
                "message": (
                    f"Entertainment accounts for "
                    f"{entertainment_data['percentage']:.1f}% of this month's "
                    "spending. Setting a weekly entertainment limit may help."
                )
            })

        # Shopping recommendation
        shopping_data = category_percentages.get("shopping")

        if shopping_data and shopping_data["percentage"] >= 25:
            recommendations.append({
                "type": "warning",
                "title": "Shopping expenses are significant",
                "message": (
                    f"Shopping represents {shopping_data['percentage']:.1f}% "
                    "of your monthly spending. Review non-essential purchases "
                    "before buying."
                )
            })

        # Transport recommendation
        transport_data = category_percentages.get("transport")

        if transport_data and transport_data["percentage"] >= 20:
            recommendations.append({
                "type": "info",
                "title": "Optimize transport costs",
                "message": (
                    f"Transport represents {transport_data['percentage']:.1f}% "
                    "of your monthly expenses. Public transport, ride sharing, "
                    "or route planning could reduce this amount."
                )
            })

        # Detect the largest spending category
        if monthly_category_data:
            largest_category = max(
                monthly_category_data,
                key=lambda item: item[1]
            )

            largest_category_name = largest_category[0]
            largest_category_amount = largest_category[1]
            largest_category_percentage = (
                largest_category_amount / monthly_total
            ) * 100

            if largest_category_percentage >= 40:
                recommendations.append({
                    "type": "warning",
                    "title": "Spending is concentrated",
                    "message": (
                        f"{largest_category_name} is your largest category and "
                        f"uses {largest_category_percentage:.1f}% of this "
                        "month's spending. Review this category for possible savings."
                    )
                })

        # Large single expense recommendation
        if highest_expense >= monthly_total * 0.40:
            recommendations.append({
                "type": "info",
                "title": "Large individual expense detected",
                "message": (
                    f"Your highest recorded expense is ₹{highest_expense:.2f}. "
                    "Large purchases should be planned separately from regular "
                    "monthly spending."
                )
            })

        # Positive recommendation
        if len(monthly_category_data) >= 3:
            highest_percentage = max(
                (amount / monthly_total) * 100
                for _, amount in monthly_category_data
            )

            if highest_percentage < 35:
                recommendations.append({
                    "type": "success",
                    "title": "Balanced spending pattern",
                    "message": (
                        "Your spending is distributed across several categories "
                        "without one category dominating the budget."
                    )
                })

        # General recommendation when no warning rule is triggered
        if not recommendations:
            recommendations.append({
                "type": "success",
                "title": "Spending looks controlled",
                "message": (
                    "No unusually high spending pattern was detected this month. "
                    "Continue recording expenses regularly to maintain accurate insights."
                )
            })

    return render_template(
        "index.html",
        expenses=expenses,
        total=total,
        categories=categories,
        amounts=amounts,
        monthly_total=monthly_total,
        average_expense=average_expense,
        transaction_count=transaction_count,
        monthly_transaction_count=monthly_transaction_count,
        highest_expense=highest_expense,
        top_category=top_category,
        recommendations=recommendations
    )

@app.route("/add", methods=["POST"])
def add_expense():

    name = request.form["name"]
    amount = request.form["amount"]
    category = request.form["category"]
    date = request.form["date"]


    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()


    cursor.execute(
        """
        INSERT INTO expenses 
        (name, amount, category, date)
        VALUES (?, ?, ?, ?)
        """,
        (name, amount, category, date)
    )


    conn.commit()
    conn.close()


    return redirect("/")

@app.route("/delete/<int:id>")
def delete_expense(id):

    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()

    cursor.execute(
        "DELETE FROM expenses WHERE id=?",
        (id,)
    )

    conn.commit()
    conn.close()

    return redirect("/")

@app.route("/export")
def export():

    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()


    cursor.execute("SELECT * FROM expenses")

    expenses = cursor.fetchall()


    conn.close()


    output = io.StringIO()

    writer = csv.writer(output)


    writer.writerow([
        "ID",
        "Name",
        "Amount",
        "Category",
        "Date"
    ])


    for expense in expenses:
        writer.writerow(expense)


    response = Response(
        output.getvalue(),
        mimetype="text/csv"
    )


    response.headers["Content-Disposition"] = "attachment; filename=expenses.csv"


    return response

@app.route("/export_pdf")
def export_pdf():

    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM expenses")

    expenses = cursor.fetchall()

    conn.close()


    buffer = io.BytesIO()


    pdf = SimpleDocTemplate(
        buffer,
        pagesize=letter
    )


    elements = []


    styles = getSampleStyleSheet()


    title = Paragraph(
        "SmartBudget<br/>Personal Expense Tracker and Budget Management System",
        styles["Title"]
    )


    elements.append(title)


    data = [
        [
            "ID",
            "Name",
            "Amount",
            "Category",
            "Date"
        ]
    ]


    for expense in expenses:
        data.append(expense)


    table = Table(data)


    table.setStyle(
        TableStyle([
            ('GRID',(0,0),(-1,-1),1,None)
        ])
    )


    elements.append(table)


    pdf.build(elements)


    buffer.seek(0)


    return Response(
        buffer,
        mimetype="application/pdf",
        headers={
            "Content-Disposition":
            "attachment; filename=SmartBudget_Report.pdf"
        }
    )

if __name__ == "__main__":
    create_table()
    update_database()
    app.run(debug=True)