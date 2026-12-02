"""Quickly inspect GT xlsx structure."""
import openpyxl

gt_dir = "/root/autodl-tmp/toMax_full/gt"
fname = f"{gt_dir}/toMax_gt_01Preference.xlsx"

wb = openpyxl.load_workbook(fname, read_only=True)
print(f"Sheets: {len(wb.sheetnames)}, first 5: {wb.sheetnames[:5]}")
print(f"Last 5: {wb.sheetnames[-5:]}")

ws = wb[wb.sheetnames[0]]
headers = [c.value for c in next(ws.iter_rows(min_row=1, max_row=1))]
print(f"Columns ({len(headers)}): {headers}")

# Check if Lab column exists
print(f"\nColumn index of 'L' if exists: {headers.index('L') if 'L' in headers else 'NOT FOUND'}")
print(f"Column index of 'a' if exists: {headers.index('a') if 'a' in headers else 'NOT FOUND'}")
print(f"Column index of 'b' if exists: {headers.index('b') if 'b' in headers else 'NOT FOUND'}")

print("\nSample rows (first 5):")
for i, row in enumerate(ws.iter_rows(min_row=2, max_row=7, values_only=True)):
    print(f"  Row {i+2}: {list(row)}")

# Check for Lab = (50, 0, 0) rows with empty preference_score
print("\n--- Checking Lab values ---")
wb2 = openpyxl.load_workbook(fname)  # read/write mode
for sn in wb2.sheetnames:
    ws2 = wb2[sn]
    lab50_count = 0
    for row in ws2.iter_rows(min_row=2, values_only=True):
        L_idx = headers.index("L") if "L" in headers else None
        a_idx = headers.index("a") if "a" in headers else None
        b_idx = headers.index("b") if "b" in headers else None
        pref_idx = headers.index("preference_score") if "preference_score" in headers else 0
        if L_idx is not None:
            L_val, a_val, b_val = row[L_idx], row[a_idx], row[b_idx]
            pref_val = row[pref_idx] if pref_idx < len(row) else None
            if L_val == 50 and a_val == 0 and b_val == 0:
                lab50_count += 1
                if lab50_count <= 3:
                    print(f"  [{sn}] Lab=(50,0,0), pref={pref_val}, full_row={list(row)[:6]}...")
    if lab50_count > 0:
        print(f"  [{sn}] Total Lab=(50,0,0) rows: {lab50_count}")
    break  # only first sheet for now

wb.close()
wb2.close()
print("\nDONE")
