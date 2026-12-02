"""
Comprehensive data integrity check v3.
Tasks:
  ③ GT xlsx completeness matrix → gt_completeness_{serial}.xlsx
  ④ Fix Lab=(50,0,0) → NaN for empty preference_score rows (in-place on GT xlsx)
  ⑤ Cross-reference check: rendered_2max ↔ rendered_face ↔ mask ↔ rendered_face_uv
     → crossref_{serial}.xlsx

Run on remote: python3 check_data_integrity_v3.py --serial v3 --base /root/autodl-tmp/toMax_full
"""

import argparse
import re
import os
import shutil
from pathlib import Path
from collections import defaultdict

import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter


# ─── constants ───
ATTR_SERIALS = [
    "01Preference", "02Attractiveness", "03Feminine", "04Cooperative",
    "05Youth", "06Healthy", "07Fidelity", "08Harmony", "09Fair", "10Ruddy",
]
EXPECTED_I_COUNT = 3321  # 21 groups × 33 images... wait, let's compute
# Actually: f01-f10 + m01-m10 = 20 subjects, each has i and r
# i folders: 20 subjects, each subject has varying number of scenes
# Let's compute from actual data

HEADER_FILL = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
HEADER_FONT = Font(color="FFFFFF", bold=True, size=10)
PASS_FILL = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
FAIL_FILL = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")
THIN_BORDER = Border(
    left=Side(style="thin"), right=Side(style="thin"),
    top=Side(style="thin"), bottom=Side(style="thin"),
)

# 40 subfolders: f01i f01r f02i f02r ... f10i f10r m01i m01r ... m10i m10r
GENDERS = ["f", "m"]
NUMS = ["01", "02", "03", "04", "05", "06", "07", "08", "09", "10"]
LOCS = ["i", "r"]

ALL_SUBFOLDERS = [f"{g}{n}{l}" for g in GENDERS for n in NUMS for l in LOCS]


def parse_scene_from_name(original_name: str):
    """Extract scene group from original_name like 'f04ih3k_01' → 'f04ih3k'"""
    m = re.match(r"(.+?)_\d{2}$", str(original_name))
    return m.group(1) if m else None


def safe_cell(row: tuple, idx: int):
    if idx < len(row):
        return row[idx]
    return None


# ═══════════════════════════════════════════════════════════════════════
# Task ④: Fix Lab=(50,0,0) → NaN for empty preference_score rows
# ═══════════════════════════════════════════════════════════════════════
def fix_gt_lab_values(gt_dir: Path, dry_run: bool = False):
    """For each GT xlsx, fix Lab=(50,0,0) → NaN when preference_score is empty."""
    fixed_count = 0
    backed_up = False

    for attr in ATTR_SERIALS:
        xlsx_path = gt_dir / f"toMax_gt_{attr}.xlsx"
        if not xlsx_path.exists():
            print(f"  [SKIP] {xlsx_path} not found")
            continue

        if not dry_run and not backed_up:
            backup_dir = gt_dir / "backup"
            backup_dir.mkdir(exist_ok=True)
            for attr2 in ATTR_SERIALS:
                src = gt_dir / f"toMax_gt_{attr2}.xlsx"
                if src.exists():
                    shutil.copy2(src, backup_dir / f"toMax_gt_{attr2}.xlsx")
            print(f"  Backed up all GT xlsx to {backup_dir}/")
            backed_up = True

        wb = openpyxl.load_workbook(xlsx_path)
        attr_fixed = 0

        for sn in wb.sheetnames:
            ws = wb[sn]
            # Find column indices
            headers = [c.value for c in next(ws.iter_rows(min_row=1, max_row=1))]
            try:
                pref_idx = headers.index("preference_score")
                L_idx = headers.index("L*")
                a_idx = headers.index("a*")
                b_idx = headers.index("b*")
            except ValueError as e:
                print(f"  [WARN] {attr}/{sn}: column not found: {e}")
                continue

            for row in ws.iter_rows(min_row=2):
                pref_cell = row[pref_idx] if pref_idx < len(row) else None
                L_cell = row[L_idx] if L_idx < len(row) else None
                a_cell = row[a_idx] if a_idx < len(row) else None
                b_cell = row[b_idx] if b_idx < len(row) else None

                if pref_cell is None or L_cell is None:
                    continue

                pref_val = pref_cell.value
                L_val = L_cell.value
                a_val = a_cell.value if a_cell else None
                b_val = b_cell.value if b_cell else None

                # Check: pref empty/null AND Lab == (50, 0, 0)
                if (pref_val is None or (isinstance(pref_val, str) and pref_val.strip() == "") or
                        (isinstance(pref_val, float) and str(pref_val) == "nan")):
                    if L_val == 50 and a_val == 0 and b_val == 0:
                        if not dry_run:
                            L_cell.value = None
                            a_cell.value = None
                            b_cell.value = None
                        attr_fixed += 1
                        if attr_fixed <= 5:
                            print(f"  [{attr}/{sn}] Row {row[0].row}: Lab=(50,0,0)→NaN, pref={pref_val}")

        if attr_fixed > 0:
            print(f"  [{attr}] Fixed {attr_fixed} rows")
            fixed_count += attr_fixed
            if not dry_run:
                wb.save(xlsx_path)
        wb.close()

    print(f"\nTask ④: Total fixed {fixed_count} rows (L*=50,a*=0,b*=0 with empty pref)")
    return fixed_count


