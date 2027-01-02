# In-game debug overlay (F3: stats panel, F4: world hitboxes, F5: weapon panel).

from collections import deque
import time

import pygame


def format_remote_address(ws) -> str:
    """Return 'ip:port' from a websockets connection, or 'n/a' if unavailable."""
    try:
        addr = ws.remote_address
    except Exception:
        return "n/a"
    if not addr:
        return "n/a"
    if isinstance(addr, tuple) and len(addr) >= 2:
        host, port = addr[0], addr[1]
        if ":" in str(host):
            return f"[{host}]:{port}"
        return f"{host}:{port}"
    return str(addr)


def _format_duration(seconds: float) -> str:
    total = max(0, int(seconds))
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


def _format_bytes_rate(bytes_per_sec: float) -> str:
    if bytes_per_sec >= 1024:
        return f"{bytes_per_sec / 1024:.1f} KB/s"
    return f"{bytes_per_sec:.0f} B/s"


class _PacketCounter:
    """Tracks total packets/bytes and rolling 1-second rates."""

    def __init__(self, window: float = 1.0) -> None:
        self.window = window
        self.packets = 0
        self.bytes = 0
        self._recent: deque[tuple[float, int]] = deque()

    def record(self, nbytes: int = 0) -> None:
        now = time.monotonic()
        self.packets += 1
        self.bytes += nbytes
        self._recent.append((now, nbytes))
        self._prune(now)

    def _prune(self, now: float) -> None:
        cutoff = now - self.window
        while self._recent and self._recent[0][0] < cutoff:
            self._recent.popleft()

    def rates(self) -> tuple[float, float]:
        self._prune(time.monotonic())
        pkt_rate = len(self._recent) / self.window
        byte_rate = sum(size for _, size in self._recent) / self.window
        return pkt_rate, byte_rate


