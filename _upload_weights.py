"""Upload pretrained ViT/Swin/CLIP weights to cloud instances."""
import paramiko, os

instances = [
    ("49348", "connect.westd.seetacloud.com", "0/SjlnZGb4e4", "inst2"),
    ("46743", "connect.weste.seetacloud.com", "tXxunCee0REF", "inst3"),
    ("50018", "connect.westd.seetacloud.com", "NgybMayVzjPg", "inst4"),
    ("47163", "connect.westd.seetacloud.com", "NitFu0JHRtAK", "inst5"),
]

# Windows paths → Linux paths (huggingface cache)
hub_root = os.path.expanduser("~/.cache/huggingface/hub")
files = [
    (os.path.join(hub_root, "models--timm--vit_base_patch16_224.augreg2_in21k_ft_in1k/snapshots/063c6c38a5d8510b2e57df480445e94b231dad2c/model.safetensors"),
     "models--timm--vit_base_patch16_224.augreg2_in21k_ft_in1k/snapshots/063c6c38a5d8510b2e57df480445e94b231dad2c/model.safetensors",
     "ViT-B/16, 346MB"),
    (os.path.join(hub_root, "models--timm--swin_tiny_patch4_window7_224.ms_in1k/snapshots/4cc3a7275b50b53a7bec45f32c236ebe64227cff/model.safetensors"),
     "models--timm--swin_tiny_patch4_window7_224.ms_in1k/snapshots/4cc3a7275b50b53a7bec45f32c236ebe64227cff/model.safetensors",
     "Swin-T, 114MB"),
    (os.path.join(hub_root, "models--timm--vit_base_patch32_clip_224.openai/snapshots/a6f597a30f7b82c51704746581f9a4e41421e878/open_clip_model.safetensors"),
     "models--timm--vit_base_patch32_clip_224.openai/snapshots/a6f597a30f7b82c51704746581f9a4e41421e878/open_clip_model.safetensors",
     "CLIP ViT-B/32, 605MB"),
]

remote_cache = "/root/.cache/huggingface/hub"

for port, host, pwd, label in instances:
    print(f"\n{'='*60}")
    print(f"[{label}] {host}:{port}")
    try:
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(host, int(port), "root", pwd, timeout=20)
        sftp = ssh.open_sftp()

        for local_path, rel_path, desc in files:
            remote_path = os.path.join(remote_cache, rel_path).replace("\\", "/")
            remote_dir = os.path.dirname(remote_path)
            try:
                ssh.exec_command(f"mkdir -p {remote_dir}")
            except:
                pass

            fsize = os.path.getsize(local_path) / 1e6
            print(f"  Uploading {desc}: {fsize:.0f}MB ... ", end="", flush=True)
            sftp.put(local_path, remote_path)
            print("OK")

        sftp.close()
        ssh.close()
        print(f"[{label}] Done")
    except Exception as e:
        print(f"[{label}] FAILED: {e}")

print("\nAll uploads complete.")
