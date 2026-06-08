import app
import math
import random
import time
from events.input import BUTTON_TYPES, ButtonDownEvent, ButtonUpEvent, Buttons
from system.eventbus import eventbus

# =============================================================================
# Hex Grid Math & Constants
# =============================================================================
SQRT3 = math.sqrt(3)

def axial_to_pixel(q, r, hex_size):
    """Convert flat-topped hex coordinates (q, r) to screen pixels (x, y)."""
    return (hex_size * 1.5 * q,
            hex_size * (SQRT3 / 2.0 * q + SQRT3 * r))

def hex_distance(q, r):
    """Calculate distance of hex (q, r) from the origin (0, 0)."""
    return (abs(q) + abs(r) + abs(q + r)) // 2

def random_sample(candidates, k):
    """Custom random sample implementation since MicroPython's random lacks sample()."""
    arr = list(candidates)
    n = len(arr)
    for i in range(min(k, n)):
        j = random.randint(i, n - 1)
        arr[i], arr[j] = arr[j], arr[i]
    return arr[:k]

# =============================================================================
# Game States & Difficulties
# =============================================================================
STATE_MENU      = "MENU"
STATE_GAME      = "GAME"
STATE_GAME_OVER = "GAME_OVER"
STATE_WIN       = "WIN"

DIFFICULTIES = [
    {"name": "Easy",   "radius": 3, "hex_size": 18.0, "mines": 5},
    {"name": "Medium", "radius": 4, "hex_size": 14.0, "mines": 10},
    {"name": "Hard",   "radius": 5, "hex_size": 11.5, "mines": 18}
]

# =============================================================================
# Theme Colors (Glowing Cyber theme)
# =============================================================================
COLOR_BG            = (0.02, 0.04, 0.08)  # Deep cyber dark blue
COLOR_GRID          = (0.12, 0.16, 0.28)  # Glowing subtle grid
COLOR_TILE_UNREV    = (0.08, 0.12, 0.22)  # Glassmorphic unrevealed hex fill
COLOR_TILE_UNREV_BD = (0.20, 0.28, 0.45)  # Glassmorphic unrevealed hex border
COLOR_TILE_REVEALED = (0.04, 0.06, 0.10)  # Revealed empty hex background
COLOR_TILE_REV_BD   = (0.08, 0.12, 0.20)  # Revealed empty hex border
COLOR_CURSOR        = (0.15, 0.85, 1.00)  # Neon Cyan cursor
COLOR_FLAG          = (0.95, 0.65, 0.10)  # Glowing Amber/Yellow flag
COLOR_MINE_STANDARD = (0.65, 0.65, 0.70)  # Metallic silver mine
COLOR_MINE_EXPLODED = (1.00, 0.25, 0.15)  # Neon Orange/Red explosion
COLOR_VICTORY_GREEN = (0.25, 0.85, 0.45)  # Emerald green for victory

# Number colors for adjacent mines
NUMBER_COLORS = {
    1: (0.30, 0.60, 1.00),  # Soft Blue
    2: (0.20, 0.80, 0.50),  # Emerald Green
    3: (0.95, 0.30, 0.40),  # Neon Pink/Red
    4: (0.70, 0.40, 0.95),  # Purple
    5: (0.95, 0.60, 0.20),  # Orange
    6: (0.20, 0.80, 0.80)   # Cyan
}

