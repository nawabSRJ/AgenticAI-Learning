# Generated code for: Create an Excel mark sheet for 5 subjects that uses formulas to calculate the total and percentage

import pandas as pd
from openpyxl import Workbook, load_workbook

# Create an Excel mark sheet for 5 subjects using formulas to calculate total and percentage
wb = Workbook()
ws = wb.active

# Set date using a Python datetime
ws['A1'] = datetime.datetime(2023, 4, 1)
ws['A1'].number_format = 'yyyy-mm-dd h:mm:ss'

# Insert formulas (strings) for total and percentage
ws["B1"].value = "=SUM(A1:A5)"  # sum of column A
ws["B2"].value = "=AVERAGE(A1:A5)"  # average of column A
ws["B3"].value = '=IF(B1>100,"Total>100","Total<=100")'  # conditional based on sum

# Save the Excel mark sheet
wb.save("mark_sheet.xlsx")