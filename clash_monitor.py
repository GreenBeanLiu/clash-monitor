#!/usr/bin/env python3
"""
ClashX Meta 自动节点切换监控程序
当检测到当前节点不可用时，自动切换到其他可用节点
"""

import requests
import yaml
import time
import logging
from logging.handlers import RotatingFileHandler
import os
import sys
from typing import List, Dict, Optional
from datetime import datetime


class ClashAPI:
    """封装 Clash API 交互"""

    def __init__(self, api_url: str, secret: str = None):
        self.api_url = api_url.rstrip('/')
        self.headers = {}
        if secret:
            self.headers["Authorization"] = f"Bearer {secret}"

    def get_proxies(self) -> Dict:
        """获取所有代理组和节点信息"""
        try:
            response = requests.get(
                f"{self.api_url}/proxies",
                headers=self.headers,
                timeout=5
            )
            response.raise_for_status()
            return response.json()
        except Exception as e:
            raise Exception(f"获取代理列表失败: {e}")

    def get_current_proxy(self, group: str) -> Optional[str]:
        """获取指定代理组当前使用的节点"""
        try:
            proxies = self.get_proxies()
            if group in proxies.get("proxies", {}):
                return proxies["proxies"][group].get("now")
            return None
        except Exception as e:
            raise Exception(f"获取当前节点失败: {e}")

    def switch_proxy(self, group: str, node_name: str) -> bool:
        """切换到指定节点"""
        try:
            response = requests.put(
                f"{self.api_url}/proxies/{group}",
                headers=self.headers,
                json={"name": node_name},
                timeout=5
            )
            response.raise_for_status()
            return True
        except Exception as e:
            raise Exception(f"切换节点失败: {e}")

    def test_delay(self, proxy_name: str, timeout: int = 5000) -> Optional[int]:
        """测试节点延迟，返回延迟（ms）或 None（失败）"""
        try:
            response = requests.get(
                f"{self.api_url}/proxies/{proxy_name}/delay",
                headers=self.headers,
                params={
                    "timeout": timeout,
                    "url": "http://www.gstatic.com/generate_204"
                },
                timeout=timeout / 1000 + 2
            )
            response.raise_for_status()
            data = response.json()
            return data.get("delay")
        except:
            return None


class HealthChecker:
    """连接健康检测"""

    def __init__(self, test_urls: List[str], timeout: int, proxy_port: int = 7890):
        self.test_urls = test_urls
        self.timeout = timeout
        self.proxies = {
            "http": f"http://127.0.0.1:{proxy_port}",
            "https": f"http://127.0.0.1:{proxy_port}"
        }

    def check_connection(self) -> bool:
        """检测连接是否正常，至少一个 URL 成功则返回 True"""
        for url in self.test_urls:
            if self.test_url(url):
                return True
        return False

    def test_url(self, url: str) -> bool:
        """测试单个 URL 可达性"""
        try:
            response = requests.get(
                url,
                proxies=self.proxies,
                timeout=self.timeout,
                allow_redirects=False
            )
            return response.status_code in [200, 204, 301, 302]
        except:
            return False


class NodeManager:
    """节点管理和切换策略"""

    def __init__(self, clash_api: ClashAPI, proxy_group: str):
        self.clash_api = clash_api
        self.proxy_group = proxy_group
        self.node_scores = {}
        self.last_switch_time = 0

    def get_available_nodes(self) -> List[str]:
        """获取代理组的所有节点"""
        try:
            proxies = self.clash_api.get_proxies()
            group_data = proxies.get("proxies", {}).get(self.proxy_group, {})
            nodes = group_data.get("all", [])
            # 过滤掉 DIRECT 等特殊节点
            return [n for n in nodes if n not in ["DIRECT", "REJECT"]]
        except Exception as e:
            raise Exception(f"获取节点列表失败: {e}")

    def select_best_node(self, exclude_current: bool = True) -> Optional[str]:
        """选择最佳节点"""
        try:
            nodes = self.get_available_nodes()
            if not nodes:
                return None

            current_node = self.clash_api.get_current_proxy(self.proxy_group)
            if exclude_current and current_node in nodes:
                nodes.remove(current_node)

            if not nodes:
                return None

            # 测试所有节点延迟
            node_delays = []
            for node in nodes:
                delay = self.clash_api.test_delay(node)
                if delay is not None:
                    score = self.node_scores.get(node, 0)
                    node_delays.append((node, delay, score))

            if not node_delays:
                return None

            # 选择延迟最低且评分较高的节点
            # 优先级：延迟 < 200ms > 评分 > 延迟
            good_nodes = [(n, d, s) for n, d, s in node_delays if d < 200]
            if good_nodes:
                good_nodes.sort(key=lambda x: (-x[2], x[1]))
                return good_nodes[0][0]
            else:
                node_delays.sort(key=lambda x: (-x[2], x[1]))
                return node_delays[0][0]

        except Exception as e:
            raise Exception(f"选择最佳节点失败: {e}")

    def switch_to_best(self, logger) -> bool:
        """切换到最佳节点"""
        try:
            best_node = self.select_best_node()
            if not best_node:
                logger.error("没有可用节点")
                return False

            current_node = self.clash_api.get_current_proxy(self.proxy_group)
            logger.info(f"准备切换节点: {current_node} -> {best_node}")

            self.clash_api.switch_proxy(self.proxy_group, best_node)
            self.last_switch_time = time.time()

            logger.info(f"✓ 成功切换到节点: {best_node}")
            return True

        except Exception as e:
            logger.error(f"切换节点失败: {e}")
            return False

    def update_score(self, node_name: str, success: bool):
        """更新节点健康度评分"""
        if node_name not in self.node_scores:
            self.node_scores[node_name] = 0

        if success:
            self.node_scores[node_name] += 1
        else:
            self.node_scores[node_name] -= 2


