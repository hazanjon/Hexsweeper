# Hexsweeper
---

## 🎮 Game Controls

Because the Tildagon badge features 6 physical buttons (A, B, C, D, E, F) arranged in a hexagon around the circular screen, the game maps movement to taps (short release) and actions to holds (long press).

### 🕹️ Cursor Navigation
- **A (UP)**: Move UP `(q, r-1)`
- **B (UP-RIGHT)**: Move UP-RIGHT `(q+1, r-1)`
- **C (DOWN-RIGHT)**: Move DOWN-RIGHT `(q+1, r)`
- **D (DOWN)**: Move DOWN `(q, r+1)`
- **E (DOWN-LEFT)**: Move DOWN-LEFT `(q-1, r+1)`
- **F (UP-LEFT)**: Move UP-LEFT `(q-1, r)`
- **Hold C**: **Open (Reveal)** current cell 🔍 (Initial reveal guarantees the clicked cell and all its neighbors are free of mines).
- **Hold B**: **Toggle Flag** 🚩
- **Hold F**: Open **Quit Game Confirmation Overlay** 🛑

---

## 🛠️ Board Sizing & Difficulty

- **Easy**: Radius = 3 (37 tiles, 5 mines)
- **Medium**: Radius = 4 (61 tiles, 10 mines)
- **Hard**: Radius = 5 (91 tiles, 18 mines)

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

6. Reboop!
