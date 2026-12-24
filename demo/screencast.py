"""헤드리스 엣지의 화면이 바뀔 때마다 시각과 함께 모은다."""

import base64
import json
import threading
import time
import urllib.request

import websocket


class Screencast:
    """debugger 주소에 붙어 새로 열리는 창까지 알아서 녹화한다."""

    def __init__(self, debugger: str, gap: float = 0) -> None:
        """gap초보다 촘촘한 장면은 버린다."""
        self.gap = gap
        # localhost로 두면 IPv6를 먼저 시도하다 몇 초를 버린다
        self.debugger = debugger.replace("localhost", "127.0.0.1")
        self.frames: dict[str, list[tuple[float, bytes]]] = {"main": [], "editor": []}
        self._known: set[str] = set()
        self._stop = threading.Event()
        threading.Thread(target=self._watch, daemon=True).start()

    def stop(self) -> None:
        self._stop.set()

    def _watch(self) -> None:
        while not self._stop.is_set():
            try:
                with urllib.request.urlopen(f"http://{self.debugger}/json", timeout=2) as response:
                    pages = json.load(response)
            except OSError:  # 브라우저가 바쁘면 잠시 뒤에 다시 본다
                time.sleep(0.05)
                continue
            for page in pages:
                if page["type"] == "page" and page["id"] not in self._known and page["url"].startswith("http"):
                    self._known.add(page["id"])
                    name = "editor" if "/plan/editor" in page["url"] else "main"
                    threading.Thread(target=self._record, args=(f"ws://{self.debugger}/devtools/page/{page['id']}", name), daemon=True).start()
            # 물을 때마다 연결을 새로 쓴다. 두 창을 다 찾고도 자주 물으면 PC의 임시 포트가 바닥난다.
            time.sleep(0.05 if len(self._known) < 2 else 1)

    def _record(self, url: str, name: str) -> None:
        try:
            socket = websocket.create_connection(url, suppress_origin=True, timeout=0.3)

            def start() -> None:
                for number, method, params in (
                    (1, "Page.enable", {}), (2, "Page.startScreencast", {"format": "jpeg", "quality": 92}),
                ):
                    socket.send(json.dumps({"id": number, "method": method, "params": params}))

            start()
            while not self._stop.is_set():
                try:
                    message = json.loads(socket.recv())
                except websocket.WebSocketTimeoutException:
                    if not self.frames[name]:  # 페이지가 바뀌는 순간에 보낸 요청은 묻힐 수 있다
                        start()
                    continue
                if message.get("method") == "Page.screencastFrame":
                    params = message["params"]
                    now = time.perf_counter()
                    if not self.frames[name] or now - self.frames[name][-1][0] >= self.gap:
                        self.frames[name].append((now, base64.b64decode(params["data"])))
                    socket.send(json.dumps({"id": 3, "method": "Page.screencastFrameAck",
                                            "params": {"sessionId": params["sessionId"]}}))
        except (websocket.WebSocketException, OSError):  # 창이 닫히면 끝낸다
            return