def setup_logging(config: Dict) -> logging.Logger:
    """配置日志"""
    log_config = config.get("logging", {})
    log_file = log_config.get("file", "logs/monitor.log")
    log_level = log_config.get("level", "INFO")
    max_size = log_config.get("max_size", 10485760)
    backup_count = log_config.get("backup_count", 5)

    # 创建日志目录
    os.makedirs(os.path.dirname(log_file), exist_ok=True)

    # 配置日志
    logger = logging.getLogger("clash_monitor")
    logger.setLevel(getattr(logging, log_level))

    # 文件处理器
    file_handler = RotatingFileHandler(
        log_file,
        maxBytes=max_size,
        backupCount=backup_count,
        encoding='utf-8'
    )
    file_formatter = logging.Formatter(
        '%(asctime)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    file_handler.setFormatter(file_formatter)
    logger.addHandler(file_handler)

    # 控制台处理器
    console_handler = logging.StreamHandler(sys.stdout)
    console_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
    console_handler.setFormatter(console_formatter)
    logger.addHandler(console_handler)

    return logger


def load_config(config_file: str = "config.yaml") -> Dict:
    """加载配置文件"""
    try:
        with open(config_file, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f)
    except Exception as e:
        print(f"加载配置文件失败: {e}")
        sys.exit(1)


def main():
    """主程序"""
    # 加载配置
    config = load_config()

    # 设置日志
    logger = setup_logging(config)
    logger.info("=" * 60)
    logger.info("ClashX Meta 自动节点切换监控程序启动")
    logger.info("=" * 60)

    # 初始化组件
    clash_config = config.get("clash", {})
    monitor_config = config.get("monitor", {})

    clash_api = ClashAPI(
        api_url=clash_config.get("api_url", "http://127.0.0.1:9090"),
        secret=clash_config.get("secret")
    )

    health_checker = HealthChecker(
        test_urls=config.get("test_urls", []),
        timeout=monitor_config.get("timeout", 10)
    )

    node_manager = NodeManager(
        clash_api=clash_api,
        proxy_group=clash_config.get("proxy_group", "PROXY")
    )

    check_interval = monitor_config.get("check_interval", 30)
    cooldown = monitor_config.get("cooldown", 60)

    logger.info(f"配置信息:")
    logger.info(f"  - API 地址: {clash_config.get('api_url')}")
    logger.info(f"  - 代理组: {clash_config.get('proxy_group')}")
    logger.info(f"  - 检测间隔: {check_interval} 秒")
    logger.info(f"  - 冷却时间: {cooldown} 秒")

    # 主循环
    consecutive_failures = 0
    last_switch_time = 0

    try:
        while True:
            try:
                # 检测连接状态
                is_healthy = health_checker.check_connection()

                if is_healthy:
                    logger.debug("连接正常")
                    consecutive_failures = 0

                    # 更新当前节点评分
                    current_node = clash_api.get_current_proxy(clash_config.get("proxy_group"))
                    if current_node:
                        node_manager.update_score(current_node, True)

                else:
                    consecutive_failures += 1
                    logger.warning(f"连接异常 (连续失败 {consecutive_failures} 次)")

                    # 更新当前节点评分
                    current_node = clash_api.get_current_proxy(clash_config.get("proxy_group"))
                    if current_node:
                        node_manager.update_score(current_node, False)

                    # 检查冷却时间
                    time_since_last_switch = time.time() - last_switch_time
                    if time_since_last_switch < cooldown:
                        logger.info(f"在冷却时间内 (剩余 {int(cooldown - time_since_last_switch)} 秒)，跳过切换")
                    else:
                        # 切换到最佳节点
                        if node_manager.switch_to_best(logger):
                            last_switch_time = time.time()
                            consecutive_failures = 0

                time.sleep(check_interval)

            except KeyboardInterrupt:
                raise
            except Exception as e:
                logger.error(f"监控循环异常: {e}")
                time.sleep(check_interval)

    except KeyboardInterrupt:
        logger.info("收到退出信号，程序正常退出")
        sys.exit(0)


if __name__ == "__main__":
    main()
