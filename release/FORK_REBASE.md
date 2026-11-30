# fork 依赖 rebase 清单（v1.15.0-alpha.15）

本仓库的 `go.mod` 用 `replace` 指向 fork 模块。同步上游新版本（如 alpha.15）后，
这些 fork 必须 rebase 到对应上游版本，再更新下面的伪版本号，否则 CI 编译会失败。

## 需要本项目维护者推送的分支（本账号对 MiChongs/* 只读）

| 模块 | fork 仓库 | 分支 | 需要 rebase 到的上游版本 |
|---|---|---|---|
| `github.com/sagernet/quic-go` | `MiChongs/quic-go` | `xiaobaf14g-dev` | `v0.66.0-sing-box-mod.1` |
| `github.com/sagernet/sing-quic` | `MiChongs/sing-quic` | `xiaobaf14g-dev` | `v0.7.2-0.20261126024618-27f15a98d9c9` |
| `github.com/sagernet/tailscale` | `MiChongs/tailscale` | `xiaobaf14g-dev` | `v1.106.1-sing-box-1.15-mod.1` |
| `github.com/sagernet/wireguard-go` | `MiChongs/wireguard-go` | `xiaobaf14g-dev` | `v0.0.8-0.20261126003404-5825d8004736` |
| `github.com/easytier/easytier/easytier-go` | `MiChongs/easytier-go` | `sing-box` | 保持现有（自带 fork 改动） |
| `github.com/metacubex/wazero` | `MiChongs/wazero` | `android-compiler` | 保持现有 |

## 直接使用 reF1nd alpha.15 fork 的模块（已同步更新）

| 模块 | fork 版本 |
|---|---|
| `github.com/sagernet/sing` | `github.com/reF1nd/sing v0.9.7-0.20261127162816-b9d9b83daddf` |
| `github.com/sagernet/sing-tun` | `github.com/reF1nd/sing-tun v0.9.7-0.20261126054119-6ba2b41fb95d` |
| `github.com/sagernet/sing-anytls` | `github.com/reF1nd/sing-anytls v0.0.0-20261125081744-08981c57ec31` |
| `github.com/sagernet/sing-snell` | `github.com/reF1nd/sing-snell v0.0.0-20261126085318-32cdba1b822c` |

## 操作步骤

```bash
# 以 quic-go 为例
git clone https://github.com/MiChongs/quic-go.git && cd quic-go
git remote add upstream https://github.com/sagernet/quic-go.git
git fetch upstream --tags
git rebase v0.66.0-sing-box-mod.1 xiaobaf14g-dev   # 或 merge
git push origin xiaobaf14g-dev

# 回到本仓库，取新提交的伪版本并替换 go.mod
go list -m -f '{{.Version}}' github.com/sagernet/quic-go
```

四个模块推送完成后，在本仓库执行 `go mod tidy`（会补齐 go.sum 缺失条目），
再跑 `go build -tags "$(cat release/DEFAULT_BUILD_TAGS_OTHERS)" ./cmd/sing-box`。
