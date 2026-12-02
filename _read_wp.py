# -*- coding: utf-8 -*-
import sys
sys.stdout.reconfigure(encoding='utf-8')
import docx

d = docx.Document(r"D:\work\secondYearMaster\apply\cold email\emailed\Guoping Qiu\RP\documents\FOSE_Application_BeijiaQin_AgenticISP_filled.docx")

# Project Plan 在 Table 3 的 Row 5
t3 = d.tables[3]
cell = t3.rows[5].cells[0]
print("===== Project Plan cell (Table3 Row5) =====")
print(cell.text)