# ═══════════════════════════════════════════════════════════════════════
# Task ③: GT completeness matrix
# ═══════════════════════════════════════════════════════════════════════
def build_gt_completeness_matrix(gt_dir: Path) -> dict:
    """
    Returns:
        { subfolder: { attr: { scene_group: True/False } } }
    """
    completeness = defaultdict(lambda: defaultdict(dict))

    for attr in ATTR_SERIALS:
        xlsx_path = gt_dir / f"toMax_gt_{attr}.xlsx"
        if not xlsx_path.exists():
            print(f"  [SKIP] {xlsx_path} not found")
            continue

        wb = openpyxl.load_workbook(xlsx_path, read_only=True)

        for sn in wb.sheetnames:
            ws = wb[sn]
            headers = [c.value for c in next(ws.iter_rows(min_row=1, max_row=1))]
            try:
                pref_idx = headers.index("preference_score")
                name_idx = headers.index("original_name")
            except ValueError:
                continue

            # Group rows by scene
            scene_rows = defaultdict(list)
            for row in ws.iter_rows(min_row=2, values_only=True):
                name = safe_cell(row, name_idx)
                scene = parse_scene_from_name(name)
                pref = safe_cell(row, pref_idx)
                if scene:
                    scene_rows[scene].append((name, pref))

            for scene, rows in scene_rows.items():
                all_ok = all(
                    r[1] is not None and
                    not (isinstance(r[1], str) and r[1].strip() == "") and
                    not (isinstance(r[1], float) and str(r[1]) == "nan")
                    for r in rows
                )
                completeness[sn][attr][scene] = all_ok

        wb.close()

    return completeness