class DebugOverlay:
    """Self-contained debug UI rendered onto the final screen and world canvas."""

    BG_COLOR = (12, 16, 22, 200)
    BORDER_COLOR = (75, 95, 120, 225)
    HEADER_COLOR = (120, 200, 255)
    TEXT_COLOR = (232, 238, 245)
    OK_COLOR = (100, 230, 130)
    ERR_COLOR = (255, 105, 105)
    HINT_COLOR = (150, 162, 178)

    PLATFORM_FILL = (60, 140, 255, 45)
    PLATFORM_BORDER = (80, 175, 255)
    LOCAL_GROUND_FILL = (70, 255, 120, 55)
    LOCAL_GROUND_BORDER = (70, 255, 120)
    LOCAL_AIR_FILL = (255, 190, 60, 55)
    LOCAL_AIR_BORDER = (255, 190, 60)
    OTHER_FILL = (0, 220, 220, 50)
    OTHER_BORDER = (0, 240, 240)
    VELOCITY_COLOR = (255, 85, 125)

    def __init__(
        self,
        enabled: bool = True,
        show_hitboxes: bool = False,
        show_weapon: bool = True,
        refresh_interval: float = 0.1,
        font_size: int = 14,
        pos: tuple[int, int] = (12, 12),
    ) -> None:
        self.enabled = enabled
        self.show_hitboxes = show_hitboxes
        self.show_weapon = show_weapon
        self.refresh_interval = refresh_interval
        self.font_size = font_size
        self.pos = pos

        self.start_time = time.monotonic()
        self.tx = _PacketCounter()
        self.rx = _PacketCounter()

        self._font: pygame.font.Font | None = None
        self._world_font_cache: dict[int, pygame.font.Font] = {}
        self._panel_cache: pygame.Surface | None = None
        self._last_refresh = -1.0
        self._weapon_panel_cache: pygame.Surface | None = None
        self._last_weapon_refresh = -1.0

    def _get_font(self) -> pygame.font.Font:
        if self._font is None:
            if not pygame.font.get_init():
                pygame.font.init()
            self._font = pygame.font.SysFont(
                "dejavusansmono,consolas,menlo,couriernew,monospace",
                self.font_size,
            )
        return self._font

    def _get_world_font(self, size: int) -> pygame.font.Font:
        if size not in self._world_font_cache:
            if not pygame.font.get_init():
                pygame.font.init()
            self._world_font_cache[size] = pygame.font.SysFont(
                "dejavusansmono,consolas,menlo,couriernew,monospace",
                size,
            )
        return self._world_font_cache[size]

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Toggle main panel (F3), hitboxes (F4), and weapon panel (F5)."""
        if event.type != pygame.KEYDOWN:
            return False
        if event.key == pygame.K_F3:
            self.enabled = not self.enabled
            self._last_refresh = -1.0
            return True
        if event.key == pygame.K_F4:
            self.show_hitboxes = not self.show_hitboxes
            self._last_refresh = -1.0
            return True
        if event.key == pygame.K_F5:
            self.show_weapon = not self.show_weapon
            self._last_refresh = -1.0
            self._last_weapon_refresh = -1.0
            return True
        return False

    def record_tx(self, nbytes: int = 0) -> None:
        self.tx.record(nbytes)

    def record_rx(self, nbytes: int = 0) -> None:
        self.rx.record(nbytes)

    def session_time(self) -> str:
        return _format_duration(time.monotonic() - self.start_time)

    def _build_lines(self, data: dict) -> list[tuple[str, tuple[int, int, int]]]:
        tx_rate, tx_bps = self.tx.rates()
        rx_rate, rx_bps = self.rx.rates()
        connected = bool(data.get("connected", False))
        status_text = "connected" if connected else "disconnected"
        status_color = self.OK_COLOR if connected else self.ERR_COLOR

        action = data.get("action_state") or "none"
        action_rem = float(data.get("action_remaining", 0.0))
        action_str = f"{action} ({action_rem:.2f}s)" if action_rem > 0 else action

        lines: list[tuple[str, tuple[int, int, int]]] = [
            ("[ Performance / Window ]", self.HEADER_COLOR),
            (
                f"FPS: {data.get('fps', 0.0):5.1f}   dt: {data.get('dt_ms', 0.0):5.2f} ms",
                self.TEXT_COLOR,
            ),
            (
                f"Field: {data.get('field', '?')} ({data.get('virtual_size', '?')})",
                self.TEXT_COLOR,
            ),
            (
                f"Window: {data.get('window_size', '?')}  scale: {data.get('scale', '?')}  "
                f"FS: {'on' if data.get('fullscreen') else 'off'}",
                self.TEXT_COLOR,
            ),
            ("[ Session / Network ]", self.HEADER_COLOR),
            (
                f"Session: {self.session_time()}   Players: {data.get('players', 1)}",
                self.TEXT_COLOR,
            ),
            (
                f"Client: {data.get('client_id', '?')}   Room: {data.get('room_id', '?')}   "
                f"Char: {data.get('character', '?')}",
                self.TEXT_COLOR,
            ),
            (f"Server: {data.get('server', '?')}", self.TEXT_COLOR),
            (f"Remote IP: {data.get('remote_addr', 'n/a')}", self.TEXT_COLOR),
            (f"Status: {status_text}", status_color),
            (
                f"TX: {self.tx.packets} ({tx_rate:.1f}/s, {_format_bytes_rate(tx_bps)})",
                self.TEXT_COLOR,
            ),
            (
                f"RX: {self.rx.packets} ({rx_rate:.1f}/s, {_format_bytes_rate(rx_bps)})",
                self.TEXT_COLOR,
            ),
            ("[ Player / Physics ]", self.HEADER_COLOR),
            (
                f"Pos: ({data.get('x', 0.0):7.2f}, {data.get('y', 0.0):7.2f})  "
                f"net: ({round(data.get('x', 0.0))}, {round(data.get('y', 0.0))})",
                self.TEXT_COLOR,
            ),
            (
                f"Vel: (dx={data.get('dx', 0.0):+6.2f}, vy={data.get('vy', 0.0):+6.2f})",
                self.TEXT_COLOR,
            ),
            (
                f"State: {data.get('state', '?')}   Facing: {data.get('facing', '?')}   "
                f"Ground: {'yes' if data.get('on_ground') else 'no'}",
                self.TEXT_COLOR,
            ),
            (f"Action: {action_str}", self.TEXT_COLOR),
            (
                f"Phys: spd={data.get('speed', 0.0):.2f}  "
                f"grav={data.get('gravity', 0.0):.2f}  jump={data.get('jump', 0.0):.2f}",
                self.TEXT_COLOR,
            ),
            (
                f"F3: panel   F4: hitboxes ({'on' if self.show_hitboxes else 'off'})   "
                f"F5: weapon ({'on' if self.show_weapon else 'off'})",
                self.HINT_COLOR,
            ),
        ]
        return lines

    def _build_weapon_lines(self, wdata: dict) -> list[tuple[str, tuple[int, int, int]]]:
        if not wdata.get("equipped", True):
            return [
                ("[ Weapon Debug ]", self.HEADER_COLOR),
                ("Weapon: none (empty hands)", self.HINT_COLOR),
                (f"Active shots: {wdata.get('active_shots', 0)}", self.TEXT_COLOR),
                ("E: pick up nearby weapon", self.HINT_COLOR),
                ("F5: toggle weapon debug", self.HINT_COLOR),
            ]
        ready = bool(wdata.get("ready", True))
        rem = float(wdata.get("cooldown_rem", 0.0))
        ready_text = "ready" if ready else f"cooldown ({rem:.2f}s)"
        ready_color = self.OK_COLOR if ready else self.ERR_COLOR
        is_firing = bool(wdata.get("is_firing", False))
        blocked = bool(wdata.get("last_blocked", False))

        return [
            ("[ Weapon Debug ]", self.HEADER_COLOR),
            (f"Weapon: {wdata.get('name', '?')} ({wdata.get('id', '?')})", self.TEXT_COLOR),
            (
                f"Sprite: {wdata.get('sprite_size', '?')}  "
                f"scale={wdata.get('scale', 1)}x  base={wdata.get('base_angle', 0)}°",
                self.TEXT_COLOR,
            ),
            (
                f"Mode: {wdata.get('mode', '?')}",
                self.OK_COLOR if is_firing else self.TEXT_COLOR,
            ),
            (
                f"Use: {wdata.get('use_rem', 0.0):.2f}s / {wdata.get('use_time', 0.0):.2f}s  "
                f"recoil={wdata.get('recoil', 0.0):.1f}px",
                self.TEXT_COLOR,
            ),
            (
                f"Angle: {wdata.get('angle', 0.0):+6.1f}°  "
                f"rot={wdata.get('rotate_angle', 0.0):+6.1f}°  "
                f"flip={'yes' if wdata.get('flipped') else 'no'}",
                self.TEXT_COLOR,
            ),
            (
                f"Blocked hit: {'yes' if blocked else 'no'}",
                self.ERR_COLOR if blocked else self.OK_COLOR,
            ),
            (
                f"Stats: dmg={wdata.get('damage', 0)}  "
                f"cd={wdata.get('cooldown', 0.0):.2f}s  "
                f"spd={wdata.get('projectile_speed', 0.0):.0f}",
                self.TEXT_COLOR,
            ),
            (
                f"Shot: pellets={wdata.get('pellets', 1)}  "
                f"spread={wdata.get('spread_deg', 0.0):.1f}°  "
                f"active={wdata.get('active_shots', 0)}",
                self.TEXT_COLOR,
            ),
            (f"Status: {ready_text}", ready_color),
            ("F5: toggle weapon debug", self.HINT_COLOR),
        ]

    def _render_lines_panel(
        self, lines: list[tuple[str, tuple[int, int, int]]]
    ) -> pygame.Surface:
        font = self._get_font()
        rendered = [font.render(text, True, color) for text, color in lines]

        pad_x, pad_y = 10, 8
        line_gap = 2
        section_gap = 4
        extra_gaps = sum(1 for text, _ in lines[1:] if text.startswith("["))
        width = max(surf.get_width() for surf in rendered) + pad_x * 2
        height = (
            sum(surf.get_height() for surf in rendered)
            + line_gap * (len(rendered) - 1)
            + extra_gaps * section_gap
            + pad_y * 2
        )

        panel = pygame.Surface((width, height), pygame.SRCALPHA)
        panel.fill(self.BG_COLOR)
        pygame.draw.rect(panel, self.BORDER_COLOR, panel.get_rect(), 1)

        y = pad_y
        for (text, _), surf in zip(lines, rendered):
            if text.startswith("[") and y > pad_y:
                y += section_gap
            panel.blit(surf, (pad_x, y))
            y += surf.get_height() + line_gap

        return panel

    def draw(self, screen: pygame.Surface, data: dict) -> None:
        """Draw crisp debug stats panel directly onto the display surface."""
        if not self.enabled:
            return
        now = time.monotonic()
        if self._panel_cache is None or now - self._last_refresh >= self.refresh_interval:
            self._panel_cache = self._render_lines_panel(self._build_lines(data))
            self._last_refresh = now
        screen.blit(self._panel_cache, self.pos)

    def draw_weapon_panel(self, screen: pygame.Surface, wdata: dict) -> None:
        """Draw separate weapon debug panel anchored to the top-right corner."""
        if not self.show_weapon:
            return
        now = time.monotonic()
        if (
            self._weapon_panel_cache is None
            or now - self._last_weapon_refresh >= self.refresh_interval
        ):
            self._weapon_panel_cache = self._render_lines_panel(
                self._build_weapon_lines(wdata)
            )
            self._last_weapon_refresh = now
        x = screen.get_width() - self._weapon_panel_cache.get_width() - self.pos[0]
        screen.blit(self._weapon_panel_cache, (max(self.pos[0], x), self.pos[1]))

    def draw_world_guides(
        self,
        world: pygame.Surface,
        platforms: list[pygame.Rect],
        local_rect: pygame.Rect,
        on_ground: bool,
        facing: str,
        dx: float,
        vy: float,
        other_players: list[tuple[str, pygame.Rect]] | None = None,
    ) -> None:
        """Draw collision hitboxes and velocity/facing guides in world coordinates."""
        if not self.show_hitboxes:
            return

        overlay = pygame.Surface(world.get_size(), pygame.SRCALPHA)
        thickness = max(1, round(world.get_height() / 360))
        font_size = max(10, round(world.get_height() / 54))
        font = self._get_world_font(font_size)

        # Platforms
        for idx, rect in enumerate(platforms):
            pygame.draw.rect(overlay, self.PLATFORM_FILL, rect)
            pygame.draw.rect(overlay, self.PLATFORM_BORDER, rect, thickness)
            if rect.width >= 48 and world.get_height() >= 270:
                label = font.render(
                    f"P{idx} {rect.width}x{rect.height}", True, self.PLATFORM_BORDER
                )
                overlay.blit(label, (rect.x + 4, max(0, rect.y - label.get_height() - 1)))

        # Other players
        for cid, rect in other_players or ():
            pygame.draw.rect(overlay, self.OTHER_FILL, rect)
            pygame.draw.rect(overlay, self.OTHER_BORDER, rect, thickness)
            label = font.render(cid, True, self.OTHER_BORDER)
            overlay.blit(label, (rect.x, max(0, rect.y - label.get_height() - 2)))

        # Local player hitbox
        fill = self.LOCAL_GROUND_FILL if on_ground else self.LOCAL_AIR_FILL
        border = self.LOCAL_GROUND_BORDER if on_ground else self.LOCAL_AIR_BORDER
        pygame.draw.rect(overlay, fill, local_rect)
        pygame.draw.rect(overlay, border, local_rect, thickness)

        # Facing tick on the front edge of the hitbox
        mid_y = local_rect.centery
        if facing == "right":
            pygame.draw.line(
                overlay,
                border,
                (local_rect.right, mid_y),
                (local_rect.right + 6 * thickness, mid_y),
                thickness,
            )
        else:
            pygame.draw.line(
                overlay,
                border,
                (local_rect.left, mid_y),
                (local_rect.left - 6 * thickness, mid_y),
                thickness,
            )

        # Velocity vector from center
        if abs(dx) > 0.05 or abs(vy) > 0.05:
            scale = 2.0
            vx_px = max(-80.0, min(80.0, dx * scale))
            vy_px = max(-80.0, min(80.0, vy * scale))
            start = (local_rect.centerx, local_rect.centery)
            end = (int(start[0] + vx_px), int(start[1] + vy_px))
            pygame.draw.line(overlay, self.VELOCITY_COLOR, start, end, thickness)
            pygame.draw.circle(overlay, self.VELOCITY_COLOR, end, max(2, thickness))

        world.blit(overlay, (0, 0))
