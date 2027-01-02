"""Export the actual 11-D stat-stream inputs. No model, optimizer or training."""
import argparse
import csv
from pathlib import Path
import tempfile
from concurrent.futures import ProcessPoolExecutor

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from predict_p.train import main as train_config
from predict_p.data.dataset import create_data_loaders
from predict_p.models import stat_stream as stats


def collect(job):
    race, root, gt, scratch = job
    cfg = train_config([
        "--formal", "--model-variant", "v3", "--multi-head-loss-mask",
        "--race", race, "--split-mode", "legacy", "--exp-name", "ICME_ablation_stat_stream_v3",
        "--rgb-backbone", "simple_cnn", "--global-backbone", "simple_cnn", "--ablation-stat-stream",
        "--seed", "666", "--batch-size", "16", "--num-workers", "4",
        "--data-root", root, "--output-root", scratch, "--gt-excel", gt,
    ], config_only=True)
    results = []
    for split, loader in zip(("train", "val", "test"), create_data_loaders(cfg)):
        for item in loader.dataset.data_items:
            name = item["original_name"]
            vec = item["stat_features"].tolist()
            group, point = name.rsplit("_", 1)
            model, kind, scene = group[:3], group[3], group[4:]
            if kind == "i":
                cct, illum = stats._LAB_CCT[scene], stats._LAB_ILLUM[scene[0]]
                category, origin = "棚拍", "_LAB_CCT / _LAB_ILLUM"
            else:
                category = {1:"室内", 2:"室外", 3:"逆光并入室外", 4:"夜景"}[stats._REAL_SCENE_CATEGORY[scene]]
                cct, illum, origin = 5500, 500, "实景固定默认值"
            if (len(vec) != 11 or sum(vec[:4]) != 1 or sum(vec[6:10]) != 1
                    or vec[6+["CA","AS","SA","AF"].index(race)] != 1
                    or abs(vec[4]-(cct-3000)/5000) > 1e-6 or abs(vec[5]-(illum-100)/900) > 1e-6
                    or vec[10] != int(model[0]=="m")):
                raise ValueError(name)
            results.append([name, race, split, model, kind, scene, point, category, origin,
                            cct, illum, *vec, str(Path(item["face_rgb_path"]).resolve()),
                            str(Path(item["global_rgb_path"]).resolve()), cfg["GT_EXCEL_PATH"],
                            cfg["CODE_SHA"]])
    return results


def sheet(wb, name, headers, sizes):
    ws = wb.create_sheet(name)
    ws.freeze_panes = "B2"
    for j, width in enumerate(sizes, 1):
        ws.column_dimensions[get_column_letter(j)].width = width
    row = []
    for text in headers:
        cell = WriteOnlyCell(ws, value=text)
        cell.font = Font(name="Microsoft YaHei", color="FFFFFF", bold=True)
        cell.fill = PatternFill("solid", fgColor="15596C")
        row.append(cell)
    ws.append(row)
    return ws


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", required=True)
    parser.add_argument("--gt-excel", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--jobs", type=int, choices=[1,2,3,4], default=1)
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError(args.out)
    wb = Workbook(write_only=True)
    info = sheet(wb, "字段来源", ["字段或维度", "训练时的实际来源和规则"], [25, 128])
    for row in [
        ("范围", "当前分族群 legacy 划分的 Stat Stream。逐条读取数据集 stat_features，不代表未来的混合划分。"),
        ("代码", "predict_p/data/dataset.py 调用 predict_p/models/stat_stream.py 的 extract_metadata(original_name)"),
        ("01–04 场景", "棚拍为首位。实景由 _REAL_SCENE_CATEGORY 查表，逆光并入室外。"),
        ("05 色温", "棚拍查 _LAB_CCT，D65 编码为 6500。实景固定 5500。归一化 (值 − 3000) / 5000。"),
        ("06 亮度条件", "棚拍按 h/m/l 取 1000、500、100。实景固定 500。归一化 (值 − 100) / 900。无逐图实测 lux 依据。"),
        ("07–10 族群", "按模特编号查 _MODEL_ETHNICITY，01–03 CA，04–06 AS，07–08 SA，09–10 AF。"),
        ("11 性别", "按图名第一个字符编码，f 为 0，m 为 1。"),
        ("独立对照", "末尾对照列来自 _local/phase1/scenes.csv，按去掉点号的场景键连接，未输入当前 11 维。"),
        ("注意", "数据加载器在划分前生成统计向量。审计逐行读取划分后的 data_items，不执行图像增强或训练。"),
    ]:
        info.append(row)
    reference = Path(__file__).resolve().parents[2]/"_local/phase1/scenes.csv"
    with reference.open(encoding="utf-8-sig") as f:
        scenes = {r["group"]:r for r in csv.DictReader(f)}
    headers = ["图片名","族群","划分","模特","i/r","场景","点号","场景映射","连续量来源","色温编码","亮度编码",
               "01棚拍","02室内","03室外","04夜景","05色温","06亮度","07CA","08AS","09SA","10AF","11性别",
               "人脸路径","全局图路径","GT 主表","代码摘要","对照场景键","对照CCT","对照X","对照Y","对照Z","对照D"]
    ws = sheet(wb, "逐图11维", headers, [21,10,11,10,8,10,9,19,30,13,13]+[13]*11+[70,70,60,68,18]+[19]*5)
    seen = set()
    with tempfile.TemporaryDirectory() as scratch, ProcessPoolExecutor(args.jobs) as pool:
        jobs = [(race,args.data_root,args.gt_excel,scratch) for race in ("CA","AS","SA","AF")]
        for batch in pool.map(collect, jobs):
            for row in batch:
                key = row[0].rsplit("_",1)[0]
                if row[0] in seen:
                    raise ValueError(row[0])
                seen.add(row[0])
                ws.append(row+[key]+[float(scenes[key][f]) for f in ("CCT","X","Y","Z","D")])
    if len(seen) != 23100:
        raise ValueError(f"Unexpected image coverage: {len(seen)}")
    ws.auto_filter.ref = f"A1:AF{len(seen)+1}"
    args.out.parent.mkdir(exist_ok=True, parents=True)
    wb.save(args.out)
    print("Verified unique rows:", len(seen))


if __name__ == "__main__":
    main()
