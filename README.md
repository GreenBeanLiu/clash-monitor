# ClashX Meta 自动节点切换监控

自动检测 ClashX Meta 代理连接状态，当检测到节点不可用时自动切换到其他可用节点。

## 功能特性

- 定期检测代理连接状态
- 自动切换到延迟最低的可用节点
- 节点健康度评分机制
- 切换冷却时间，避免频繁切换
- 详细的日志记录

## 安装依赖

```bash
pip3 install -r requirements.txt
```

## 配置

编辑 `config.yaml` 文件：

```yaml
clash:
  api_url: "http://127.0.0.1:9090"  # Clash API 地址
  secret: ""  # API Secret（如果设置了）
  proxy_group: "🚀 节点选择"  # 要管理的代理组名称

monitor:
  check_interval: 30  # 检测间隔（秒）
  timeout: 10  # 请求超时时间（秒）
  cooldown: 60  # 切换冷却时间（秒）

test_urls:  # 用于测试连接的 URL
  - "https://discord.com/api/v10/gateway"
  - "https://www.google.com/generate_204"
  - "https://1.1.1.1"
```

## 使用方法

### 直接运行

```bash
python3 clash_monitor.py
```

### 后台运行（推荐）

使用 launchd 创建守护进程：

1. 创建 plist 文件：

```bash
cat > ~/Library/LaunchAgents/com.clash.monitor.plist << 'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.clash.monitor</string>
    <key>ProgramArguments</key>
    <array>
        <string>/usr/local/bin/python3</string>
        <string>/Users/lijie/Works/clash-monitor/clash_monitor.py</string>
    </array>
    <key>WorkingDirectory</key>
    <string>/Users/lijie/Works/clash-monitor</string>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
    <key>StandardOutPath</key>
    <string>/Users/lijie/Works/clash-monitor/logs/stdout.log</string>
    <key>StandardErrorPath</key>
    <string>/Users/lijie/Works/clash-monitor/logs/stderr.log</string>
</dict>
</plist>
EOF
```

2. 加载服务：

```bash
launchctl load ~/Library/LaunchAgents/com.clash.monitor.plist
```

3. 管理服务：

```bash
# 停止服务
launchctl unload ~/Library/LaunchAgents/com.clash.monitor.plist

# 重启服务
launchctl unload ~/Library/LaunchAgents/com.clash.monitor.plist
launchctl load ~/Library/LaunchAgents/com.clash.monitor.plist

# 查看服务状态
launchctl list | grep clash.monitor
```

## 日志

日志文件位于 `logs/monitor.log`，包含：
- 连接检测结果
- 节点切换事件
- 错误信息

查看实时日志：

```bash
tail -f logs/monitor.log
```

## 工作原理

1. 每 30 秒检测一次代理连接状态
2. 通过访问测试 URL 判断连接是否正常
3. 如果连接失败，测试所有节点延迟
4. 选择延迟最低且历史表现好的节点
5. 切换到新节点并记录日志
6. 60 秒冷却时间内不会再次切换

## 注意事项

- 确保 ClashX Meta 的 External Controller 已启用
- 代理组名称必须与配置文件中的一致
- 建议使用后台运行方式，确保持续监控
