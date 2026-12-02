"""
生成 loss_mask_{RACE}.xlsx：检查每个 scene 在 10 个属性上的完整性。

判定规则：对于属性 {attr_serial}，场景 {scene}（如 f04ih3k）下所有变体
（f04ih3k_01 ~ f04ih3k_N）在 gt/toMax_gt_{attr_serial}.xlsx 对应 sheet 中
preference_score 列均非 NaN → TRUE，否则 FALSE。

格式参考: thesis/Quality_guided_STE/data_check/data_integrity_CA.xlsx
列: folder, subject, scene, {attr}_valid ×10, valid_attrs

用法:
  python predict_p/scripts/gen_loss_mask_report.py --race SA --data-root I:/skin_data_2max
  python predict_p/scripts/gen_loss_mask_report.py --race CA --data-root /root/autodl-tmp
"""
import argparse
from pathlib import Path
import pandas as pd
import numpy as np
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

ALL_ATTRS = [
    "01Preference", "02Attractiveness", "03Feminine",
    "04Cooperative", "05Youth", "06Healthy",
    "07Fidelity", "08Harmony", "09Fair", "10Ruddy",
]

RACE_MODELS = {
    "CA": ["01", "02", "03"],
    "AS": ["04", "05", "06"],
    "SA": ["07", "08"],
    "AF": ["09", "10"],
}


def extract_scene_prefix(original_name: str) -> str:
    """f01ih3k_01 → f01ih3k"""
    parts = str(original_name).rsplit("_", 1)
    return parts[0] if len(parts) == 2 and parts[1].isdigit() else str(original_name)


