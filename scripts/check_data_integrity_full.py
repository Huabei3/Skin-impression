#!/usr/bin/env python3
"""
数据完整性检查脚本 — 检查 rendered_2max / rendered_face / mask / rendered_face_uv 四路数据
输出: check_data_integrity_{attribute_serial}.xlsx

用法:
  python check_data_integrity_full.py --serial v1

检查项:
  ① rendered_2max/{model}{i/r}/ 下 i 文件夹=3321 张, r 文件夹=3314 张
  ② 每个 scene group (如 m08imd65_01~33) 内图片大小相等
  ③ 每张 rendered_2max jpg 都有对应的 rendered_face jpg / mask JPG / rendered_face_uv npy
"""

import os
import sys
import re
import argparse
from pathlib import Path
from collections import defaultdict
from PIL import Image

# ── try openpyxl ──
try:
    from openpyxl import Workbook
    from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
except ImportError:
    print("ERROR: openpyxl not installed. Run: pip install openpyxl Pillow")
    sys.exit(1)

# ── styling ──
GREEN_FILL = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
RED_FILL = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")
YELLOW_FILL = PatternFill(start_color="FFEB9C", end_color="FFEB9C", fill_type="solid")
HEADER_FILL = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
HEADER_FONT = Font(bold=True, color="FFFFFF", size=11)
THIN_BORDER = Border(
    left=Side(style="thin"), right=Side(style="thin"),
    top=Side(style="thin"), bottom=Side(style="thin"),
)

# ── expected counts ──
COUNT_I = 3321  # lab (i) folders
COUNT_R = 3314  # real (r) folders

# ── 40 subfolders: {f/m}01-10{i/r} ──
SUB_FOLDERS = []
for _model in ("f", "m"):
    for _num in range(1, 11):
        for _loc in ("i", "r"):
            SUB_FOLDERS.append(f"{_model}{_num:02d}{_loc}")

# Regex to parse filename like "m08imd65_01.jpg"
FILE_RE = re.compile(r"^([fm]\d{2}[ir])(.+)_(\d{2})\.jpg$", re.IGNORECASE)


def parse_filename(fname: str):
    """Parse fname like 'm08imd65_01.jpg' -> (subfolder='m08i', scene_group='md65', idx='01')"""
    m = FILE_RE.match(fname)
    if not m:
        return None
    subfolder = m.group(1)          # e.g. m08i
    # scene_group = everything after model prefix, before _XX
    # file = m08i + md65 + _01.jpg, so remainder = md65
    scene_group = m.group(2)        # e.g. md65
    idx = m.group(3)                # e.g. 01
    return subfolder, scene_group, idx


def get_group_size_equal(folder: Path, group_files: list):
    """Check if all files in a group have equal file size and image dimensions.
    Returns (size_ok, dims_ok, example_size, example_dims)
    """
    if len(group_files) <= 1:
        return True, True, None, None

    sizes = []
    dims = set()
    for fp in group_files:
        try:
            sizes.append(fp.stat().st_size)
            with Image.open(fp) as img:
                dims.add(img.size)
        except Exception:
            return False, False, None, None

    size_ok = len(set(sizes)) == 1
    dims_ok = len(dims) == 1
    return size_ok, dims_ok, sizes[0] if size_ok else None, list(dims)[0] if dims_ok else None


def mask_exists(mask_dir: Path, subfolder: str, scene_group: str):
    """Check if mask/{subfolder}/{scene_group}.JPG exists (case-insensitive on filename)"""
    mask_folder = mask_dir / subfolder
    if not mask_folder.is_dir():
        return False, None
    scene_lower = scene_group.lower()
    for f in mask_folder.iterdir():
        if f.is_file() and f.stem.lower() == scene_lower:
            return True, f.name
    return False, None


