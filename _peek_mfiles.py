"""临时脚本：按行查看超长 MATLAB 文件，长行只显示前 260 字符。"""
import sys

def peek(path, max_chars=260):
    print(f"===== {path} =====")
    with open(path, 'r', encoding='utf-8', errors='replace') as f:
        for i, line in enumerate(f, 1):
            s = line.rstrip('\n')
            if len(s) > max_chars:
                print(f"{i:4d}[LONG {len(s)}]: {s[:max_chars]} ...")
            else:
                print(f"{i:4d}: {s}")

if __name__ == '__main__':
    for p in sys.argv[1:]:
        peek(p)
