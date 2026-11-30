package tls

import (
	"context"
)

// QUIC 握手由 quic-go 基于 crypto/tls 完成，只能取标准库配置，uTLS 的 ClientHello
// 指纹无从套用。与 Xray（QUIC 一律使用 GetTLSConfig）和 mihomo 一致，QUIC 场景下
// 忽略 fingerprint，退回等价的标准库配置；证书校验、SNI、ALPN、ECH 等其余设置不变。

// QUICClientConfig 返回可用于 QUIC 握手的等价客户端配置，不修改传入的 config。
func QUICClientConfig(config Config) (Config, error) {
	switch typedConfig := config.(type) {
	case nil:
		return nil, nil
	case *KTLSClientConfig:
		// kTLS 只作用于 TCP 连接。
		return QUICClientConfig(typedConfig.Config)
	case *ECHClientConfig:
		return typedConfig.fetchSTDConfig(context.Background())
	}
	_, err := config.STDConfig()
	if err != nil {
		return nil, err
	}
	return config, nil
}

// QUICDialConfig 返回单次 QUIC 拨号使用的配置。ECH 配置来自 DNS 时，TCP 握手由
// ClientHandshake 按需刷新，QUIC 握手绕过了它，这里补上刷新，避免使用过期配置。
func QUICDialConfig(ctx context.Context, config Config) (Config, error) {
	echConfig, isECH := config.(*ECHClientConfig)
	if !isECH {
		return config, nil
	}
	return echConfig.fetchSTDConfig(ctx)
}
