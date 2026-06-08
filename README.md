# Hexsweeper

**Hexsweeper** is a custom, premium Minesweeper game built specifically for the **Tildagon Badge** (based on the ESP32-S3 and MicroPython). It features a flat-topped hexagonal grid, custom difficulty settings with auto-scaling sizes, first-click safety protection, a glowing neon cyber-theme design, and physical-button bezel labels.

---

## 🎮 Game Controls

Because the Tildagon badge features 6 physical buttons (A, B, C, D, E, F) arranged in a hexagon around the circular screen, the game maps movement to taps (short release) and actions to holds (long press).

### 🕹️ Cursor Navigation (Short Press & Release < 500ms)
Tapping and releasing a button quickly moves the cursor one step in that direction:
- **A (UP)**: Move UP `(q, r-1)`
- **B (UP-RIGHT)**: Move UP-RIGHT `(q+1, r-1)`
- **C (DOWN-RIGHT)**: Move DOWN-RIGHT `(q+1, r)`
- **D (DOWN)**: Move DOWN `(q, r+1)`
- **E (DOWN-LEFT)**: Move DOWN-LEFT `(q-1, r+1)`
- **F (UP-LEFT)**: Move UP-LEFT `(q-1, r)`

### ⚡ Game Actions (Long Press & Hold >= 500ms)
Holding down a button triggers its action immediately, and suppresses movement on release:
- **Hold C**: **Open (Reveal)** current cell 🔍 (Initial reveal guarantees the clicked cell and all its neighbors are free of mines).
- **Hold B**: **Toggle Flag** 🚩
- **Hold F**: Open **Quit Game Confirmation Overlay** 🛑

### 🎛️ Main Menu Navigation
- **A (UP)** / **D (DOWN)**: Cycle difficulty levels
- **C (CONFIRM)**: Start Game
- **F (CANCEL)**: Minimize App

### 🛑 Quit Game Confirmation Overlay
- **C (CONFIRM)**: Quit current game and return to Main Menu
- **F (CANCEL)**: Close overlay and resume playing

---

## 🛠️ Board Sizing & Difficulty

The hexagon sizes scale dynamically to always fill the 240x240 circular bezel perfectly:
- **Easy**: Radius = 3 (37 tiles, 5 mines, large hexes)
- **Medium**: Radius = 4 (61 tiles, 10 mines, medium hexes)
- **Hard**: Radius = 5 (91 tiles, 18 mines, small hexes)

---

## 📦 Installation & Deployment

To copy Hexsweeper directly onto your connected Tildagon badge using `mpremote`:

1. Ensure you have Python and `mpremote` installed:
   ```bash
   pip install mpremote
   ```

2. Clone this repository:
   ```bash
   git clone https://github.com/hazanjon/Hexsweeper.git
   cd Hexsweeper
   ```

3. Connect the badge to your computer via USB.

4. Create the target app folder on the badge filesystem:
   ```bash
   mpremote fs mkdir /apps/hexsweeper
   ```

5. Copy the files over:
   ```bash
   mpremote cp __init__.py :/apps/hexsweeper/__init__.py
   mpremote cp app.py :/apps/hexsweeper/app.py
   mpremote cp tildagon.toml :/apps/hexsweeper/tildagon.toml
   ```

6. Soft-reset your badge to reload the app launcher:
   ```bash
   mpremote soft-reset
   ```

---

## 📄 License
This project is licensed under the MIT License - see the `tildagon.toml` metadata.