def check_all(args):
    base_2max = Path(args.base_2max)
    base_face = Path(args.base_face)
    base_mask = Path(args.base_mask)
    base_uv = Path(args.base_uv)
    output_path = Path(args.output)

    print(f"{'='*70}")
    print(f"Data Integrity Check")
    print(f"  rendered_2max    : {base_2max}")
    print(f"  rendered_face    : {base_face}")
    print(f"  mask             : {base_mask}")
    print(f"  rendered_face_uv : {base_uv}")
    print(f"  Output           : {output_path}")
    print(f"{'='*70}")

    wb = Workbook()
    # Remove default sheet
    wb.remove(wb.active)

    # Summary sheet
    ws_summary = wb.create_sheet("Summary")
    summary_headers = [
        "Subfolder", "Type(i/r)", "Expected_Count", "Actual_Count", "Count_OK",
        "Total_Groups", "Groups_DimEqual", "Groups_ByteSizeEqual",
        "Rendered2max_All", "RenderedFace_All", "Mask_All", "UV_All",
        "Overall",
    ]
    for c, h in enumerate(summary_headers, 1):
        cell = ws_summary.cell(row=1, column=c, value=h)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.border = THIN_BORDER
        cell.alignment = Alignment(horizontal="center")

    summary_row = 2

    for sf in SUB_FOLDERS:
        print(f"\n{'─'*50}")
        print(f"Checking: {sf}  ...")

        # Determine expected count
        loc_type = sf[-1]  # 'i' or 'r'
        expected_count = COUNT_I if loc_type == "i" else COUNT_R

        # ── rendered_2max ──
        folder_2max = base_2max / sf
        if not folder_2max.is_dir():
            print(f"  [WARN] rendered_2max/{sf} does NOT exist!")
            # Write a single-row sheet saying folder missing
            ws = wb.create_sheet(sf)
            ws.cell(row=1, column=1, value=f"ERROR: Folder {folder_2max} not found!")
            ws.cell(row=1, column=1).fill = RED_FILL
            continue

        jpg_files = sorted([f for f in folder_2max.iterdir() if f.suffix.lower() == ".jpg"])
        actual_count = len(jpg_files)
        count_ok = (actual_count == expected_count)
        print(f"  rendered_2max: {actual_count}/{expected_count} files  {'✓' if count_ok else '✗'}")

        if actual_count == 0:
            ws = wb.create_sheet(sf)
            ws.cell(row=1, column=1, value=f"ERROR: No jpg files in {folder_2max}")
            ws.cell(row=1, column=1).fill = RED_FILL
            continue

        # Group files by scene_group
        groups = defaultdict(list)
        unparsed = []
        for fp in jpg_files:
            parsed = parse_filename(fp.name)
            if parsed is None:
                unparsed.append(fp.name)
                continue
            sfo, scene_group, idx = parsed
            if sfo != sf:
                unparsed.append(fp.name)
                continue
            groups[scene_group].append((scene_group, idx, fp))

        if unparsed:
            print(f"  [WARN] {len(unparsed)} files could not be parsed: {unparsed[:5]}...")

        total_groups = len(groups)
        groups_size_ok = 0
        groups_dim_ok = 0
        groups_both_ok = 0
        groups_with_issues = []

        # ── Check each group size equality ──
        for scene_group, file_list in sorted(groups.items()):
            fps = [item[2] for item in file_list]
            size_ok, dims_ok, _, _ = get_group_size_equal(folder_2max, fps)
            if size_ok:
                groups_size_ok += 1
            if dims_ok:
                groups_dim_ok += 1
            if size_ok and dims_ok:
                groups_both_ok += 1
            else:
                groups_with_issues.append(scene_group)

        if groups_with_issues and len(groups_with_issues) <= 10:
            print(f"  Size/dim mismatch groups: {groups_with_issues}")
        elif groups_with_issues:
            print(f"  Size/dim mismatch groups: {len(groups_with_issues)} groups (e.g. {groups_with_issues[:5]}...)")

        print(f"  Groups: {total_groups} total, {groups_size_ok} size-OK, {groups_dim_ok} dim-OK")

        # ── Per-image cross-check ──
        ws = wb.create_sheet(sf)
        headers = ["Scene_Full", "Scene_Group", "Index", "Rendered2max", "RenderedFace", "RenderedFaceUV", "Mask", "Mask_File", "All_OK"]
        for c, h in enumerate(headers, 1):
            cell = ws.cell(row=1, column=c, value=h)
            cell.fill = HEADER_FILL
            cell.font = HEADER_FONT
            cell.border = THIN_BORDER
            cell.alignment = Alignment(horizontal="center")

        row = 2
        all_2max_ok = True
        all_face_ok = True
        all_mask_ok = True
        all_uv_ok = True
        all_all_ok = True

        for scene_group, file_list in sorted(groups.items()):
            for (sg, idx, fp_2max) in sorted(file_list, key=lambda x: x[1]):
                # Full scene name: subfolder + scene_group + _idx
                scene_full = f"{sf}{sg}_{idx}"
                scene_full_no_ext = f"{sf}{sg}_{idx}"  # without .jpg

                # rendered_2max check
                exists_2max = fp_2max.exists()

                # rendered_face check: {sf}/{sf}{sg}_{idx}_face.jpg
                fp_face = base_face / sf / f"{sf}{sg}_{idx}_face.jpg"
                exists_face = fp_face.exists()

                # mask check: {sf}/{sg}.JPG (case-insensitive)
                mask_ok, mask_fname = mask_exists(base_mask, sf, sg)
                exists_mask = mask_ok

                # rendered_face_uv check: {sf}/{sf}{sg}_{idx}_face_uv.npy
                fp_uv = base_uv / sf / f"{sf}{sg}_{idx}_face_uv.npy"
                exists_uv = fp_uv.exists()

                all_ok = all([exists_2max, exists_face, exists_mask, exists_uv])

                if not exists_2max:
                    all_2max_ok = False
                if not exists_face:
                    all_face_ok = False
                if not exists_mask:
                    all_mask_ok = False
                if not exists_uv:
                    all_uv_ok = False
                if not all_ok:
                    all_all_ok = False

                values = [
                    scene_full, sg, idx,
                    "TRUE" if exists_2max else "FALSE",
                    "TRUE" if exists_face else "FALSE",
                    "TRUE" if exists_uv else "FALSE",
                    "TRUE" if exists_mask else "FALSE",
                    mask_fname if mask_fname else "N/A",
                    "TRUE" if all_ok else "FALSE",
                ]
                for c, v in enumerate(values, 1):
                    cell = ws.cell(row=row, column=c, value=v)
                    cell.border = THIN_BORDER
                    cell.alignment = Alignment(horizontal="center")
                    # Color code TRUE/FALSE
                    if v == "TRUE":
                        cell.fill = GREEN_FILL
                    elif v == "FALSE":
                        cell.fill = RED_FILL

                row += 1

        # ── Auto column widths ──
        for col_idx in range(1, len(headers) + 1):
            max_len = len(headers[col_idx - 1])
            for r in range(2, row):
                val = str(ws.cell(row=r, column=col_idx).value or "")
                max_len = max(max_len, len(val))
            ws.column_dimensions[get_column_letter(col_idx)].width = min(max_len + 3, 30)

        # Freeze top row
        ws.freeze_panes = "A2"

        # Overall status: count OK + all groups dim-equal + all cross-refs OK
        overall = count_ok and (groups_dim_ok == total_groups) and all_all_ok
        status_str = "PASS" if overall else "FAIL"

        # ── Write summary row ──
        summary_values = [
            sf, loc_type.upper(), expected_count, actual_count, "TRUE" if count_ok else "FALSE",
            total_groups, groups_dim_ok, groups_size_ok,
            "TRUE" if all_2max_ok else "FALSE",
            "TRUE" if all_face_ok else "FALSE",
            "TRUE" if all_mask_ok else "FALSE",
            "TRUE" if all_uv_ok else "FALSE",
            status_str,
        ]
        for c, v in enumerate(summary_values, 1):
            cell = ws_summary.cell(row=summary_row, column=c, value=v)
            cell.border = THIN_BORDER
            cell.alignment = Alignment(horizontal="center")
            if v == "TRUE" or v == "PASS":
                cell.fill = GREEN_FILL
            elif v == "FALSE" or v == "FAIL":
                cell.fill = RED_FILL
        summary_row += 1

        print(f"  rendered_face  all-OK: {all_face_ok}")
        print(f"  mask           all-OK: {all_mask_ok}")
        print(f"  rendered_uv    all-OK: {all_uv_ok}")
        print(f"  OVERALL: {status_str}")

    # ── Summary column widths & freeze ──
    for col_idx in range(1, len(summary_headers) + 1):
        max_len = len(summary_headers[col_idx - 1])
        for r in range(2, summary_row):
            val = str(ws_summary.cell(row=r, column=col_idx).value or "")
            max_len = max(max_len, len(val))
        ws_summary.column_dimensions[get_column_letter(col_idx)].width = min(max_len + 3, 22)
    ws_summary.freeze_panes = "A2"

    # ── Save ──
    wb.save(output_path)
    print(f"\n{'='*70}")
    print(f"DONE! Output saved to: {output_path}")
    print(f"  Sheets: Summary + {len(SUB_FOLDERS)} subfolder sheets")
    print(f"  Open with Excel to inspect colored cells (green=OK, red=FAIL)")
    print(f"{'='*70}")


def main():
    parser = argparse.ArgumentParser(description="Data Integrity Check for DeepSkin")
    parser.add_argument("--serial", type=str, default="v1",
                        help="Attribute serial for output filename (default: v1)")
    parser.add_argument("--base_2max", type=str,
                        default="/root/autodl-tmp/toMax_full/rendered_2max",
                        help="Base path for rendered_2max")
    parser.add_argument("--base_face", type=str,
                        default="/root/autodl-tmp/toMax_full/rendered_face",
                        help="Base path for rendered_face")
    parser.add_argument("--base_mask", type=str,
                        default="/root/autodl-tmp/toMax_full/mask",
                        help="Base path for mask")
    parser.add_argument("--base_uv", type=str,
                        default="/root/autodl-tmp/toMax_full/rendered_face_uv",
                        help="Base path for rendered_face_uv")
    parser.add_argument("--output_dir", type=str, default=".",
                        help="Output directory for the xlsx file")

    args = parser.parse_args()
    args.output = os.path.join(args.output_dir, f"check_data_integrity_{args.serial}.xlsx")
    check_all(args)


if __name__ == "__main__":
    main()