class HexsweeperApp(app.App):
    def __init__(self):
        super().__init__()
        self.button_states = Buttons(self)

        # Game state
        self.state = STATE_MENU
        self.difficulty_idx = 1  # Default to Medium
        
        # Board data
        self.board = {}
        self.cursor = (0, 0)
        self.first_click = True
        
        # Timers / stats
        self.game_start_time = 0
        self.end_time = 0
        self.elapsed_time = 0
        self.flags_placed = 0
        self.explode_tile = None

        # Exit combo and input tracking
        self.button_hold_time = 0.0
        self.last_state_change = 0
        self.latched_buttons = set()

        # Hold to action tracking
        self.button_press_times = {}
        self.button_triggered = {}
        self.quit_overlay = False

        self.BUTTON_MAPPING = {
            "A": "UP",     "B": "RIGHT",   "C": "CONFIRM",
            "D": "DOWN",   "E": "LEFT",    "F": "CANCEL",
            "UP": "UP",    "RIGHT": "RIGHT", "CONFIRM": "CONFIRM",
            "DOWN": "DOWN", "LEFT": "LEFT",  "CANCEL": "CANCEL",
        }

        # Load best times
        self.high_scores = {"Easy": 0.0, "Medium": 0.0, "Hard": 0.0}
        self.load_high_scores()

        # Eventbus connection for both Down and Up actions
        self._on_down = self.handle_button_down
        self._on_up = self.handle_button_up
        eventbus.on(ButtonDownEvent, self._on_down, self)
        eventbus.on(ButtonUpEvent, self._on_up, self)

        self.last_state_change = time.ticks_ms()
        print("HexsweeperApp initialized")

    # -------------------------------------------------------------------------
    # Game Logic Setup
    # -------------------------------------------------------------------------
    def get_difficulty(self):
        return DIFFICULTIES[self.difficulty_idx]

    def init_board(self):
        """Precompute the board grid based on the current difficulty radius."""
        diff = self.get_difficulty()
        radius = diff["radius"]
        
        self.board = {}
        self.cursor = (0, 0)
        self.first_click = True
        self.game_start_time = 0
        self.end_time = 0
        self.elapsed_time = 0
        self.flags_placed = 0
        self.explode_tile = None
        self.quit_overlay = False
        
        # Build all coordinate tiles inside the hexagon radius
        for q in range(-radius, radius + 1):
            for r in range(-radius, radius + 1):
                if hex_distance(q, r) <= radius:
                    self.board[(q, r)] = {
                        "is_mine": False,
                        "is_revealed": False,
                        "is_flagged": False,
                        "adjacent_mines": 0
                    }

    def get_neighbors(self, q, r):
        """Return a list of valid board coordinates neighboring (q, r)."""
        directions = [
            (0, -1),   # UP (A)
            (1, -1),   # UP-RIGHT (B)
            (1, 0),    # DOWN-RIGHT (C)
            (0, 1),    # DOWN (D)
            (-1, 1),   # DOWN-LEFT (E)
            (-1, 0)    # UP-LEFT (F)
        ]
        neighbors = []
        for dq, dr in directions:
            nq, nr = q + dq, r + dr
            if (nq, nr) in self.board:
                neighbors.append((nq, nr))
        return neighbors

    def generate_mines(self, start_q, start_r):
        """Spawn mines on the board. Initial tile and its neighbors are guaranteed safe."""
        diff = self.get_difficulty()
        mines_count = diff["mines"]
        
        # Exclude start tile and its neighbors from mine candidates
        safe_zone = set(self.get_neighbors(start_q, start_r))
        safe_zone.add((start_q, start_r))
        
        candidates = [tile for tile in self.board.keys() if tile not in safe_zone]
        
        # Fallback if safe zone leaves too few spaces
        if len(candidates) < mines_count:
            candidates = [tile for tile in self.board.keys() if tile != (start_q, start_r)]
            
        mine_tiles = random_sample(candidates, min(mines_count, len(candidates)))
        for q, r in mine_tiles:
            self.board[(q, r)]["is_mine"] = True
            
        # Precompute adjacency counts
        for (q, r), tile in self.board.items():
            if tile["is_mine"]:
                continue
            count = 0
            for nq, nr in self.get_neighbors(q, r):
                if self.board[(nq, nr)]["is_mine"]:
                    count += 1
            tile["adjacent_mines"] = count

    # -------------------------------------------------------------------------
    # Player Actions
    # -------------------------------------------------------------------------
    def reveal_tile(self, q, r):
        """Reveal the selected tile. Triggers flood-fill if adjacent count is 0."""
        tile = self.board.get((q, r))
        if not tile or tile["is_revealed"] or tile["is_flagged"]:
            return
            
        # First-click safety protection
        if self.first_click:
            self.first_click = False
            self.generate_mines(q, r)
            self.game_start_time = time.ticks_ms()
            
        tile["is_revealed"] = True
        
        if tile["is_mine"]:
            self.game_over(win=False, explode_tile=(q, r))
            return
            
        if tile["adjacent_mines"] == 0:
            for nq, nr in self.get_neighbors(q, r):
                self.reveal_tile(nq, nr)
                
        self.check_win()

    def toggle_flag(self, q, r):
        """Toggle flagged state of the selected tile."""
        tile = self.board.get((q, r))
        if not tile or tile["is_revealed"]:
            return
            
        tile["is_flagged"] = not tile["is_flagged"]
        self.flags_placed += 1 if tile["is_flagged"] else -1

    def check_win(self):
        """Win condition: all non-mine tiles have been revealed."""
        for tile in self.board.values():
            if not tile["is_mine"] and not tile["is_revealed"]:
                return
        
        self.game_over(win=True)

    def game_over(self, win, explode_tile=None):
        self.end_time = time.ticks_ms()
        self.state = STATE_WIN if win else STATE_GAME_OVER
        self.explode_tile = explode_tile
        self.last_state_change = time.ticks_ms()
        
        # Save score if won
        if win:
            duration = (self.end_time - self.game_start_time) / 1000.0
            diff = self.get_difficulty()
            name = diff["name"]
            best = self.high_scores.get(name, 0.0)
            if best == 0.0 or duration < best:
                self.high_scores[name] = duration
                self.save_high_scores()

    # -------------------------------------------------------------------------
    # Game Loop / Updates
    # -------------------------------------------------------------------------
    def handle_button_down(self, event):
        # Resolve to physical button name
        name = event.button.name
        physical_names = {
            "UP": "A", "RIGHT": "B", "CONFIRM": "C",
            "DOWN": "D", "LEFT": "E", "CANCEL": "F",
            "A": "A", "B": "B", "C": "C", "D": "D", "E": "E", "F": "F"
        }
        phys = physical_names.get(name, name)
        
        if phys not in self.button_press_times:
            self.button_press_times[phys] = time.ticks_ms()
            self.button_triggered[phys] = False

    def handle_button_up(self, event):
        name = event.button.name
        physical_names = {
            "UP": "A", "RIGHT": "B", "CONFIRM": "C",
            "DOWN": "D", "LEFT": "E", "CANCEL": "F",
            "A": "A", "B": "B", "C": "C", "D": "D", "E": "E", "F": "F"
        }
        phys = physical_names.get(name, name)
        
        start_time = self.button_press_times.pop(phys, None)
        triggered = self.button_triggered.pop(phys, False)
        
        # If released before triggering hold action, queue a tap (movement)
        if start_time is not None and not triggered:
            self.latched_buttons.add(phys)

    def _handle_long_press(self, phys):
        """Execute action for long presses."""
        if self.state == STATE_GAME:
            if self.quit_overlay:
                return
            cq, cr = self.cursor
            if phys == "C":   # Hold C -> Reveal
                self.reveal_tile(cq, cr)
            elif phys == "B": # Hold B -> Toggle Flag
                self.toggle_flag(cq, cr)
            elif phys == "F": # Hold F -> Quit overlay
                self.quit_overlay = True
                self.latched_buttons.clear()

    def _check_exit_combo(self, delta):
        pair1 = self.button_states.get(BUTTON_TYPES["UP"]) and self.button_states.get(BUTTON_TYPES["DOWN"])
        pair2 = self.button_states.get(BUTTON_TYPES["RIGHT"]) and self.button_states.get(BUTTON_TYPES["LEFT"])
        pair3 = self.button_states.get(BUTTON_TYPES["CONFIRM"]) and self.button_states.get(BUTTON_TYPES["CANCEL"])
        
        if pair1 or pair2 or pair3:
            self.button_hold_time += delta
            if self.button_hold_time > 2000.0:
                self.button_hold_time = 0.0
                return True
        else:
            self.button_hold_time = 0.0
        return False

    def update(self, delta):
        # Prevent stuck button latching when focus is regained
        curr_focused = getattr(self, "_focused", True)
        was_unfocused = not getattr(self, "prev_focused", True)
        self.prev_focused = curr_focused
        if curr_focused and was_unfocused:
            self.button_states.clear()
            self.latched_buttons.clear()
            self.button_press_times.clear()
            self.button_triggered.clear()
            self.last_state_change = time.ticks_ms()

        # Exit combo back to menu
        if self._check_exit_combo(delta):
            self.state = STATE_MENU
            self.quit_overlay = False
            self.last_state_change = time.ticks_ms()
            return True

        # Process long-presses during hold
        now = time.ticks_ms()
        for phys in list(self.button_press_times.keys()):
            if not self.button_triggered.get(phys, False):
                duration = time.ticks_diff(now, self.button_press_times[phys])
                if duration >= 500:
                    self.button_triggered[phys] = True
                    self._handle_long_press(phys)

        # Capture and clear latches (taps)
        captured_latch = self.latched_buttons.copy()
        self.latched_buttons.clear()

        # Quit Overlay Input Handling
        if self.state == STATE_GAME and self.quit_overlay:
            if "C" in captured_latch:
                self.state = STATE_MENU
                self.quit_overlay = False
                self.last_state_change = time.ticks_ms()
            elif "F" in captured_latch:
                self.quit_overlay = False
            return True

        # Update Timer during gameplay
        if self.state == STATE_GAME and not self.first_click:
            self.elapsed_time = (time.ticks_ms() - self.game_start_time) // 1000

        # State Machine Inputs
        if self.state == STATE_MENU:
            if "C" in captured_latch:
                self.init_board()
                self.state = STATE_GAME
                self.last_state_change = time.ticks_ms()
            elif "F" in captured_latch:
                if time.ticks_ms() - self.last_state_change > 500:
                    self.minimise()
            elif "A" in captured_latch or "D" in captured_latch:
                # Cycle difficulty using UP (A) / DOWN (D)
                direction = -1 if "A" in captured_latch else 1
                self.difficulty_idx = (self.difficulty_idx + direction) % len(DIFFICULTIES)

        elif self.state == STATE_GAME:
            cq, cr = self.cursor
            moved = False
            
            if "A" in captured_latch:      # UP
                nq, nr = cq, cr - 1
                moved = True
            elif "D" in captured_latch:  # DOWN
                nq, nr = cq, cr + 1
                moved = True
            elif "B" in captured_latch:  # UP-RIGHT
                nq, nr = cq + 1, cr - 1
                moved = True
            elif "E" in captured_latch:  # DOWN-LEFT
                nq, nr = cq - 1, cr + 1
                moved = True
            elif "C" in captured_latch:  # DOWN-RIGHT
                nq, nr = cq + 1, cr
                moved = True
            elif "F" in captured_latch:  # UP-LEFT
                nq, nr = cq - 1, cr
                moved = True
                
            if moved and (nq, nr) in self.board:
                self.cursor = (nq, nr)

        elif self.state in (STATE_GAME_OVER, STATE_WIN):
            if "C" in captured_latch:
                self.init_board()
                self.state = STATE_GAME
                self.last_state_change = time.ticks_ms()
            elif "F" in captured_latch:
                self.state = STATE_MENU
                self.last_state_change = time.ticks_ms()

        return True

    # -------------------------------------------------------------------------
    # Render / Draw Logic
    # -------------------------------------------------------------------------
    def draw(self, ctx):
        ctx.save()
        
        # Fill base background (Deep cyber dark blue)
        ctx.rgb(COLOR_BG[0], COLOR_BG[1], COLOR_BG[2]).rectangle(-120, -120, 240, 240).fill()

        # Render states
        if self.state == STATE_MENU:
            self._draw_menu(ctx)
        elif self.state == STATE_GAME:
            self._draw_game(ctx)
        elif self.state == STATE_GAME_OVER:
            self._draw_game_over(ctx)
        elif self.state == STATE_WIN:
            self._draw_win(ctx)

        # Draw a beautiful cyber bezel framing the round screen
        ctx.rgb(COLOR_GRID[0], COLOR_GRID[1], COLOR_GRID[2])
        ctx.line_width = 1.5
        ctx.begin_path()
        ctx.arc(0, 0, 119, 0, 2 * math.pi, True)
        ctx.stroke()

        ctx.restore()

    def _draw_menu(self, ctx):
        ctx.text_align = ctx.CENTER
        
        # Pulsing logo scale
        pulse = math.sin(time.ticks_ms() * 0.003) * 1.5
        
        ctx.font_size = 22
        # Title shadow/glow effect
        ctx.rgb(0.0, 0.4, 0.6).move_to(0, -43 + pulse).text("HEXSWEEPER")
        ctx.rgb(COLOR_CURSOR[0], COLOR_CURSOR[1], COLOR_CURSOR[2]).move_to(0, -45 + pulse).text("HEXSWEEPER")
        
        ctx.font_size = 13
        ctx.rgb(0.5, 0.6, 0.8).move_to(0, -15).text("Select Difficulty:")
        
        # Render difficulties list
        for idx, diff in enumerate(DIFFICULTIES):
            y_pos = 10 + idx * 18
            if idx == self.difficulty_idx:
                # Highlight selected difficulty
                ctx.rgb(COLOR_CURSOR[0], COLOR_CURSOR[1], COLOR_CURSOR[2])
                ctx.font_size = 14
                selector = "> " + diff["name"] + " <"
                ctx.move_to(0, y_pos).text(selector)
            else:
                ctx.rgb(0.4, 0.5, 0.6)
                ctx.font_size = 12
                ctx.move_to(0, y_pos).text(diff["name"])

        # Show best time for highlighted difficulty at a dedicated location
        current_diff = self.get_difficulty()
        best = self.high_scores.get(current_diff["name"], 0.0)
        ctx.font_size = 11
        ctx.rgb(0.5, 0.7, 0.9)
        if best > 0.0:
            ctx.move_to(0, 68).text(f"Best Time: {best:.1f}s")
        else:
            ctx.move_to(0, 68).text("Best Time: --")

        # Control prompts at the bottom
        ctx.font_size = 9
        ctx.rgb(0.4, 0.5, 0.6)
        ctx.move_to(0, 85).text("A / D: Choose   C: Start")
        ctx.move_to(0, 95).text("F: Minimize")

    def _draw_game(self, ctx):
        self._draw_stats(ctx)
        self._draw_hex_grid(ctx)
        self._draw_edge_labels(ctx)
        
        if self.quit_overlay:
            self._draw_quit_overlay(ctx)

    def _draw_quit_overlay(self, ctx):
        """Draw a beautiful overlay confirmation modal to quit back to menu."""
        # Draw a semi-transparent black overlay
        ctx.rgba(0.0, 0.0, 0.0, 0.8).rectangle(-120, -120, 240, 240).fill()
        
        ctx.save()
        ctx.text_align = ctx.CENTER
        
        # Border
        ctx.rgb(COLOR_GRID[0], COLOR_GRID[1], COLOR_GRID[2])
        ctx.line_width = 1.5
        ctx.begin_path()
        ctx.arc(0, 0, 75, 0, 2 * math.pi, True)
        ctx.stroke()
        
        # Card body
        ctx.rgba(COLOR_BG[0], COLOR_BG[1], COLOR_BG[2], 0.95)
        ctx.begin_path()
        ctx.arc(0, 0, 74, 0, 2 * math.pi, True)
        ctx.fill()
        
        # Text prompts
        ctx.font_size = 13
        ctx.rgb(1.0, 0.3, 0.2)
        ctx.move_to(0, -18).text("QUIT GAME?")
        
        ctx.font_size = 10
        ctx.rgb(1.0, 1.0, 1.0)
        ctx.move_to(0, 12).text("C: Confirm (Quit)")
        ctx.move_to(0, 27).text("F: Cancel (Resume)")
        
        ctx.restore()

    def _draw_game_over(self, ctx):
        self._draw_hex_grid(ctx)
        
        # Transparent dark overlay
        ctx.rgba(0, 0, 0, 0.7).rectangle(-120, -120, 240, 240).fill()
        
        ctx.text_align = ctx.CENTER
        ctx.font_size = 24
        shake = math.sin(time.ticks_ms() * 0.05) * 1.0
        
        ctx.rgb(COLOR_MINE_EXPLODED[0], COLOR_MINE_EXPLODED[1], COLOR_MINE_EXPLODED[2])
        ctx.move_to(shake, -30).text("KABOOM!")
        
        ctx.rgb(1.0, 1.0, 1.0)
        ctx.font_size = 14
        ctx.move_to(0, 5).text("Game Over")
        
        ctx.font_size = 11
        ctx.rgb(0.6, 0.7, 0.8)
        ctx.move_to(0, 35).text(f"Mines cleared: {self._get_cleared_mines_count()}")
        ctx.move_to(0, 50).text(f"Time: {self.elapsed_time}s")
        
        ctx.font_size = 10
        ctx.rgb(COLOR_CURSOR[0], COLOR_CURSOR[1], COLOR_CURSOR[2])
        ctx.move_to(0, 75).text("C: Play Again")
        ctx.rgb(0.5, 0.6, 0.7)
        ctx.move_to(0, 90).text("F: Main Menu")

    def _draw_win(self, ctx):
        self._draw_hex_grid(ctx)
        
        # Transparent overlay
        ctx.rgba(0, 0, 0, 0.75).rectangle(-120, -120, 240, 240).fill()
        
        ctx.text_align = ctx.CENTER
        
        pulse = math.sin(time.ticks_ms() * 0.005) * 1.5
        ctx.font_size = 24
        ctx.rgb(COLOR_VICTORY_GREEN[0], COLOR_VICTORY_GREEN[1], COLOR_VICTORY_GREEN[2])
        ctx.move_to(0, -30 + pulse).text("VICTORY!")
        
        duration = (self.end_time - self.game_start_time) / 1000.0
        ctx.rgb(1.0, 1.0, 1.0)
        ctx.font_size = 13
        ctx.move_to(0, 5).text(f"Time: {duration:.1f} seconds")
        
        diff = self.get_difficulty()
        is_new_record = (self.high_scores.get(diff["name"], 0.0) == duration)
        if is_new_record:
            ctx.font_size = 11
            ctx.rgb(COLOR_FLAG[0], COLOR_FLAG[1], COLOR_FLAG[2])
            ctx.move_to(0, 22).text("★ NEW BEST TIME ★")
            
        ctx.font_size = 10
        ctx.rgb(COLOR_CURSOR[0], COLOR_CURSOR[1], COLOR_CURSOR[2])
        ctx.move_to(0, 75).text("C: Play Again")
        ctx.rgb(0.5, 0.6, 0.7)
        ctx.move_to(0, 90).text("F: Main Menu")

    # -------------------------------------------------------------------------
    # Sub-Drawing Helpers
    # -------------------------------------------------------------------------
    def _draw_stats(self, ctx):
        """Render remaining mines, elapsed timer, and current actions at the top/bottom."""
        ctx.save()
        ctx.text_align = ctx.CENTER
        ctx.font_size = 10
        
        # Top Header stats
        diff = self.get_difficulty()
        rem_mines = max(0, diff["mines"] - self.flags_placed)
        
        ctx.rgb(0.5, 0.7, 0.9)
        ctx.move_to(-45, -92).text(f"🚩 {rem_mines}")
        
        # Draw central timer
        ctx.rgb(1, 1, 1)
        mins = self.elapsed_time // 60
        secs = self.elapsed_time % 60
        ctx.move_to(0, -92).text(f"{mins:02d}:{secs:02d}")
        
        ctx.restore()

    def _draw_edge_labels(self, ctx):
        """Draw small helper indicators on the circle bezel mapping physical buttons to actions."""
        ctx.save()
        ctx.font_size = 8
        ctx.text_align = ctx.CENTER
        
        # B button (UP-RIGHT + HOLD FLAG) at 2 o'clock
        ctx.rgb(COLOR_FLAG[0], COLOR_FLAG[1], COLOR_FLAG[2])
        ctx.move_to(82, -54).text("↗ 🚩")
        
        # C button (DOWN-RIGHT + HOLD OPEN) at 4 o'clock
        ctx.rgb(COLOR_CURSOR[0], COLOR_CURSOR[1], COLOR_CURSOR[2])
        ctx.move_to(82, 62).text("↘ 🔍")
        
        # F button (UP-LEFT + HOLD QUIT) at 10 o'clock
        ctx.rgb(COLOR_MINE_EXPLODED[0], COLOR_MINE_EXPLODED[1], COLOR_MINE_EXPLODED[2])
        ctx.move_to(-82, -54).text("↖ 🛑")
        
        ctx.restore()

    def _draw_hex_grid(self, ctx):
        """Draw board tiles using a layered painter's algorithm to ensure border overlap consistency."""
        diff = self.get_difficulty()
        size = diff["hex_size"]
        
        # Precompute hex offsets to draw polygon
        offsets = [
            (size * math.cos(math.radians(60 * i)),
             size * math.sin(math.radians(60 * i)))
            for i in range(6)
        ]
        
        # Helper to draw path
        def path_hex(hx, hy):
            ctx.begin_path()
            ctx.move_to(hx + offsets[0][0], hy + offsets[0][1])
            for i in range(1, 6):
                ctx.line_to(hx + offsets[i][0], hy + offsets[i][1])
            ctx.close_path()

        # Group tiles by revealed status to render in layers
        revealed_tiles = []
        unrevealed_tiles = []
        for (q, r), tile in self.board.items():
            tx, ty = axial_to_pixel(q, r, size)
            if tile["is_revealed"]:
                revealed_tiles.append(((q, r), tile, tx, ty))
            else:
                unrevealed_tiles.append(((q, r), tile, tx, ty))

        # Layer 1: Fill revealed backgrounds
        ctx.rgb(COLOR_TILE_REVEALED[0], COLOR_TILE_REVEALED[1], COLOR_TILE_REVEALED[2])
        for coord, tile, tx, ty in revealed_tiles:
            path_hex(tx, ty)
            ctx.fill()

        # Layer 2: Fill unrevealed backgrounds
        ctx.rgb(COLOR_TILE_UNREV[0], COLOR_TILE_UNREV[1], COLOR_TILE_UNREV[2])
        for coord, tile, tx, ty in unrevealed_tiles:
            path_hex(tx, ty)
            ctx.fill()

        # Layer 3: Stroke revealed borders
        ctx.rgb(COLOR_TILE_REV_BD[0], COLOR_TILE_REV_BD[1], COLOR_TILE_REV_BD[2])
        for coord, tile, tx, ty in revealed_tiles:
            path_hex(tx, ty)
            ctx.stroke()

        # Layer 4: Stroke unrevealed borders (draws cleanly on top of revealed borders)
        ctx.rgb(COLOR_TILE_UNREV_BD[0], COLOR_TILE_UNREV_BD[1], COLOR_TILE_UNREV_BD[2])
        for coord, tile, tx, ty in unrevealed_tiles:
            path_hex(tx, ty)
            ctx.stroke()

        # Layer 5: Draw contents (numbers, flags, mines)
        for coord, tile, tx, ty in revealed_tiles:
            if tile["is_mine"]:
                is_expl = (self.explode_tile == coord)
                self._draw_mine_symbol(ctx, tx, ty, size, is_exploded=is_expl)
            elif tile["adjacent_mines"] > 0:
                num = tile["adjacent_mines"]
                col = NUMBER_COLORS.get(num, (1.0, 1.0, 1.0))
                ctx.rgb(col[0], col[1], col[2])
                ctx.font_size = int(size * 1.0)
                ctx.text_align = ctx.CENTER
                ctx.move_to(tx, ty + size * 0.35)
                ctx.text(str(num))

        for coord, tile, tx, ty in unrevealed_tiles:
            if tile["is_flagged"]:
                is_win = (self.state == STATE_WIN)
                self._draw_flag_symbol(ctx, tx, ty, size, is_win=is_win)
            elif self.state == STATE_GAME_OVER and tile["is_mine"]:
                self._draw_mine_symbol(ctx, tx, ty, size, is_exploded=False)

        # Layer 6: Draw Cursor
        cq, cr = self.cursor
        cx, cy = axial_to_pixel(cq, cr, size)
        
        # Soft glowing breathing pulse animation for the cursor
        pulse = math.sin(time.ticks_ms() * 0.005) * 1.2
        c_offsets = [
            ((size + pulse) * math.cos(math.radians(60 * i)),
             ((size + pulse) * math.sin(math.radians(60 * i)))
            ) for i in range(6)
        ]
        
        ctx.rgb(COLOR_CURSOR[0], COLOR_CURSOR[1], COLOR_CURSOR[2])
        ctx.line_width = 2.0
        ctx.begin_path()
        ctx.move_to(cx + c_offsets[0][0], cy + c_offsets[0][1])
        for i in range(1, 6):
            ctx.line_to(cx + c_offsets[i][0], cy + c_offsets[i][1])
        ctx.close_path().stroke()
        ctx.line_width = 1.0

    def _draw_flag_symbol(self, ctx, x, y, size, is_win):
        if is_win:
            ctx.rgb(COLOR_VICTORY_GREEN[0], COLOR_VICTORY_GREEN[1], COLOR_VICTORY_GREEN[2])
        else:
            ctx.rgb(COLOR_FLAG[0], COLOR_FLAG[1], COLOR_FLAG[2])
            
        ctx.line_width = 1.5
        ctx.begin_path()
        # Pole
        ctx.move_to(x - size * 0.1, y + size * 0.4)
        ctx.line_to(x - size * 0.1, y - size * 0.4)
        # Flag triangle
        ctx.line_to(x + size * 0.35, y - size * 0.15)
        ctx.line_to(x - size * 0.1, y + size * 0.1)
        ctx.close_path()
        ctx.fill()
        ctx.line_width = 1.0

    def _draw_mine_symbol(self, ctx, x, y, size, is_exploded):
        if is_exploded:
            ctx.rgb(COLOR_MINE_EXPLODED[0], COLOR_MINE_EXPLODED[1], COLOR_MINE_EXPLODED[2])
            ctx.rgba(COLOR_MINE_EXPLODED[0], COLOR_MINE_EXPLODED[1], COLOR_MINE_EXPLODED[2], 0.25)
            ctx.begin_path()
            ctx.arc(x, y, size * 0.7, 0, 2 * math.pi, True)
            ctx.fill()
            ctx.rgb(COLOR_MINE_EXPLODED[0], COLOR_MINE_EXPLODED[1], COLOR_MINE_EXPLODED[2])
        else:
            ctx.rgb(COLOR_MINE_STANDARD[0], COLOR_MINE_STANDARD[1], COLOR_MINE_STANDARD[2])
            
        ctx.begin_path()
        ctx.arc(x, y, size * 0.25, 0, 2 * math.pi, True)
        ctx.fill()
        
        ctx.line_width = 1.5
        for i in range(6):
            angle = math.radians(60 * i)
            sx = x + math.cos(angle) * (size * 0.2)
            sy = y + math.sin(angle) * (size * 0.2)
            ex = x + math.cos(angle) * (size * 0.45)
            ey = y + math.sin(angle) * (size * 0.45)
            ctx.begin_path()
            ctx.move_to(sx, sy)
            ctx.line_to(ex, ey)
            ctx.stroke()
        ctx.line_width = 1.0

    # -------------------------------------------------------------------------
    # Helper Statistics & Persistence
    # -------------------------------------------------------------------------
    def _get_cleared_mines_count(self):
        """Count how many mines were correctly flagged."""
        count = 0
        for tile in self.board.values():
            if tile["is_mine"] and tile["is_flagged"]:
                count += 1
        return count

    def load_high_scores(self):
        for path in ["/apps/hexsweeper/best_times.json", "best_times.json"]:
            try:
                import json
                with open(path, "r") as f:
                    data = json.load(f)
                    for k in self.high_scores:
                        if k in data:
                            self.high_scores[k] = float(data[k])
                break
            except Exception:
                continue

    def save_high_scores(self):
        import json
        try:
            import os
            os.mkdir("/apps")
        except Exception:
            pass
        try:
            import os
            os.mkdir("/apps/hexsweeper")
        except Exception:
            pass

        for path in ["/apps/hexsweeper/best_times.json", "best_times.json"]:
            try:
                with open(path, "w") as f:
                    json.dump(self.high_scores, f)
                break
            except Exception:
                continue

__app_export__ = HexsweeperApp
