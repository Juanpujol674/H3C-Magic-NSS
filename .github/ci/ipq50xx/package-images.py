"""Collect per-device firmware without changing OpenWrt's native image files."""
import argparse
import hashlib
from datetime import datetime
from pathlib import Path
import re
import shutil
import subprocess
import sys
from zoneinfo import ZoneInfo

CI = Path(__file__).resolve().parent
ROOT = CI.parents[2]
GROUPS = ("three", "256m", "std")
PREFIX = "IPQ50xx-Qualcomm NSS-"


def inventory():
    targets = re.findall(r"^TARGET_DEVICES\s*\+=\s*(\S+)",
                         (ROOT / "target/linux/qualcommax/image/ipq50xx.mk").read_text(), re.M)
    groups = {g: re.findall(r"^CONFIG_TARGET_DEVICE_qualcommax_ipq50xx_DEVICE_(\S+)=y$",
                            (CI / (g + ".config")).read_text(), re.M) for g in GROUPS}
    selected = sum(groups.values(), [])
    if sorted(selected) != sorted(targets) or len(set(selected)) != len(selected):
        raise SystemExit(f"Check duplicate or missing targets: {set(selected) ^ set(targets)}")
    return groups


def package(group, src, dst, stamp):
    devices = inventory()[group]
    dst.mkdir(parents=True, exist_ok=False)
    rows = ["Published filename\tOpenWrt filename\tSHA256"]
    for dev in devices:
        prefix = f"openwrt-qualcommax-ipq50xx-{dev}-squashfs-"
        files = sorted(p for p in src.glob(prefix + "*") if p.is_file() and
                       p.name.endswith((".ubi", ".bin", ".img", ".itb", ".tar", ".img.gz")))
        if not any("sysupgrade" in p.name for p in files):
            raise SystemExit(f"Missing sysupgrade for {dev}")
        if group == "three" and not (src / (prefix + "factory.ubi")).is_file():
            raise SystemExit(f"Missing factory UBI for {dev}")
        for p in files:
            suffix = p.name[len(prefix):]
            kind = suffix.split(".")[0]
            if not p.stat().st_size:
                raise SystemExit(f"Empty image: {p}")
            if dev == "aifeixun_cmlyq706x" and suffix == "factory.ubi":
                subprocess.run([sys.executable, str(CI / "check-cmlyq706x.py"), str(p)], check=True)
            if group == "three" and suffix == "sysupgrade.bin":
                entries = subprocess.check_output(["tar", "-tf", p], text=True).splitlines()
                if not all(f"sysupgrade-{dev}/{name}" in entries for name in ("kernel", "root")):
                    raise SystemExit(f"Invalid sysupgrade: {p}")
            # Preserve alternative factory formats if a device emits more than one.
            if sum(x.name[len(prefix):].split(".")[0] == kind for x in files) > 1:
                kind = suffix.replace(".", "-")
            sep = "-" if suffix.startswith("sysupgrade") else ""
            name = f"{PREFIX}{sep}{dev}-squashfs-{kind}-DavidWei-{stamp}.bin"
            if (dst / name).exists():
                raise SystemExit(f"Duplicate image: {name}")
            shutil.copyfile(p, dst / name)
            rows.append(f"{name}\t{p.name}\t{hashlib.sha256(p.read_bytes()).hexdigest()}")
    (dst / "images.tsv").write_text("\n".join(rows) + "\n")
    for manifest in src.glob("*.manifest"):
        shutil.copyfile(manifest, dst / manifest.name)
    with (dst / "SHA256SUMS").open("w") as sums:
        for row in rows[1:]:
            name, _, digest = row.split("\t")
            print(f"{digest}  {name}", file=sums)
    print(group, len(devices), "devices,", len(rows)-1, "images in", dst)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("group", choices=GROUPS)
    parser.add_argument("--src", type=Path, default=ROOT / "bin/targets/qualcommax/ipq50xx")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    stamp = datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y%m%d-%H%M%S")
    package(args.group, args.src, args.output or ROOT / "bin/DavidWei" / stamp / args.group, stamp)