# ═══════════════════════════════════════════════════════════════════════
# Task ⑤: Cross-reference check
# ═══════════════════════════════════════════════════════════════════════
def check_cross_reference(base_2max: Path, base_face: Path, base_mask: Path, base_uv: Path):
    """
    For each subfolder in rendered_2max:
      - Count jpg files, check expected count
      - Group images by scene, check size equality within group
      - For each image, check corresponding files in face/mask/uv

    Returns:
        {
            subfolder: {
                "type": "I"/"R",
                "actual_count": int,
                "expected_count": int,
                "count_ok": bool,
                "groups": {
                    scene: {
                        "count": int,
                        "size_equal": bool,
                        "dim_equal": bool,
                        "rendered2max": bool,
                        "rendered_face": bool,
                        "mask": bool,
                        "uv": bool,
                        "all_ok": bool,
                    }
                },
                "overall_ok": bool,
            }
        }
    """
    from PIL import Image

    results = {}

    for sf in sorted(ALL_SUBFOLDERS):
        sf_dir = base_2max / sf
        if not sf_dir.is_dir():
            print(f"  [SKIP] {sf_dir} not found")
            continue

        jpg_files = sorted(sf_dir.glob("*.jpg"))
        actual_count = len(jpg_files)

        loc_type = sf[-1].upper()  # I or R
        # Compute expected: 33 per scene group, count scene groups from GT
        expected_count = 33 * len(set(
            parse_scene_from_name(f.stem) for f in jpg_files
        ))
        # Actually let's just compute from actual data
        scene_groups_in_dir = defaultdict(list)
        for f in jpg_files:
            scene = parse_scene_from_name(f.stem)
            if scene:
                scene_groups_in_dir[scene].append(f)

        num_groups = len(scene_groups_in_dir)
        expected_count = num_groups * 33
        count_ok = (actual_count == expected_count)

        groups_result = {}
        all_groups_ok = True

        for scene, files in sorted(scene_groups_in_dir.items()):
            n_in_group = len(files)
            # Check if all 33 images present
            all_33_present = (n_in_group == 33)

            # Check image dimensions equal
            dims = set()
            sizes = set()
            for f in files:
                try:
                    img = Image.open(f)
                    dims.add(img.size)  # (w, h)
                    sizes.add(os.path.getsize(f))
                    img.close()
                except Exception:
                    pass
            dim_equal = (len(dims) == 1)
            size_equal = (len(sizes) == 1)

            # Cross-reference: check each of the 33 images
            face_ok = True
            mask_ok = True
            uv_ok = True

            for idx in range(1, 34):
                # scene already contains sf prefix (e.g. "f01ih3k" includes "f01i")
                stem = f"{scene}_{idx:02d}"  # "f01ih3k_01"

                # Face
                face_path = base_face / sf / f"{stem}_face.jpg"
                if not face_path.exists():
                    face_ok = False

                # Mask (case-insensitive): scene short = remove subfolder prefix
                # e.g. sf="f01i", scene="f01ih3k" → "h3k" → matches "H3K.JPG"
                scene_short = scene[len(sf):]  # "f01ih3k" - "f01i" = "h3k"
                mask_folder = base_mask / sf
                mask_found = False
                if mask_folder.is_dir():
                    scene_lower = scene_short.lower()
                    for f in mask_folder.iterdir():
                        if f.is_file() and f.stem.lower() == scene_lower:
                            mask_found = True
                            break
                if not mask_found:
                    mask_ok = False

                # UV
                uv_path = base_uv / sf / f"{stem}_face_uv.npy"
                if not uv_path.exists():
                    uv_ok = False

            group_all_ok = all_33_present and dim_equal and face_ok and mask_ok and uv_ok
            if not group_all_ok:
                all_groups_ok = False

            groups_result[scene] = {
                "count": n_in_group,
                "size_equal": size_equal,
                "dim_equal": dim_equal,
                "rendered2max": all_33_present,
                "rendered_face": face_ok,
                "mask": mask_ok,
                "uv": uv_ok,
                "all_ok": group_all_ok,
            }

        overall_ok = count_ok and all_groups_ok

        results[sf] = {
            "type": loc_type,
            "actual_count": actual_count,
            "expected_count": expected_count,
            "num_groups": num_groups,
            "count_ok": count_ok,
            "groups": groups_result,
            "overall_ok": overall_ok,
        }

        status = "PASS" if overall_ok else "FAIL"
        print(f"  [{sf}] {actual_count}/{expected_count} imgs, {num_groups} groups → {status}")

    return results


# ═══════════════════════════════════════════════════════════════════════
# Excel writers
# ═══════════════════════════════════════════════════════════════════════
def style_header_row(ws, row, ncols):
    for col in range(1, ncols + 1):
        cell = ws.cell(row=row, column=col)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = THIN_BORDER


def auto_width(ws, min_width=10, max_width=22):
    for col in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            if cell.value:
                max_len = max(max_len, len(str(cell.value)))
        ws.column_dimensions[col_letter].width = max(min_width, min(max_len + 2, max_width))


