import os
import shutil
from pathlib import Path
import subprocess
import tarfile
import tempfile
import textwrap
import unittest

import yaml

WORKFLOW = Path(__file__).resolve().parents[1] / "workflows" / "xiaobaf14g-release.yml"
ARTIFACT_VERSION = "1.15.0-alpha.13-149ad84c8"
VERSION = "1.15.0-alpha.13"


def step_script(job, name):
    lines = WORKFLOW.read_text().splitlines()
    job_marker = f"  {job}:"
    start = lines.index(job_marker)
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("  ") and not lines[i].startswith("    ") and lines[i].endswith(":")), len(lines))
    step = next(i for i in range(start, end) if lines[i] == f"      - name: {name}")
    run = next(i for i in range(step, end) if lines[i].startswith("        run: |"))
    finish = next((i for i in range(run + 1, end) if lines[i] and not lines[i].startswith("          ")), end)
    return textwrap.dedent("\n".join(lines[run + 1:finish])) + "\n"


class ReleasePackagingTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.bin = self.dir / "bin"
        self.bin.mkdir()
        (self.dir / "release").mkdir()
        (self.dir / "release" / "LDFLAGS").write_text("")
        (self.dir / "release" / "DEFAULT_BUILD_TAGS_OTHERS").write_text("with_quic,with_naive_outbound,with_clash_api\n")
        (self.dir / "release" / "DEFAULT_BUILD_TAGS_WINDOWS").write_text("with_quic,with_naive_outbound,with_clash_api\n")
        (self.bin / "go").write_text('''#!/usr/bin/env bash
set -eu
printf '%s\\n' "$*" >> "$PWD/go-log"
if [ "$1" = run ] && [ "$2" = ./cmd/internal/stage_wintun ]; then
  # runner 是 linux/amd64：go run 只能执行宿主平台产物。步骤若导出 GOOS/GOARCH
  # 交叉编译变量，真实 CI 会在这里报 exec format error（Windows 构建就是这么挂的）。
  if [ "${GOOS:-linux}" != linux ] || [ "${GOARCH:-amd64}" != amd64 ]; then
    printf 'go: exec format error: GOOS=%s GOARCH=%s\\n' "${GOOS:-unset}" "${GOARCH:-unset}" >&2
    exit 1
  fi
  mkdir -p "$4/licenses"
  printf wintun > "$4/wintun.dll"
  printf wintun-license > "$4/licenses/wintun.txt"
elif [ "$1" = list ]; then
  dir="$PWD/cronet-lib"
  mkdir -p "$dir"
  printf library > "$dir/libcronet.so"
  printf library > "$dir/libcronet.dll"
  printf cronet-license > "$dir/LICENSE"
  printf '%s\\n' "$dir"
elif [ "$1" = run ]; then
  printf binary > sing-box-android-arm64-v8a
else
  while [ "$#" -gt 0 ]; do
    if [ "$1" = -o ]; then shift; printf binary > "$1"; break; fi
    shift
  done
fi
''')
        (self.bin / "git").write_text('#!/usr/bin/env bash\nprintf "%s\\n" 149ad84c81234567890123456789012345678901\n')
        (self.bin / "pigz").write_text('#!/usr/bin/env bash\nexec gzip "$@"\n')
        for tool in self.bin.iterdir():
            tool.chmod(0o755)
        self.env = dict(os.environ, PATH=f"{self.bin}:{os.environ['PATH']}", VERSION=VERSION,
                        ARTIFACT_VERSION=ARTIFACT_VERSION, SOURCE_DATE_EPOCH="1792847141", CGO_ENABLED="0", GOOS="linux",
                        GOARCH="arm64", TARGET_GOOS="linux", TARGET_GOARCH="arm64",
                        GOAMD64="", CC_TARGET="", TAGS_SRC="others",
                        EBPF="true", SUFFIX="", EXT="", FEATURE="easytier", FEATURE_TAG="with_easytier")

    def run_step(self, job, step, **env):
        result = subprocess.run(["bash", "-e"], input=step_script(job, step), text=True,
                                cwd=self.dir, env=dict(self.env, **env), capture_output=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def run_pack_step(self, job, target_goos="linux", target_goarch="arm64", **extra):
        """按 matrix 目标平台运行 Pack with tar.gz。

        GitHub 的 env 是步骤级的，pack 步骤不导出 GOOS/GOARCH（否则 go run 的
        host 工具无法执行），所以这里显式清空它们，只传 TARGET_*。
        """
        return self.run_step(job, "Pack with tar.gz", GOOS="", GOARCH="",
                             TARGET_GOOS=target_goos, TARGET_GOARCH=target_goarch, **extra)

    def assert_archive(self, name, binary_name="sing-box", extra=()):
        archive = self.dir / "dist" / f"{name}.tar.gz"
        self.assertTrue(archive.exists(), archive)
        with tarfile.open(archive, "r:gz") as tar:
            self.assertEqual(tar.getnames(), [binary_name, *extra])
            binary = tar.extractfile(binary_name)
            self.assertIsNotNone(binary)
            self.assertEqual(binary.read(), b"binary")

    def test_desktop_and_experimental_binary_names(self):
        self.run_step("desktop", "Build binaries")
        self.run_pack_step("desktop")
        self.assert_archive(f"sing-box-{ARTIFACT_VERSION}-linux_arm64")
        self.assert_archive(f"sing-box-{ARTIFACT_VERSION}-linux_arm64-ebpf")
        self.run_step("experimental", "Build binary")
        self.run_pack_step("experimental")
        self.assert_archive(f"sing-box-{ARTIFACT_VERSION}-linux_arm64-easytier")
        self.assertIn(f"constant.Version={VERSION}", (self.dir / "go-log").read_text())
        self.assertIn("constant.Commit=149ad84c81234567890123456789012345678901", (self.dir / "go-log").read_text())
        self.assertIn("constant.BuildTime=1792847141", (self.dir / "go-log").read_text())

    def test_windows_archive_contains_standard_executable_name(self):
        self.run_step("desktop", "Build binaries", GOOS="windows", GOARCH="amd64",
                      TAGS_SRC="windows", EXT=".exe", EBPF="false")
        self.run_pack_step("desktop", "windows", "amd64")
        self.assert_archive(f"sing-box-{ARTIFACT_VERSION}-windows_amd64", "sing-box.exe",
                            extra=["wintun.dll", "licenses/wintun.txt"])

    def test_android_normal_and_experimental_archive_names(self):
        ndk = self.dir / "ndk" / "toolchains/llvm/prebuilt/linux-x86_64/bin"
        ndk.mkdir(parents=True)
        strip = ndk / "llvm-strip"
        strip.write_text("#!/bin/sh\nexit 0\n")
        strip.chmod(0o755)
        env = {"ANDROID_NDK_HOME": str(self.dir / "ndk")}
        self.run_step("android", "Build via build_libbox", **env)
        self.run_step("android", "Build experimental variants via build_libbox", **env)
        for suffix in ("", "-ebpf", "-easytier", "-ebpf-easytier"):
            self.assert_archive(f"sing-box-{ARTIFACT_VERSION}-android-arm64-v8a{suffix}")
        self.assert_archive(f"sing-box-{ARTIFACT_VERSION}-android-arm64-v8a-naive",
                            extra=["licenses/cronet.txt"])
        self.assertIn(f"-version {VERSION}", (self.dir / "go-log").read_text())

    def test_naive_linux_archive_contains_cronet(self):
        self.run_step("experimental", "Build binary", FEATURE="naive",
                      FEATURE_TAG="with_naive_outbound,with_purego")
        self.run_pack_step("experimental", FEATURE="naive")
        self.assert_archive(f"sing-box-{ARTIFACT_VERSION}-linux_arm64-naive",
                            extra=["libcronet.so", "licenses/cronet.txt"])

    def test_naive_windows_archive_contains_cronet_dll_and_wintun(self):
        self.run_step("experimental", "Build binary", GOOS="windows", GOARCH="amd64",
                      TAGS_SRC="windows", EXT=".exe", FEATURE="naive",
                      FEATURE_TAG="with_naive_outbound")
        self.run_pack_step("experimental", "windows", "amd64", FEATURE="naive")
        self.assert_archive(f"sing-box-{ARTIFACT_VERSION}-windows_amd64-naive", "sing-box.exe",
                            extra=["wintun.dll", "licenses/wintun.txt",
                                   "libcronet.dll", "licenses/cronet.txt"])

    def test_windows_desktop_archive_contains_wintun_for_every_arch(self):
        # 上一版把 matrix.goos/arch 写进步骤 env，pack 里的 go run 变成 Windows 目标，
        # 三个 Windows 桌面架构全挂在 exec format error；这里逐架构守住。
        for goarch in ("386", "amd64", "arm64"):
            with self.subTest(goarch=goarch):
                self.run_step("desktop", "Build binaries", GOOS="windows", GOARCH=goarch,
                              TAGS_SRC="windows", EXT=".exe", EBPF="false")
                self.run_pack_step("desktop", "windows", goarch)
                self.assert_archive(f"sing-box-{ARTIFACT_VERSION}-windows_{goarch}", "sing-box.exe",
                                    extra=["wintun.dll", "licenses/wintun.txt"])

    def test_windows_experimental_easytier_archive_contains_wintun(self):
        self.run_step("experimental", "Build binary", GOOS="windows", GOARCH="amd64",
                      TAGS_SRC="windows", EXT=".exe", FEATURE="easytier",
                      FEATURE_TAG="with_easytier")
        self.run_pack_step("experimental", "windows", "amd64", FEATURE="easytier")
        self.assert_archive(f"sing-box-{ARTIFACT_VERSION}-windows_amd64-easytier", "sing-box.exe",
                            extra=["wintun.dll", "licenses/wintun.txt"])

    def test_pack_steps_never_export_cross_compilation_env(self):
        # go run ./cmd/internal/stage_wintun 必须在 runner 宿主平台执行；步骤 env 里
        # 出现 GOOS/GOARCH 会让 Windows 目标在 Linux runner 上无法运行。
        workflow = yaml.safe_load(WORKFLOW.read_text())
        pack_steps = [(job, step) for job, spec in workflow["jobs"].items()
                      for step in spec.get("steps", [])
                      if step.get("name") == "Pack with tar.gz"]
        self.assertEqual(len(pack_steps), 2, [job for job, _ in pack_steps])
        for job, step in pack_steps:
            env = step.get("env") or {}
            self.assertNotIn("GOOS", env, job)
            self.assertNotIn("GOARCH", env, job)
            self.assertIn("TARGET_GOOS", env, job)
            self.assertIn("TARGET_GOARCH", env, job)
            # 步骤脚本必须只读环境变量，否则本文件无法脱离 GitHub Actions 驱动。
            self.assertNotIn("${{", step["run"], job)

    @unittest.skipUnless(shutil.which("pwsh"), "PowerShell not installed")
    def test_sfw_package_renaming(self):
        release = self.dir / "clients/desktop/release"
        release.mkdir(parents=True)
        (release / f"SFW-{VERSION}-x64.exe").write_text("installer")
        script = step_script("sfw", "Prepare upload").replace("${{ matrix.desktop_arch }}", "x64")
        result = subprocess.run(["pwsh", "-NoProfile", "-Command", "$ErrorActionPreference = 'Stop';\n" + script],
                                text=True, cwd=self.dir, env=self.env, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((self.dir / "dist" / f"SFW-{ARTIFACT_VERSION}-x64.exe").exists())

    def test_sfa_and_sfl_package_renaming(self):
        apk = self.dir / "clients/android/app/build/outputs/apk/other/release"
        apk.mkdir(parents=True)
        (apk / f"SFA-{VERSION}-universal.apk").write_text("apk")
        self.run_step("sfa", "Prepare upload", VARIANT="other", OUTPUT="app/build/outputs/apk/other/release/*.apk", VERSION_CODE="99")
        self.assertTrue((self.dir / "dist" / f"SFA-{ARTIFACT_VERSION}-universal.apk").exists())
        self.assertIn(f'"version_name": "{VERSION}"', (self.dir / "dist/SFA-version-metadata.json").read_text())
        release = self.dir / "clients/desktop/release"
        release.mkdir(parents=True)
        for ext in ("deb", "rpm", "pkg.tar.zst"):
            (release / f"SFL-{VERSION}-x64.{ext}").write_text("package")
        self.run_step("sfl", "Prepare upload")
        for ext in ("deb", "rpm", "pkg.tar.zst"):
            self.assertTrue((self.dir / "dist" / f"SFL-{ARTIFACT_VERSION}-x64.{ext}").exists())


if __name__ == "__main__":
    unittest.main()
