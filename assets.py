"""Fetch the pinned detector and, on request, five VisDrone validation examples."""

import argparse
import hashlib
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
from urllib.request import urlopen
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parent
WEIGHT = ROOT / "models" / "visdrone.onnx"
REVISION = "fe0657ddd8a2f678e5596e15efb9189aac198d1b"
MODEL_URL = (
    f"https://huggingface.co/EdgeFirst/visdrone-yolov8-det/resolve/{REVISION}/"
    "640/onnx/visdrone-yolov8n-det-fp32-640.onnx"
)
SHA256 = "9fcba665e90280a903e96decf7d527a48e550519c40817d4eb3923f86f53ca87"
DATA_URL = "https://github.com/ultralytics/assets/releases/download/v0.0.0/VisDrone2019-DET-val.zip"
DATA_SHA = "abeea063037e5d20398837deb11084e652402a34ddf4f207bdf541a6f2a35ef9"
EXAMPLES = {
    "0000291_02001_d_0000878": "城市路口",
    "0000001_02999_d_0000005": "沿街商区",
    "0000333_01765_d_0000010": "街区俯视",
    "0000213_05745_d_0000247": "主干道",
    "0000194_00399_d_0000121": "广场人群",
}


def check_file(path, digest):
    if not path.is_file():
        return False
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() == digest


def download(url, dest, digest, max_bytes):
    """Reject unexpected bytes before publishing a complete local file."""
    if dest.exists():
        if check_file(dest, digest):
            return
        raise ValueError(f"{dest.name} 校验失败，请先将原文件移走。")
    dest.parent.mkdir(parents=True, exist_ok=True)
    print("Downloading", url, flush=True)
    tmp = None
    try:
        with NamedTemporaryFile(dir=dest.parent, delete=False) as out:
            tmp = Path(out.name)
            with urlopen(url, timeout=60) as response:
                while chunk := response.read(256 * 1024):
                    if out.tell() + len(chunk) > max_bytes:
                        raise ValueError("下载大小超出预期")
                    out.write(chunk)
        if not check_file(tmp, digest):
            raise ValueError("下载内容的 SHA-256 与预期值不符。")
        tmp.replace(dest)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def extract_examples(archive, root):
    with ZipFile(archive) as z:
        for stem in EXAMPLES:
            for folder, ext in [("images", ".jpg"), ("annotations", ".txt")]:
                relative = f"{folder}/{stem}{ext}"
                data = z.read("VisDrone2019-DET-val/" + relative)
                target = root / relative
                target.parent.mkdir(exist_ok=True, parents=True)
                if target.exists():
                    if target.read_bytes() != data:
                        raise ValueError(f"本地文件 {relative} 已修改，未覆盖。")
                else:
                    target.write_bytes(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--samples",
        action="store_true",
        help="Extract 5 VisDrone validation examples for permitted academic use only.",
    )
    args = parser.parse_args()
    try:
        download(MODEL_URL, WEIGHT, SHA256, 14_000_000)
        print("Model ready. SHA-256 verified.")
        if args.samples:
            with TemporaryDirectory() as d:
                archive = Path(d) / "val.zip"
                download(DATA_URL, archive, DATA_SHA, 90_000_000)
                extract_examples(archive, ROOT / "samples")
            print(
                "Examples ready. Dataset terms: https://aiskyeye.com/data-protection/"
            )
    except (OSError, ValueError, BadZipFile, KeyError) as exc:
        parser.exit(1, f"资源准备失败：{exc}\n请查看 README.md 中的离线安装方法。\n")


if __name__ == "__main__":
    main()