def write_gt_completeness_xlsx(completeness: dict, output_path: Path):
    """Write GT completeness matrix."""
    wb = openpyxl.Workbook()
    wb.remove(wb.active)

    # Summary sheet
    ws_sum = wb.create_sheet("Summary")
    sum_headers = ["Subfolder"] + [a.replace("0", "").replace("Preference", "Pref") for a in ATTR_SERIALS] + ["Overall"]
    for c, h in enumerate(sum_headers, 1):
        ws_sum.cell(row=1, column=c, value=h)
    style_header_row(ws_sum, 1, len(sum_headers))

    total_pass = 0
    total_fail = 0
    for ri, sf in enumerate(sorted(ALL_SUBFOLDERS), 2):
        ws_sum.cell(row=ri, column=1, value=sf)
        all_attr_ok = True
        for ci, attr in enumerate(ATTR_SERIALS, 2):
            scene_vals = completeness.get(sf, {}).get(attr, {})
            if not scene_vals:
                ws_sum.cell(row=ri, column=ci, value="N/A")
                all_attr_ok = False
            else:
                ok = all(scene_vals.values())
                cell = ws_sum.cell(row=ri, column=ci, value="TRUE" if ok else "FALSE")
                if ok:
                    cell.fill = PASS_FILL
                else:
                    cell.fill = FAIL_FILL
                    all_attr_ok = False
        overall_cell = ws_sum.cell(row=ri, column=len(sum_headers), value="PASS" if all_attr_ok else "FAIL")
        overall_cell.fill = PASS_FILL if all_attr_ok else FAIL_FILL
        overall_cell.font = Font(bold=True)
        if all_attr_ok:
            total_pass += 1
        else:
            total_fail += 1

    # Per-subfolder sheet
    for sf in sorted(ALL_SUBFOLDERS):
        ws = wb.create_sheet(sf)
        # Collect all scene groups across all attributes
        all_scenes = set()
        for attr in ATTR_SERIALS:
            all_scenes.update(completeness.get(sf, {}).get(attr, {}).keys())
        all_scenes = sorted(all_scenes)

        headers = ["Scene"] + ATTR_SERIALS + ["All_OK"]
        for c, h in enumerate(headers, 1):
            ws.cell(row=1, column=c, value=h)
        style_header_row(ws, 1, len(headers))

        for ri, scene in enumerate(all_scenes, 2):
            ws.cell(row=ri, column=1, value=scene)
            all_ok = True
            for ci, attr in enumerate(ATTR_SERIALS, 2):
                val = completeness.get(sf, {}).get(attr, {}).get(scene, None)
                if val is None:
                    ws.cell(row=ri, column=ci, value="N/A")
                    all_ok = False
                else:
                    cell = ws.cell(row=ri, column=ci, value="TRUE" if val else "FALSE")
                    if val:
                        cell.fill = PASS_FILL
                    else:
                        cell.fill = FAIL_FILL
                        all_ok = False
            overall_cell = ws.cell(row=ri, column=len(headers), value="TRUE" if all_ok else "FALSE")
            overall_cell.fill = PASS_FILL if all_ok else FAIL_FILL
            overall_cell.font = Font(bold=True)

        auto_width(ws)

    auto_width(ws_sum)
    wb.save(output_path)
    print(f"\nGT completeness saved to {output_path}")
    print(f"  Summary: {total_pass} PASS / {total_fail} FAIL / 40 subfolders")


def write_crossref_xlsx(crossref: dict, output_path: Path):
    """Write cross-reference check xlsx."""
    wb = openpyxl.Workbook()
    wb.remove(wb.active)

    # Summary sheet
    ws_sum = wb.create_sheet("Summary")
    sum_headers = [
        "Subfolder", "Type", "Actual", "Expected", "Count_OK",
        "Groups", "Groups_DimEqual", "Groups_AllOK",
        "Rendered2max", "RenderedFace", "Mask", "UV",
        "Overall",
    ]
    for c, h in enumerate(sum_headers, 1):
        ws_sum.cell(row=1, column=c, value=h)
    style_header_row(ws_sum, 1, len(sum_headers))

    total_pass = 0
    for ri, sf in enumerate(sorted(crossref.keys()), 2):
        r = crossref[sf]
        all_2max = all(g["rendered2max"] for g in r["groups"].values())
        all_face = all(g["rendered_face"] for g in r["groups"].values())
        all_mask = all(g["mask"] for g in r["groups"].values())
        all_uv = all(g["uv"] for g in r["groups"].values())
        groups_dim_ok = sum(1 for g in r["groups"].values() if g["dim_equal"])
        groups_all_ok = sum(1 for g in r["groups"].values() if g["all_ok"])
        overall = r["overall_ok"]

        vals = [
            sf, r["type"], r["actual_count"], r["expected_count"],
            "TRUE" if r["count_ok"] else "FALSE",
            r["num_groups"], f"{groups_dim_ok}/{r['num_groups']}",
            f"{groups_all_ok}/{r['num_groups']}",
            "TRUE" if all_2max else "FALSE",
            "TRUE" if all_face else "FALSE",
            "TRUE" if all_mask else "FALSE",
            "TRUE" if all_uv else "FALSE",
            "PASS" if overall else "FAIL",
        ]
        for c, v in enumerate(vals, 1):
            cell = ws_sum.cell(row=ri, column=c, value=v)
            if c == len(vals) and overall:
                cell.fill = PASS_FILL
            elif c == len(vals) and not overall:
                cell.fill = FAIL_FILL

        if overall:
            total_pass += 1

    # Per-subfolder sheets
    for sf in sorted(crossref.keys()):
        r = crossref[sf]
        ws = wb.create_sheet(sf)
        headers = ["Scene", "Count", "Dim_Equal", "Size_Equal",
                   "Rendered2max", "RenderedFace", "Mask", "UV", "All_OK"]
        for c, h in enumerate(headers, 1):
            ws.cell(row=1, column=c, value=h)
        style_header_row(ws, 1, len(headers))

        for ri, (scene, g) in enumerate(sorted(r["groups"].items()), 2):
            vals = [
                scene, g["count"],
                "TRUE" if g["dim_equal"] else "FALSE",
                "TRUE" if g["size_equal"] else "FALSE",
                "TRUE" if g["rendered2max"] else "FALSE",
                "TRUE" if g["rendered_face"] else "FALSE",
                "TRUE" if g["mask"] else "FALSE",
                "TRUE" if g["uv"] else "FALSE",
                "TRUE" if g["all_ok"] else "FALSE",
            ]
            for c, v in enumerate(vals, 1):
                cell = ws.cell(row=ri, column=c, value=v)
                if isinstance(v, str) and v == "TRUE":
                    cell.fill = PASS_FILL
                elif isinstance(v, str) and v == "FALSE":
                    cell.fill = FAIL_FILL

        auto_width(ws)

    auto_width(ws_sum)
    wb.save(output_path)
    print(f"\nCross-reference saved to {output_path}")
    print(f"  Summary: {total_pass} PASS / {len(crossref) - total_pass} FAIL / {len(crossref)} subfolders")


