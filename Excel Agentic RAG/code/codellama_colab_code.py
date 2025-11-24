import openpyxl
import random
from openpyxl.chart import (
    BarChart,
    StockChart,
    Reference,
    Series,
)
from openpyxl.chart.axis import DateAxis, ChartLines
from openpyxl.chart.updown_bars import UpDownBars
import pandas as pd

# Create a new Excel file with 50 simulated product inventories
wb = openpyxl.Workbook()
ws = wb.active

# Define the columns for current stock, unit cost, average daily demand (ADD), and lead time
ws["A1"] = "Current Stock"
ws["B1"] = "Unit Cost"
ws["C1"] = "ADD"
ws["D1"] = "Lead Time"

# Populate the columns with dummy data
for i in range(50):
    ws[f"A{i+2}"] = round(random.uniform(10, 100), 2)
    ws[f"B{i+2}"] = round(random.uniform(10, 100), 2)
    ws[f"C{i+2}"] = round(random.uniform(10, 100), 2)
    ws[f"D{i+2}"] = round(random.uniform(1, 30), 2)

# Calculate safety stock for each row using the ADD and lead time
for i in range(50):
    ws[f"E{i+2}"] = round(ws[f"C{i+2}"].value * 1.5, 2)

# Calculate reorder point (ROP) for each row using the ADD, lead time, and safety stock
for i in range(50):
    ws[f"F{i+2}"] = round((ws[f"D{i+2}"].value * ws[f"C{i+2}"].value) + ws[f"E{i+2}"].value, 2)

# Calculate excess inventory value for each row using the ROP and current stock
for i in range(50):
    if ws[f"A{i+2}"].value >= ws[f"F{i+2}"].value:
        ws[f"G{i+2}"] = 0
    else:
        ws[f"G{i+2}"] = round(ws[f"F{i+2}"].value - ws[f"A{i+2}"].value, 2)

# Create a bar chart to visualize the inventory levels for each product
c1 = BarChart()
labels = Reference(ws, min_col=1, min_row=2, max_row=50)
data = Reference(ws, min_col=2, max_col=6, min_row=1, max_row=50)
c1.add_data(data, titles_from_data=True)
c1.set_categories(labels)
for s in c1.series:
    s.graphicalProperties.line.noFill = True
ws.add_chart(c1, "A50")

# Create a stock chart to visualize the safety stock and reorder point for each product
c2 = StockChart()
labels = Reference(ws, min_col=1, min_row=2, max_row=50)
data = Reference(ws, min_col=4, max_col=6, min_row=1, max_row=50)
c2.add_data(data, titles_from_data=True)
c2.set_categories(labels)
for s in c2.series:
    s.graphicalProperties.line.noFill = True
ws.add_chart(c2, "A100")

# Create a bar chart to visualize the excess inventory value for each product
c3 = BarChart()
labels = Reference(ws, min_col=1, min_row=2, max_row=50)
data = Reference(ws, min_col=7, max_col=8, min_row=1, max_row=50)
c3.add_data(data, titles_from_data=True)
c3.set_categories(labels)
for s in c3.series:
    s.graphicalProperties.line.noFill = True
ws.add_chart(c3, "A150")

# Save the Excel file
wb.save("Inventory_Forecasting_Analysis.xlsx")