"""本地沙箱无法访问 Go 模块代理，用此脚本让 CI 生成 go.sum 纯增量条目。"""
import subprocess, sys
def run(*args):
    r = subprocess.run(args, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr
code, out = run("go", "mod", "tidy")
print("tidy exit", code)
for line in out.splitlines()[-20:]:
    print(line)
