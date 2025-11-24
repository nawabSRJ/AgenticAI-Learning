# Create an Excel file 'Sales_Report.xlsx' with 15 rows and columns: EmpID, Name, Dept, Target, Actual, and Score. Use a formula to calculate Score (Actual/Target). Bold the header row with a blue background. Apply green conditional formatting to any Score >= 1.0.

import pandas as pd
from openpyxl import Workbook

# Create an Excel file 'Sales_Report.xlsx' with 15 rows and columns: EmpID, Name, Dept, Target, Actual, and Score.
wb = Workbook()
ws = wb.active

# Add headers
headers = ['EmpID', 'Name', 'Dept', 'Target', 'Actual', 'Score']
for col_num, header in enumerate(headers):
    cell = ws.cell(row=1, column=col_num + 1)
    cell.value = header
    cell.font = Font(bold=True)

# Apply blue background to the header row
ws['A1'].fill = PatternFill(start_color='0099FF', end_color='0099FF', fill_type='solid')

# Calculate Score (Actual/Target) and apply green conditional formatting
for row_num in range(2, 16):
    ws.cell(row=row_num, column=7).value = round(ws.cell(row=row_num, column=4).value / ws.cell(row=row_num, column=3).value, 2)
    if ws.cell(row=row_num, column=7).value >= 1.0:
        ws.cell(row=row_num, column=7).fill = PatternFill(start_color='00FF00', end_color='00FF00', fill_type='solid')

# Save the Excel file
wb.save('Sales_Report.xlsx')