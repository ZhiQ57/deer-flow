"""DeerFlow 生产 Gateway 的轻量 HTTP/SSE 客户端。

评测脚本通过生产路由创建线程、发起 run、读取运行状态和线程状态；
本模块不导入 DeerFlow 运行时，也不在进程内组装 Agent。
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any

import httpx

DEFAULT_TIMEOUT_SECONDS = 300.0
_CONNECT_TIMEOUT_SECONDS = 10.0


class GatewayError(RuntimeError):
    """Gateway 请求、运行或事件流失败。"""


def _error_detail(response: httpx.Response) -> str:
    """提取 Gateway 错误响应中的可读信息。

    Args:
        response: 非 2xx 的 HTTP 响应。

    Returns:
        截断到 500 字符的错误描述。
    """
    try:
        payload = response.json()
    except ValueError:
        text = response.text.strip()
        return text[:500] or "<empty response>"
    if isinstance(payload, dict) and "detail" in payload:
        return json.dumps(payload["detail"], ensure_ascii=False)[:500]
    return json.dumps(payload, ensure_ascii=False)[:500]


def _canonical_loopback_url(base_url: str) -> str:
    """把回环 IP 换成 ``localhost``。

    nginx 会把 ``GET``/``HEAD`` 的 ``127.0.0.1`` 请求 301 到
    ``localhost``；跟随重定向会得到一套只属于 ``localhost`` 的登录
    Cookie，和登录时写入 ``127.0.0.1`` 的 Cookie 对不上。评测客户端
    从一开始就用 ``localhost``，避免同一会话出现两套 Cookie 域。

    Args:
        base_url: 用户配置的 Gateway 地址。

    Returns:
        回环 IP 已替换为 ``localhost`` 的地址；其他地址原样返回。
    """
    url = httpx.URL(base_url)
    if url.host not in {"127.0.0.1", "::1"}:
        return base_url
    return str(url.copy_with(host="localhost"))


def _run_id_from_location(value: str | None) -> str | None:
    """从 ``Content-Location`` 响应头读取 run_id。

    Args:
        value: 响应头原值，例如 ``/api/threads/t1/runs/r1``。

    Returns:
        最后一个路径段；缺失时返回 ``None``。
    """
    if not value:
        return None
    run_id = value.rstrip("/").rsplit("/", 1)[-1]
    return run_id or None


def iter_sse(response: httpx.Response) -> Iterator[tuple[str, Any]]:
    """逐条解析 Gateway 的 SSE 响应。

    Gateway 使用 ``event: <name>\\ndata: <json>\\n\\n``；以 ``:`` 开头的
    heartbeat 行会被忽略。

    Args:
        response: 已建立连接的流式响应。

    Yields:
        ``(event, data)`` 二元组，``data`` 已按 JSON 解析。

    Raises:
        GatewayError: 事件 data 不是合法 JSON。
    """
    event = "message"
    data_lines: list[str] = []
    for line in response.iter_lines():
        if line == "":
            if data_lines:
                raw = "\n".join(data_lines)
                try:
                    yield event, json.loads(raw)
                except json.JSONDecodeError as exc:
                    raise GatewayError(
                        f"SSE 事件 {event} 的 data 不是合法 JSON"
                    ) from exc
            event, data_lines = "message", []
            continue
        if line.startswith(":"):
            continue
        if line.startswith("event:"):
            event = line[len("event:") :].strip()
        elif line.startswith("data:"):
            data_lines.append(line[len("data:") :].lstrip())
    # 兼容末尾没有空行的服务端实现。
    if data_lines:
        raw = "\n".join(data_lines)
        try:
            yield event, json.loads(raw)
        except json.JSONDecodeError as exc:
            raise GatewayError(f"SSE 事件 {event} 的 data 不是合法 JSON") from exc


class GatewayClient:
    """通过生产 Gateway 路由驱动 DataAgent 的同步客户端。

    Args:
        base_url: Gateway 地址，例如 ``http://127.0.0.1:8001``。
        token: PAT 明文；为空时不发送 ``Authorization`` 头，用于本地
            ``DEER_FLOW_AUTH_DISABLED=1`` 环境。
        timeout: 单次 HTTP 读取超时，单位秒。

    Raises:
        ValueError: 超时不是正数。
    """

    def __init__(
        self,
        base_url: str,
        *,
        token: str | None = None,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
    ) -> None:
        if timeout <= 0:
            raise ValueError("timeout 必须是正数")
        self.base_url = _canonical_loopback_url(base_url).rstrip("/")
        headers = {"Accept": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        self._client = httpx.Client(
            base_url=self.base_url,
            headers=headers,
            timeout=httpx.Timeout(
                timeout, connect=min(_CONNECT_TIMEOUT_SECONDS, timeout)
            ),
        )

    def close(self) -> None:
        """关闭底层 HTTP 连接池。"""
        self._client.close()

    def health(self) -> dict[str, Any]:
        """检查 Gateway 是否可达。

        Returns:
            Gateway ``/health`` 的 JSON 响应。

        Raises:
            GatewayError: 连接失败或响应不是 200。
        """
        try:
            response = self._client.get("/health")
        except httpx.HTTPError as exc:
            raise GatewayError(f"无法连接 Gateway {self.base_url}：{exc}") from exc
        if response.status_code != 200:
            raise GatewayError(
                f"Gateway 健康检查失败：HTTP {response.status_code} {_error_detail(response)}"
            )
        return response.json()

    def login(self, username: str, password: str) -> None:
        """用本地账号登录，并保存 Cookie 和 CSRF 头。

        登录响应会设置 ``access_token`` 和 ``csrf_token``；httpx 的
        Cookie jar 会自动带上两者，写请求还需要把 CSRF 值放进
        ``X-CSRF-Token`` 头。

        Args:
            username: Gateway 本地账号。
            password: 账号密码。

        Raises:
            GatewayError: 登录失败或响应缺少必要 Cookie。
        """
        try:
            response = self._client.post(
                "/api/v1/auth/login/local",
                data={
                    "username": username,
                    "password": password,
                    "remember_me": "true",
                },
            )
        except httpx.HTTPError as exc:
            raise GatewayError(f"登录 Gateway {self.base_url} 失败：{exc}") from exc
        if response.status_code not in (200, 204):
            raise GatewayError(
                f"登录 Gateway 失败：HTTP {response.status_code} {_error_detail(response)}"
            )
        access_token = self._client.cookies.get("access_token")
        csrf_token = self._client.cookies.get("csrf_token")
        if not access_token or not csrf_token:
            raise GatewayError("登录响应缺少 access_token 或 csrf_token Cookie")
        self._client.headers["X-CSRF-Token"] = csrf_token

    def create_thread(self, thread_id: str, assistant_id: str | None = None) -> None:
        """创建一个用于本次样本的独立线程。

        Args:
            thread_id: 线程 ID，必须符合 Gateway 的 ID 约束。
            assistant_id: 线程绑定的 Agent；与 run 请求保持一致。

        Raises:
            GatewayError: 创建失败。
        """
        payload: dict[str, Any] = {"thread_id": thread_id}
        if assistant_id:
            payload["assistant_id"] = assistant_id
        try:
            response = self._client.post("/api/threads", json=payload)
        except httpx.HTTPError as exc:
            raise GatewayError(f"创建线程 {thread_id} 失败：{exc}") from exc
        if response.status_code not in (200, 201):
            raise GatewayError(
                f"创建线程 {thread_id} 失败：HTTP {response.status_code} {_error_detail(response)}"
            )

    def stream_run(self, thread_id: str, body: dict[str, Any]) -> dict[str, Any]:
        """发起一次 run 并消费到 ``end`` 事件。

        Args:
            thread_id: 目标线程 ID。
            body: ``RunCreateRequest`` 请求体。

        Returns:
            ``{"run_id": str, "event_counts": dict[str, int]}``。

        Raises:
            GatewayError: HTTP 失败、SSE 出现 ``error``/``gap``，或缺少
                ``Content-Location``。
        """
        event_counts: dict[str, int] = {}
        run_id: str | None = None
        try:
            with self._client.stream(
                "POST", f"/api/threads/{thread_id}/runs/stream", json=body
            ) as response:
                if response.status_code != 200:
                    response.read()
                    raise GatewayError(
                        f"发起 run 失败：HTTP {response.status_code} {_error_detail(response)}"
                    )
                run_id = _run_id_from_location(response.headers.get("content-location"))
                ended = False
                for event, data in iter_sse(response):
                    event_counts[event] = event_counts.get(event, 0) + 1
                    if event == "error":
                        detail = (
                            json.dumps(data, ensure_ascii=False)
                            if not isinstance(data, str)
                            else data
                        )
                        raise GatewayError(f"运行流返回错误：{detail[:500]}")
                    if event == "gap":
                        raise GatewayError("运行流出现 gap，事件可能丢失")
                    if event == "end":
                        ended = True
                        break
                if not ended:
                    raise GatewayError("运行流在 end 事件前结束")
        except httpx.HTTPError as exc:
            raise GatewayError(f"运行线程 {thread_id} 失败：{exc}") from exc
        if run_id is None:
            raise GatewayError("Gateway 响应缺少 Content-Location，无法确定 run_id")
        return {"run_id": run_id, "event_counts": event_counts}

    def get_run(self, thread_id: str, run_id: str) -> dict[str, Any]:
        """读取一次 run 的终态和 token 用量。

        Args:
            thread_id: 线程 ID。
            run_id: run ID。

        Returns:
            Gateway ``RunResponse`` 的 JSON 字典。

        Raises:
            GatewayError: 读取失败。
        """
        try:
            response = self._client.get(f"/api/threads/{thread_id}/runs/{run_id}")
        except httpx.HTTPError as exc:
            raise GatewayError(f"读取 run {run_id} 失败：{exc}") from exc
        if response.status_code != 200:
            raise GatewayError(
                f"读取 run {run_id} 失败：HTTP {response.status_code} {_error_detail(response)}"
            )
        return response.json()

    def get_state(self, thread_id: str) -> dict[str, Any]:
        """读取线程当前 checkpoint 状态。

        Args:
            thread_id: 线程 ID。

        Returns:
            含 ``values``、``next``、``tasks`` 的 JSON 字典。

        Raises:
            GatewayError: 读取失败。
        """
        try:
            response = self._client.get(f"/api/threads/{thread_id}/state")
        except httpx.HTTPError as exc:
            raise GatewayError(f"读取线程 {thread_id} 状态失败：{exc}") from exc
        if response.status_code != 200:
            raise GatewayError(
                f"读取线程 {thread_id} 状态失败：HTTP {response.status_code} {_error_detail(response)}"
            )
        return response.json()
