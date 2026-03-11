# ClashX Meta 自动切换节点研究

## 需求分析

- 目标：保持 Discord 在线，避免 ClashX Meta 断开导致的连接中断
- 订阅地址：https://47.115.49.124:9999/api/v1/client/subscribe?token=56478d9d293baeab01b5161aae30c5e4
- 核心功能：
  1. 定期检测代理连接状态
  2. 检测到断开时自动切换节点
  3. 记录日志便于排查问题

## ClashX Meta API 调研

ClashX Meta 基于 Clash Premium 核心，提供 RESTful API：

### 默认配置
- API 地址：`http://127.0.0.1:9090`
- 需要在 ClashX Meta 配置中启用 External Controller
- 可能需要 Secret 认证

### 关键 API 端点

1. **获取代理列表**
   - `GET /proxies`
   - 返回所有代理组和节点信息

2. **切换代理节点**
   - `PUT /proxies/{proxy-group}`
   - Body: `{"name": "节点名称"}`

3. **健康检查**
   - `GET /proxies/{proxy-name}/delay?timeout=5000&url=http://www.gstatic.com/generate_204`
   - 测试节点延迟

## 连接检测方案

### 方案 1：HTTP 请求测试
- 通过代理访问特定 URL（如 Discord API 或 Google）
- 超时或失败则判定为断开
- 优点：直接、可靠
- 缺点：需要配置代理环境变量

### 方案 2：Clash API 延迟测试
- 使用 Clash 的 delay 接口测试当前节点
- 优点：不依赖外部请求
- 缺点：可能无法反映真实连接状态

### 方案 3：混合方案（推荐）
- 先用 Clash API 测试节点延迟
- 如果失败，再通过代理测试实际连接
- 平衡了效率和准确性

## 节点切换策略

### 策略 1：顺序切换
- 按节点列表顺序依次尝试
- 简单但可能切换到慢节点

### 策略 2：延迟优先
- 测试所有节点延迟，选择最快的
- 优点：性能最优
- 缺点：测试耗时较长

### 策略 3：智能切换（推荐）
- 维护节点健康度评分
- 优先切换到历史表现好的节点
- 避免频繁切换到不稳定节点

## 技术栈选择

### 推荐：Python
- 代码简洁，易于维护
- 丰富的 HTTP 库支持
- 适合快速开发和调试

## 实现要点

1. **配置文件**
   - Clash API 地址和 Secret
   - 检测间隔时间
   - 测试 URL 列表
   - 代理组名称

2. **日志记录**
   - 记录每次检测结果
   - 记录节点切换事件
   - 便于问题排查

3. **错误处理**
   - API 调用失败重试
   - 避免频繁切换（冷却时间）
   - 所有节点都失败时的降级策略

4. **后台运行**
   - 使用 launchd 守护进程（macOS）
   - 或使用 screen/tmux 保持运行

## 待确认问题

1. ClashX Meta 的 External Controller 是否已启用？
2. 是否设置了 API Secret？
3. 希望的检测间隔时间？（建议 30-60 秒）
4. 使用哪个代理组？（通常是 PROXY 或 Selector）