# ═══════════════════════════════════════════════════════════════════════
# Main
# ═══════════════════════════════════════════════════════════════════════
def main():
    parser = argparse.ArgumentParser(description="Data integrity check v3")
    parser.add_argument("--serial", default="v3", help="Version suffix for output files")
    parser.add_argument("--base", default="/root/autodl-tmp/toMax_full",
                        help="Base directory containing rendered_2max, rendered_face, mask, rendered_face_uv, gt")
    parser.add_argument("--output_dir", default=None,
                        help="Output directory (default: same as --base)")
    parser.add_argument("--skip-fix", action="store_true", help="Skip Task ④ (fix Lab values)")
    parser.add_argument("--skip-crossref", action="store_true", help="Skip Task ⑤ (cross-reference)")
    parser.add_argument("--dry-run", action="store_true", help="Task ④ dry-run only")
    args = parser.parse_args()

    base = Path(args.base)
    output_dir = Path(args.output_dir) if args.output_dir else base

    gt_dir = base / "gt"
    base_2max = base / "rendered_2max"
    base_face = base / "rendered_face"
    base_mask = base / "mask"
    base_uv = base / "rendered_face_uv"

    print(f"Base dir: {base}")
    print(f"Output dir: {output_dir}")
    print(f"Serial: {args.serial}")
    print()

    # ── Task ④: Fix Lab values ──
    if not args.skip_fix:
        print("=" * 60)
        print("Task ④: Fix Lab=(50,0,0) → NaN for empty preference_score")
        print("=" * 60)
        fix_gt_lab_values(gt_dir, dry_run=args.dry_run)
    else:
        print("[SKIP] Task ④")

    # ── Task ③: GT completeness ──
    print("\n" + "=" * 60)
    print("Task ③: GT completeness matrix")
    print("=" * 60)
    completeness = build_gt_completeness_matrix(gt_dir)

    # Stats
    total_cells = 0
    ok_cells = 0
    for sf in ALL_SUBFOLDERS:
        for attr in ATTR_SERIALS:
            scene_vals = completeness.get(sf, {}).get(attr, {})
            for scene, ok in scene_vals.items():
                total_cells += 1
                if ok:
                    ok_cells += 1
    print(f"  GT completeness: {ok_cells}/{total_cells} scene×attr cells OK "
          f"({100*ok_cells/max(total_cells,1):.1f}%)")

    gt_output = output_dir / f"gt_completeness_{args.serial}.xlsx"
    write_gt_completeness_xlsx(completeness, gt_output)

    # ── Task ⑤: Cross-reference ──
    if not args.skip_crossref:
        print("\n" + "=" * 60)
        print("Task ⑤: Cross-reference check")
        print("=" * 60)
        crossref = check_cross_reference(base_2max, base_face, base_mask, base_uv)
        xref_output = output_dir / f"crossref_{args.serial}.xlsx"
        write_crossref_xlsx(crossref, xref_output)
    else:
        print("[SKIP] Task ⑤")

    print("\n" + "=" * 60)
    print("ALL DONE!")
    print(f"  Outputs in {output_dir}/:")
    print(f"    gt_completeness_{args.serial}.xlsx")
    if not args.skip_crossref:
        print(f"    crossref_{args.serial}.xlsx")
    if not args.skip_fix:
        print(f"    gt/backup/  (original GT backup)")


if __name__ == "__main__":
    main()
