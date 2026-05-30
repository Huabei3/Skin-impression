"""
验证数据文件完整性
"""
import os
import pandas as pd
from pathlib import Path
import sys

def verify_data_files():
    print("=" * 60)
    print("验证数据文件完整性")
    print("=" * 60)
    
    # 定义路径
    base_dir = Path(r"D:\work\secondYearMaster\thesis\reference\appeal\algorithms\preference_evaluate\deepskin\data\toMax")
    
    paths_to_check = {
        "人脸图片目录": base_dir / "rendered_face",
        "人脸UV目录": base_dir / "rendered_face_uv",
        "全局图片目录": base_dir / "rendered_2max",
        "GT Excel文件": base_dir / "gt" / "toMax_gt.xlsx"
    }
    
    all_ok = True
    
    for name, path in paths_to_check.items():
        print(f"\n检查: {name}")
        print(f"路径: {path}")
        
        if not path.exists():
            print(f"  [ERROR] 路径不存在")
            all_ok = False
            continue
            
        print(f"  [OK] 路径存在")
        
        if path.is_dir():
            # 统计文件
            jpg_files = list(path.rglob("*.jpg"))
            png_files = list(path.rglob("*.png"))
            print(f"    包含 {len(jpg_files)} 个jpg文件, {len(png_files)} 个png文件")
            
            if len(jpg_files) > 0:
                # 显示前5个文件作为示例
                print("    示例文件:")
                for i, file in enumerate(jpg_files[:5]):
                    print(f"      - {file.relative_to(path)}")
                if len(jpg_files) > 5:
                    print(f"      ... 以及 {len(jpg_files)-5} 个其他文件")
        else:
            # 文件
            size_mb = path.stat().st_size / (1024 * 1024)
            print(f"    文件大小: {size_mb:.2f} MB")
            
            if path.suffix == '.xlsx':
                try:
                    df = pd.read_excel(path, sheet_name=None)
                    print(f"    Excel包含 {len(df)} 个sheet")
                    
                    # 检查第一个sheet
                    first_sheet_name = list(df.keys())[0]
                    df_first = df[first_sheet_name]
                    print(f"    Sheet '{first_sheet_name}' 有 {len(df_first)} 行, {len(df_first.columns)} 列")
                    print(f"    列名: {list(df_first.columns)}")
                    
                    # 显示前几行
                    print("    前5行数据:")
                    print(df_first.head())
                    
                except Exception as e:
                    print(f"    [ERROR] 读取Excel失败: {e}")
                    all_ok = False
    
    print("\n" + "=" * 60)
    if all_ok:
        print("[OK] 所有数据文件验证通过！")
    else:
        print("[ERROR] 存在数据文件问题")
    print("=" * 60)
    
    return all_ok

def check_file_association():
    """检查文件对应关系"""
    print("\n" + "=" * 60)
    print("检查文件对应关系")
    print("=" * 60)
    
    base_dir = Path(r"D:\work\secondYearMaster\thesis\reference\appeal\algorithms\preference_evaluate\deepskin\data\toMax")
    
    # 获取人脸图片列表
    face_dir = base_dir / "rendered_face"
    face_files = list(face_dir.rglob("*.jpg"))
    
    if face_files:
        sample_file = face_files[0]
        print(f"示例人脸文件: {sample_file.name}")
        
        # 检查对应的UV文件
        uv_file = base_dir / "rendered_face_uv" / sample_file.name.replace('_face.jpg', '_face_uv.png')
        if uv_file.exists():
            print(f"  [OK] 对应的UV文件存在: {uv_file.name}")
        else:
            print(f"  [ERROR] 对应的UV文件不存在")
            
        # 检查对应的全局文件
        global_file = base_dir / "rendered_2max" / sample_file.name.replace('_face.jpg', '.jpg')
        if global_file.exists():
            print(f"  [OK] 对应的全局文件存在: {global_file.name}")
        else:
            print(f"  [ERROR] 对应的全局文件不存在")
    
    return True

if __name__ == "__main__":
    try:
        verify_ok = verify_data_files()
        if verify_ok:
            check_file_association()
    except Exception as e:
        print(f"验证过程中出现错误: {e}")
        import traceback
        traceback.print_exc()