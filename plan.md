# ClashX Meta 自动切换节点实现计划

## 架构设计

### 核心模块

1. **ClashAPI 类** - 封装 Clash API 交互
   - `get_proxies()` - 获取所有代理组和节点
   - `get_current_proxy(group)` - 获取当前使用的节点
   - `switch_proxy(group, node)` - 切换到指定节点
   - `test_delay(proxy_name)` - 测试节点延迟

2. **HealthChecker 类** - 连接健康检测
   - `check_connection()` - 检测当前连接是否正常
   - `test_url(url, timeout)` - 测试特定 URL 可达性
   - 支持多个测试 URL（Discord API、Google、Cloudflare）

3. **NodeManager 类** - 节点管理和切换策略
   - `get_available_nodes(group)` - 获取可用节点列表
   - `select_best_node(nodes)` - 选择最佳节点
   - `switch_to_next()` - 切换到下一个可用节点
   - 维护节点健康度评分

4. **Monitor 主程序** - 监控循环
   - 定期检测连接状态
   - 失败时触发节点切换
   - 日志记录和错误处理

## 文件结构

```
clash-monitor/
├── config.yaml          # 配置文件
├── clash_monitor.py     # 主程序
├── requirements.txt     # Python 依赖
├── logs/               # 日志目录
│   └── monitor.log
└── README.md           # 使用说明
```

## 配置文件设计 (config.yaml)

```yaml
clash:
  api_url: "http://127.0.0.1:9090"
  secret: ""  # 如果设置了 API Secret
  proxy_group: "PROXY"  # 要管理的代理组名称

monitor:
  check_interval: 30  # 检测间隔（秒）
  timeout: 10  # 请求超时时间（秒）
  cooldown: 60  # 切换冷却时间（秒），避免频繁切换

test_urls:
  - "https://discord.com/api/v10/gateway"
  - "https://www.google.com/generate_204"
  - "https://1.1.1.1"

logging:
  level: "INFO"
  file: "logs/monitor.log"
  max_size: 10485760  # 10MB
  backup_count: 5
```

## 实现细节

### 1. ClashAPI 类实现

```python
class ClashAPI:
    def __init__(self, api_url, secret=None):
        self.api_url = api_url
        self.headers = {"Authorization": f"Bearer {secret}"} if secret else {}

    def get_proxies(self):
        # GET /proxies
        # 返回所有代理组和节点信息

    def get_current_proxy(self, group):
        # 从 proxies 中获取指定组的当前节点

    def switch_proxy(self, group, node_name):
        # PUT /proxies/{group}
        # Body: {"name": node_name}

    def test_delay(self, proxy_name, timeout=5000):
        # GET /proxies/{proxy_name}/delay?timeout={timeout}&url=http://www.gstatic.com/generate_204
        # 返回延迟（ms）或 None（失败）
```

### 2. HealthChecker 类实现

```python
class HealthChecker:
    def __init__(self, test_urls, timeout, proxy_url):
        self.test_urls = test_urls
        self.timeout = timeout
        self.proxy_url = proxy_url  # http://127.0.0.1:7890

    def check_connection(self):
        # 遍历 test_urls，至少一个成功则返回 True
        # 使用 requests 通过代理访问

    def test_url(self, url):
        # 单个 URL 测试，返回 True/False
```

### 3. NodeManager 类实现

```python
class NodeManager:
    def __init__(self, clash_api, proxy_group):
        self.clash_api = clash_api
        self.proxy_group = proxy_group
        self.node_scores = {}  # 节点健康度评分
        self.last_switch_time = 0

    def get_available_nodes(self):
        # 从 Clash API 获取代理组的所有节点
        # 过滤掉明显不可用的节点

    def select_best_node(self, exclude_current=True):
        # 基于延迟测试和历史评分选择最佳节点
        # 1. 测试所有节点延迟
        # 2. 选择延迟最低且评分较高的节点
        # 3. 排除当前节点（如果 exclude_current=True）

    def switch_to_best(self):
        # 选择最佳节点并切换
        # 更新节点评分

    def update_score(self, node_name, success):
        # 更新节点健康度评分
        # 成功 +1，失败 -2
```

### 4. Monitor 主循环

```python
def main():
    # 1. 加载配置
    # 2. 初始化各个组件
    # 3. 进入监控循环
    while True:
        try:
            # 检测连接状态
            if not health_checker.check_connection():
                logger.warning("连接异常，准备切换节点")

                # 检查冷却时间
                if time.time() - last_switch < cooldown:
                    logger.info("在冷却时间内，跳过切换")
                    continue

                # 切换到最佳节点
                node_manager.switch_to_best()
                last_switch = time.time()
            else:
                logger.debug("连接正常")

            time.sleep(check_interval)

        except KeyboardInterrupt:
            logger.info("收到退出信号")
            break
        except Exception as e:
            logger.error(f"监控循环异常: {e}")
            time.sleep(check_interval)
```

## 关键技术点

### 1. 代理配置
- ClashX Meta 默认代理端口：7890（HTTP）、7891（SOCKS5）
- requests 使用代理：`proxies={"http": "http://127.0.0.1:7890", "https": "http://127.0.0.1:7890"}`

### 2. 节点选择算法
- 优先级：延迟 < 200ms > 历史成功率 > 节点名称
- 避免在多个节点间反复切换（冷却时间）
- 记录每个节点的成功/失败次数

### 3. 错误处理
- Clash API 不可用：记录错误，等待下次检测
- 所有节点都失败：记录严重错误，继续监控
- 网络完全断开：等待恢复，不频繁切换

### 4. 日志记录
- INFO：正常运行状态、节点切换事件
- WARNING：连接异常、节点测试失败
- ERROR：API 调用失败、配置错误
- DEBUG：详细的检测过程

## 部署方案

### 方案 1：直接运行
```bash
python3 clash_monitor.py
```

### 方案 2：后台运行（推荐）
使用 launchd（macOS）创建守护进程：

```xml
<!-- ~/Library/LaunchAgents/com.clash.monitor.plist -->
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
```

启动命令：
```bash
launchctl load ~/Library/LaunchAgents/com.clash.monitor.plist
```

## 依赖项

```
requests>=2.31.0
PyYAML>=6.0
```

## 待实现功能优先级

### P0（核心功能）
- [x] ClashAPI 基础封装
- [x] 连接健康检测
- [x] 节点切换逻辑
- [x] 配置文件加载
- [x] 日志记录

### P1（重要功能）
- [x] 节点延迟测试
- [x] 节点健康度评分
- [x] 切换冷却时间
- [x] 错误重试机制

### P2（优化功能）
- [ ] 节点黑名单（跳过已知坏节点）
- [ ] 统计信息（切换次数、成功率）
- [ ] Web 界面查看状态
- [ ] 通知功能（切换时发送通知）

## 风险和限制

1. **ClashX Meta API 可用性**
   - 需要确认 External Controller 已启用
   - 需要确认 API 端口和 Secret 配置

2. **代理组名称**
   - 不同配置文件的代理组名称可能不同
   - 需要用户确认实际的代理组名称

3. **频繁切换风险**
   - 过于频繁切换可能导致连接不稳定
   - 通过冷却时间和评分机制缓解

4. **Discord 特定需求**
   - Discord 对连接稳定性要求较高
   - 可能需要针对 Discord API 做特殊检测
