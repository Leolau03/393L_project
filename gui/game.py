import serial
import json
import tkinter as tk
from tkinter import messagebox, Canvas
import random 

# --- CONFIGURATION ---
MOCK_MODE = False # Set to False when you connect the Arduino
ARDUINO_PORT = '/dev/cu.usbserial-210'
BAUD_RATE = 115200

# Grid layout settings
BOX_SIZE = 70
COLS = 10
ROWS = 6
OFFSET_X = 50
OFFSET_Y = 20
ROW_PADDING = 20

# Special Squares matching your Arduino code
SPECIAL_SQUARES = {
    10: ("#F1C40F", "SWITCH"), # Gold
    15: ("#2ECC71", "+ 2"),    # Green
    20: ("#3498DB", "FAST"),   # Blue
    25: ("#E74C3C", "- 2"),    # Red
    30: ("#9B59B6", "SLOW")    # Purple
}

class BoardGameGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Hardware Dice Board Game")
        self.root.geometry("800x800") 
        self.root.configure(bg="#2C3E50")

        # --- CONNECTION OR MOCK SETUP ---
        if not MOCK_MODE:
            try:
                self.ser = serial.Serial(ARDUINO_PORT, BAUD_RATE, timeout=0.1)
            except Exception as e:
                messagebox.showerror("Connection Error", f"Could not open port {ARDUINO_PORT}.\n{e}")
                self.root.destroy(); return
        else:
            self.mock_init_state()

        # ==========================================
        # GRAPHICAL CANVAS AREA
        # ==========================================
        self.canvas = Canvas(root, width=800, height=580, bg="#2C3E50", highlightthickness=0)
        self.canvas.pack(pady=(10, 0))

        # Draw the dynamic snake board
        self.draw_board()

        # Draw the tokens at Square 0
        # Passing player_num (1 or 2) applies the visual offset
        self.p1_token = self.draw_token(0, 15, "#E74C3C", "P1", player_num=1) 
        self.p2_token = self.draw_token(0, 15, "#2ECC71", "P2", player_num=2)

        # ==========================================
        # DIGITAL SCOREBOARD & TEXT UI
        # ==========================================
        self.ui_container = tk.Frame(root, bg="#2C3E50")
        self.ui_container.pack(fill=tk.BOTH, expand=True, padx=20, pady=5)

        if MOCK_MODE:
            tk.Label(self.ui_container, text="[ MOCK TESTING MODE ACTIVE ]", font=("Helvetica", 10, "bold"), bg="#2C3E50", fg="#E74C3C").pack()

        self.game_time_label = tk.Label(self.ui_container, text="Match Time: 0.00s", font=("Helvetica", 12), bg="#2C3E50", fg="#BDC3C7")
        self.game_time_label.pack()

        self.status_label = tk.Label(self.ui_container, text="Waiting for first roll...", font=("Helvetica", 14), bg="#2C3E50", fg="#F1C40F")
        self.status_label.pack(pady=5)
        
        self.turn_time_label = tk.Label(self.ui_container, text="", font=("Helvetica", 10, "italic"), bg="#2C3E50", fg="#95A5A6")
        self.turn_time_label.pack()

        self.event_label = tk.Label(self.ui_container, text="", font=("Helvetica", 16, "bold"), bg="#2C3E50", fg="#E67E22")
        self.event_label.pack(pady=5)

        # New Label for Live Dice Rolling
        self.live_dice_label = tk.Label(self.ui_container, text="[ 0 ]", font=("Helvetica", 30, "bold"), bg="#2C3E50", fg="#ECF0F1")
        self.live_dice_label.pack(pady=10)

        # Player Frames Container
        self.players_container = tk.Frame(self.ui_container, bg="#2C3E50")
        self.players_container.pack(fill=tk.BOTH, expand=True, pady=5)

        # Player 1 Frame
        self.p1_frame = tk.Frame(self.players_container, bg="#E74C3C", bd=5, relief=tk.RAISED)
        self.p1_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=10)
        self.p1_title = tk.Label(self.p1_frame, text="PLAYER 1", font=("Helvetica", 16, "bold"), bg="#E74C3C", fg="white")
        self.p1_title.pack(pady=(5, 0))
        self.p1_score = tk.Label(self.p1_frame, text="Square: 0", font=("Helvetica", 20, "bold"), bg="#E74C3C", fg="white")
        self.p1_score.pack(pady=5)
        self.p1_time = tk.Label(self.p1_frame, text="Total Time: 0.00s", font=("Helvetica", 10), bg="#E74C3C", fg="white")
        self.p1_time.pack(pady=(0, 5))

        # Player 2 Frame
        self.p2_frame = tk.Frame(self.players_container, bg="#3498DB", bd=5, relief=tk.RAISED)
        self.p2_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=10)
        self.p2_title = tk.Label(self.p2_frame, text="PLAYER 2", font=("Helvetica", 16, "bold"), bg="#3498DB", fg="white")
        self.p2_title.pack(pady=(5, 0))
        self.p2_score = tk.Label(self.p2_frame, text="Square: 0", font=("Helvetica", 20, "bold"), bg="#3498DB", fg="white")
        self.p2_score.pack(pady=5)
        self.p2_time = tk.Label(self.p2_frame, text="Total Time: 0.00s", font=("Helvetica", 10), bg="#3498DB", fg="white")
        self.p2_time.pack(pady=(0, 5))

        # Start the loops
        if MOCK_MODE: self.root.after(1000, self.generate_mock_roll)
        else: self.read_serial()

    # ==========================================
    # GRAPHICS & MATH ENGINES
    # ==========================================
    def get_square_coords(self, pos):
        """Calculates the (X, Y) center point of any square on the snaking grid"""
        if pos > 50: pos = 50 # Cap at finish line
        if pos < 0: pos = 0
        
        row = pos // COLS
        # Alternate left-to-right and right-to-left based on even/odd rows
        if row % 2 == 0:
            col = pos % COLS
        else:
            col = (COLS - 1) - (pos % COLS) 

        x = OFFSET_X + (col * BOX_SIZE) + (BOX_SIZE // 2)
        # UPDATED: Added ROW_PADDING to the row multiplier
        y = OFFSET_Y + (row * (BOX_SIZE + ROW_PADDING)) + (BOX_SIZE // 2) 
        
        return x, y

    def draw_board(self):
        """Generates the 0-50 square grid dynamically"""
        for i in range(51):
            x, y = self.get_square_coords(i)
            
            # Determine box colors (Highlight special squares)
            bg_color = "#ECF0F1" # Default light gray
            text_color = "#2C3E50"
            sub_text = ""
            
            if i in SPECIAL_SQUARES:
                bg_color = SPECIAL_SQUARES[i][0]
                text_color = "white"
                sub_text = SPECIAL_SQUARES[i][1]
            elif i == 0 or i == 50:
                bg_color = "#95A5A6" # Darker gray for Start/Finish
                text_color = "white"
                if i == 50: sub_text = "FINISH"

            # Draw the square
            x0, y0 = x - (BOX_SIZE//2), y - (BOX_SIZE//2)
            x1, y1 = x + (BOX_SIZE//2), y + (BOX_SIZE//2)
            self.canvas.create_rectangle(x0, y0, x1, y1, fill=bg_color, outline="#7F8C8D", width=2)
            
            # Draw the square number
            self.canvas.create_text(x, y - 10, text=str(i), fill=text_color, font=("Helvetica", 14, "bold"))
            
            # Draw sub-text for special squares
            if sub_text:
                self.canvas.create_text(x, y + 15, text=sub_text, fill=text_color, font=("Helvetica", 8, "bold"))

    def draw_token(self, pos, r, color, label, player_num):
        """Draws a player token and offsets it so P1 and P2 don't overlap"""
        target_x, target_y = self.get_square_coords(pos)
        
        # Offset P1 slightly left, P2 slightly right
        x_shift = -10 if player_num == 1 else 10
        target_x += x_shift

        x0, y0 = target_x - r, target_y - r
        x1, y1 = target_x + r, target_y + r
        
        circle = self.canvas.create_oval(x0, y0, x1, y1, fill=color, outline="white", width=2)
        text = self.canvas.create_text(target_x, target_y, text=label, fill="white", font=("Helvetica", 10, "bold"))
        
        return circle, text 

    def move_token(self, token_handles, pos, player_num):
        """Animates a token to its new square"""
        target_x, target_y = self.get_square_coords(pos)
        
        # Apply the same visual offset logic
        x_shift = -10 if player_num == 1 else 10
        target_x += x_shift
        
        # Find current position
        current_circle_coords = self.canvas.coords(token_handles[0])
        current_x = (current_circle_coords[0] + current_circle_coords[2]) / 2
        current_y = (current_circle_coords[1] + current_circle_coords[3]) / 2
        
        # Calculate pixel difference and move
        dx = target_x - current_x
        dy = target_y - current_y
        
        self.canvas.move(token_handles[0], dx, dy)
        self.canvas.move(token_handles[1], dx, dy)

    # ==========================================
    # LOGIC ENGINES (MOCK & LIVE)
    # ==========================================
    def mock_init_state(self):
        self.mock_player = 1
        self.mock_p1_pos = 0; self.mock_p2_pos = 0
        self.mock_p1_time = 0.0; self.mock_p2_time = 0.0
        self.mock_game_time = 0.0
        self.mock_game_over = 0

    def generate_mock_roll(self):
        if self.mock_game_over: return
        roll = random.randint(-1, 6)
        dice = random.choice(["LFSR", "Linear"])
        turn_time = round(random.uniform(1.0, 3.5), 2)
        self.mock_game_time = round(self.mock_game_time + turn_time, 2)

        event = "None"
        # Force a random player to land on a special square occasionally to test events
        if random.random() < 0.15:
            forced_pos = random.choice(list(SPECIAL_SQUARES.keys()))
            roll = forced_pos - (self.mock_p1_pos if self.mock_player == 1 else self.mock_p2_pos)
            event = f"Landed on Square {forced_pos} Event!"

        if self.mock_player == 1:
            self.mock_p1_time = round(self.mock_p1_time + turn_time, 2)
            self.mock_p1_pos = max(0, min(50, self.mock_p1_pos + roll))
            if self.mock_p1_pos >= 50: self.mock_game_over = 1
        else:
            self.mock_p2_time = round(self.mock_p2_time + turn_time, 2)
            self.mock_p2_pos = max(0, min(50, self.mock_p2_pos + roll))
            if self.mock_p2_pos >= 50: self.mock_game_over = 1

        mock_data = {
            "player": self.mock_player, "roll": roll, "dice": dice,
            "p1_pos": self.mock_p1_pos, "p2_pos": self.mock_p2_pos,
            "p1_time": self.mock_p1_time, "p2_time": self.mock_p2_time,
            "turn_time": turn_time, "game_time": self.mock_game_time,
            "event": event, "game_over": self.mock_game_over
        }
        self.update_gui(mock_data)

        if not self.mock_game_over:
            self.mock_player = 2 if self.mock_player == 1 else 1
            self.root.after(1500, self.generate_mock_roll) 

    def read_serial(self):
        if self.ser.in_waiting > 0:
            try:
                raw_data = self.ser.readline().decode('utf-8').strip()
                if raw_data.startswith("{") and raw_data.endswith("}"):
                    data = json.loads(raw_data)
                    
                    # Sort the JSON traffic
                    if "live_roll" in data:
                        # It's just a fast live update!
                        roll_val = data['live_roll']
                        display_str = f"+{roll_val}" if roll_val > 0 else str(roll_val)
                        self.live_dice_label.config(text=f"[ {display_str} ]")
                    else:
                        # It's a full game turn update!
                        self.update_gui(data)
                        
            except Exception as e: pass
        self.root.after(20, self.read_serial) # Lower this to 20ms to keep up with the fast data stream

    # ==========================================
    # MASTER GUI UPDATER
    # ==========================================
    # ==========================================
    # MASTER GUI UPDATER
    # ==========================================
    def update_gui(self, data):
        # 1. Update Score and Time Labels
        self.p1_score.config(text=f"Square: {data['p1_pos']}")
        self.p2_score.config(text=f"Square: {data['p2_pos']}")
        self.p1_time.config(text=f"Total Time: {data['p1_time']}s")
        self.p2_time.config(text=f"Total Time: {data['p2_time']}s")

        self.game_time_label.config(text=f"Match Time: {data['game_time']}s")
        self.turn_time_label.config(text=f"(That turn took {data['turn_time']}s)")

        # 2. Update BOTH physical tokens every time
        # This fixes the bug where Player 2's token gets left behind on a Reset
        self.move_token(self.p1_token, data['p1_pos'], player_num=1)
        self.move_token(self.p2_token, data['p2_pos'], player_num=2)

        # 3. Dynamic Status Label (Handle Reset & Rolls)
        if data['event'] == "Game Reset via Button!":
            self.status_label.config(text="Game Reset! Waiting for first roll...", fg="#F1C40F")
        elif data['event'] != "Game Ended Early!":
            roll_str = f"+{data['roll']}" if data['roll'] > 0 else str(data['roll'])
            status_text = f"Player {data['player']} rolled a {roll_str} using {data['dice']} Dice"
            self.status_label.config(text=status_text, fg="#F1C40F")

        # 4. Highlight Active Player (Only if game is active)
        next_player = 2 if data['player'] == 1 else 1
        
        if next_player == 1 and data['game_over'] == 0:
            self.p1_frame.config(bg="#C0392B"); self.p1_title.config(bg="#C0392B")
            self.p1_score.config(bg="#C0392B"); self.p1_time.config(bg="#C0392B")
            self.p2_frame.config(bg="#3498DB"); self.p2_title.config(bg="#3498DB")
            self.p2_score.config(bg="#3498DB"); self.p2_time.config(bg="#3498DB")
        elif next_player == 2 and data['game_over'] == 0:
            self.p1_frame.config(bg="#E74C3C"); self.p1_title.config(bg="#E74C3C")
            self.p1_score.config(bg="#E74C3C"); self.p1_time.config(bg="#E74C3C")
            self.p2_frame.config(bg="#2980B9"); self.p2_title.config(bg="#2980B9")
            self.p2_score.config(bg="#2980B9"); self.p2_time.config(bg="#2980B9")

        # 5. Display Special Events
        if data['event'] != "None":
            self.event_label.config(text=f"⭐ {data['event']} ⭐", fg="#F39C12") 
        else:
            self.event_label.config(text="") 

        # 6. Win Condition & End Game Logic
        if data['game_over'] == 1:
            # Handle Manual End Game
            if data['event'] == "Game Ended Early!":
                if data['p1_pos'] > data['p2_pos']:
                    result_text = "Player 1 Wins by Technicality!"
                elif data['p2_pos'] > data['p1_pos']:
                    result_text = "Player 2 Wins by Technicality!"
                else:
                    result_text = "It's a Tie!"
                self.status_label.config(text=f"🛑 TERMINATED: {result_text} 🛑", fg="#E74C3C", font=("Helvetica", 16, "bold"))
            
            # Handle Natural Win
            else:
                winner = "Player 1" if data['p1_pos'] >= 50 else "Player 2"
                self.status_label.config(text=f"🎉 {winner} WINS THE GAME! 🎉", fg="#2ECC71", font=("Helvetica", 16, "bold"))
            
            self.turn_time_label.config(text=f"Final Match Time: {data['game_time']} seconds")
            
            if not MOCK_MODE:
                self.event_label.config(text="Press Button 1 to play again!", fg="#ECF0F1")

# --- RUNNER ---
if __name__ == "__main__":
    root = tk.Tk()
    app = BoardGameGUI(root)
    root.mainloop()