def main():
    parser = argparse.ArgumentParser(
        description="生成 loss_mask_{RACE}.xlsx：检查每个 scene 的 10 属性完整性"
    )
    parser.add_argument("--race", required=True, choices=["CA", "AS", "SA", "AF"],
                        help="人种 (CA/AS/SA/AF)")
    parser.add_argument("--data-root", required=True,
                        help="数据根目录 (含 rendered_2max/ 和 gt/)")
    parser.add_argument("--output-dir", default=None,
                        help="输出目录 (默认: predict_p/output/data_check/)")
    args = parser.parse_args()

    race = args.race
    data_root = Path(args.data_root)
    gt_dir = data_root / "gt"

    # 确定输出目录
    if args.output_dir:
        output_dir = Path(args.output_dir)
    else:
        output_dir = Path(__file__).resolve().parents[1] / "output" / "data_check"
    output_dir.mkdir(parents=True, exist_ok=True)

    if not gt_dir.exists():
        raise FileNotFoundError(f"GT directory not found: {gt_dir}")

    model_ids = RACE_MODELS[race]
    genders = ["f", "m"]
    ior = ["i", "r"]

    # 1) 收集所有 scene_person 和 scene 组合
    rows = []
    for g in genders:
        for mid in model_ids:
            for io in ior:
                sp = f"{g}{mid}{io}"
                attr0_path = gt_dir / "toMax_gt_01Preference.xlsx"
                if not attr0_path.exists():
                    print(f"WARNING: {attr0_path} not found, skipping {sp}")
                    continue
                try:
                    df0 = pd.read_excel(attr0_path, sheet_name=sp)
                except Exception as e:
                    print(f"WARNING: Cannot read sheet {sp} from {attr0_path.name}: {e}")
                    continue
                scenes_seen = set()
                for _, row in df0.iterrows():
                    oname = str(row.iloc[0])
                    scene = extract_scene_prefix(oname)
                    if scene not in scenes_seen:
                        scenes_seen.add(scene)
                        rows.append({
                            "folder": sp,
                            "subject": f"{g}{mid}",
                            "scene": scene,
                        })

    if not rows:
        print(f"No scenes found for race={race}. Check data-root path.")
        return

    print(f"Found {len(rows)} unique scenes for race={race}")

    # 2) 对每个 scene 检查 10 个属性的完整性
    for r in rows:
        sp = r["folder"]
        scene = r["scene"]
        for attr in ALL_ATTRS:
            xlsx_path = gt_dir / f"toMax_gt_{attr}.xlsx"
            col_name = f"{attr}_valid"
            if not xlsx_path.exists():
                r[col_name] = False
                continue
            try:
                df = pd.read_excel(xlsx_path, sheet_name=sp)
            except Exception:
                r[col_name] = False
                continue
            # 筛选该 scene 的所有变体
            mask = df.iloc[:, 0].astype(str).str.startswith(scene + "_")
            scene_df = df[mask]
            if len(scene_df) == 0:
                r[col_name] = False
            else:
                scores = pd.to_numeric(scene_df.iloc[:, 1], errors="coerce")
                r[col_name] = scores.notna().all()
        r["valid_attrs"] = sum(1 for attr in ALL_ATTRS if r[f"{attr}_valid"])

    # 3) 构建 DataFrame
    df_out = pd.DataFrame(rows)
    cols = ["folder", "subject", "scene"] + [f"{a}_valid" for a in ALL_ATTRS] + ["valid_attrs"]
    df_out = df_out[cols]

    # 4) 写入 xlsx（带颜色格式）
    out_path = output_dir / f"loss_mask_{race}.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = f"loss_mask_{race}"

    # 样式
    header_font = Font(bold=True, color="FFFFFF", size=10)
    header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
    header_align = Alignment(horizontal="center", vertical="center")
    true_fill = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")   # 绿
    false_fill = PatternFill(start_color="F4B4C2", end_color="F4B4C2", fill_type="solid")  # 红
    center_align = Alignment(horizontal="center", vertical="center")
    thin_border = Border(
        left=Side(style="thin"), right=Side(style="thin"),
        top=Side(style="thin"), bottom=Side(style="thin"),
    )

    # 表头
    for ci, col_name in enumerate(cols, 1):
        cell = ws.cell(row=1, column=ci, value=col_name)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_align
        cell.border = thin_border

    # 数据行
    for ri, (_, row) in enumerate(df_out.iterrows(), 2):
        for ci, col_name in enumerate(cols, 1):
            val = row[col_name]
            if isinstance(val, (bool, np.bool_)):
                val = bool(val)
            cell = ws.cell(row=ri, column=ci, value=val)
            cell.border = thin_border
            cell.alignment = center_align
            if col_name.endswith("_valid") and isinstance(val, bool):
                cell.fill = true_fill if val else false_fill

    # 列宽
    for ci, col_name in enumerate(cols, 1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(ci)].width = max(14, len(col_name) + 4)

    # 冻结首行
    ws.freeze_panes = "A2"

    # 添加统计 sheet
    ws2 = wb.create_sheet("Statistics")
    ws2.cell(row=1, column=1, value="Attribute").font = Font(bold=True)
    ws2.cell(row=1, column=2, value="Valid Count").font = Font(bold=True)
    ws2.cell(row=1, column=3, value="Total").font = Font(bold=True)
    ws2.cell(row=1, column=4, value="Ratio").font = Font(bold=True)
    for ai, attr in enumerate(ALL_ATTRS, 2):
        n_true = df_out[f"{attr}_valid"].sum()
        ws2.cell(row=ai, column=1, value=attr)
        ws2.cell(row=ai, column=2, value=n_true)
        ws2.cell(row=ai, column=3, value=len(df_out))
        ws2.cell(row=ai, column=4, value=f"{n_true / len(df_out) * 100:.1f}%")
    ws2.column_dimensions["A"].width = 22
    ws2.column_dimensions["B"].width = 14
    ws2.column_dimensions["C"].width = 10
    ws2.column_dimensions["D"].width = 10

    wb.save(out_path)
    print(f"\nSaved: {out_path}")
    print(f"  Total scenes: {len(df_out)}")
    print(f"  Scenes with all 10 attrs valid: {(df_out['valid_attrs'] == 10).sum()}")
    for attr in ALL_ATTRS:
        n_true = df_out[f"{attr}_valid"].sum()
        print(f"  {attr}: {n_true}/{len(df_out)} valid ({n_true / len(df_out) * 100:.1f}%)")


if __name__ == "__main__":
    main()
