"""Fix: add 'import os' to topiq_arch.py properly."""
fpath = "/root/autodl-tmp/iqa_pytorch_train/pyiqa/archs/topiq_arch.py"
with open(fpath) as f:
    content = f.read()

# Fix the broken import line from sed
if "import os\\nimport torch" in content:
    content = content.replace("import os\\nimport torch", "import os\nimport torch")
    with open(fpath, 'w') as f:
        f.write(content)
    print("Fixed broken import line")
elif "import os\nimport torch" in content:
    print("Already correct")
else:
    print("Adding import os")
    content = content.replace("import torch\n", "import os\nimport torch\n", 1)
    with open(fpath, 'w') as f:
        f.write(content)
    print("Added import os")

# Verify
with open(fpath) as f:
    for i, line in enumerate(f, 1):
        if i <= 15:
            print(f"  L{i}: {line.rstrip()}")
