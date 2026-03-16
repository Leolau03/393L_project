// ==========================================
// PIN DEFINITIONS & HARDWARE SETUP
// ==========================================
const int btn1Pin = 12;
const int btn2Pin = 13;
const int buttonPin = 2; // INT0 hardware interrupt
const int clockPin = 7;  // Sends the pulse to external chips

// LFSR Pins
const int pin3 = 5;      
const int pin2 = 4;      
const int pin1 = 3;      
const int pin0 = 6;      
const int seedPin = 8;   

// Linear Dice Pins
const int dice2Pin = 11;  
const int dice1Pin = 10; 
const int dice0Pin = 9; 

// ==========================================
// BOARD GAME GLOBAL STATE VARIABLES
// ==========================================
bool activeDiceIsLFSR = true; 
int diceMagnitude = 0;        
int diceDirection = 1;        

int currentPlayer = 1; 
int player1Pos = 0;
int player2Pos = 0;
bool gameOver = false;

// Time Tracking Variables
unsigned long turnStartTime = 0;
unsigned long p1TotalTime = 0;
unsigned long p2TotalTime = 0;
unsigned long gameStartTime = 0; 
unsigned long lastLiveUpdate = 0;

// Event Tracking for Python GUI
String lastEventMessage = "None";

// Special Board Square Triggers
const int SQUARE_SWITCH_DICE  = 10;
const int SQUARE_SPEED_UP     = 20;
const int SQUARE_SPEED_DOWN   = 30;
const int SQUARE_FORWARD_2    = 15;
const int SQUARE_BACKWARD_2   = 25;

// ==========================================
// VOLATILE VARIABLES (Modified by Interrupts)
// ==========================================
volatile unsigned long custom_millis_count = 0;
volatile unsigned long last_interrupt_time = 0;

volatile int lockedLfsrState = 0;
volatile int lockedDiceState = 0;

// ---> OUR NEW BUTTON FLAGS <---
volatile bool newRollReady = false;
volatile bool resetRequested = false;
volatile bool endGameRequested = false;

volatile int clockSpeedMs = 100; 
volatile int timer_ms_counter = 0; 

// ==========================================
// CUSTOM TIMEKEEPING & ISRs
// ==========================================
void setupTimer1() {
  noInterrupts();
  TCCR1A = 0; TCCR1B = 0; TCNT1 = 0;
  OCR1A = 249; 
  TCCR1B |= (1 << WGM12);
  TCCR1B |= (1 << CS11) | (1 << CS10);
  TIMSK1 |= (1 << OCIE1A);
  interrupts();
}

unsigned long customMillis() {
  unsigned long timeValue;
  uint8_t oldSREG = SREG;
  cli(); 
  timeValue = custom_millis_count;
  SREG = oldSREG; 
  return timeValue;
}

ISR(TIMER1_COMPA_vect) {
  custom_millis_count++; 
  timer_ms_counter++;
  
  if (timer_ms_counter >= clockSpeedMs) {
    timer_ms_counter = 0;
    digitalWrite(clockPin, !digitalRead(clockPin));
  }
}

void buttonISR() {
  unsigned long interrupt_time = custom_millis_count;
  if (interrupt_time - last_interrupt_time > 200) { // 200ms Debounce
    
    // Check WHICH button triggered the interrupt
    if (digitalRead(btn1Pin) == LOW) {
      resetRequested = true; // Button 1 Flag
    } 
    else if (digitalRead(btn2Pin) == LOW) {
      endGameRequested = true; // Button 2 Flag
    }
    else {
      // Button 3 Flag (Roll Dice)
      int q3 = digitalRead(pin3); int q2 = digitalRead(pin2);
      int q1 = digitalRead(pin1); int q0 = digitalRead(pin0);
      int d2 = digitalRead(dice2Pin); int d1 = digitalRead(dice1Pin); int d0 = digitalRead(dice0Pin);

      lockedLfsrState = (q3 << 3) | (q2 << 2) | (q1 << 1) | q0;
      lockedDiceState = (d2 << 2) | (d1 << 1) | d0;
      newRollReady = true;
    }
  }
  last_interrupt_time = interrupt_time;
}

// ==========================================
// GAME LOGIC FUNCTIONS
// ==========================================
void checkSpecialStates(int &playerPos) {
  if (playerPos == SQUARE_SWITCH_DICE) {
    activeDiceIsLFSR = !activeDiceIsLFSR; 
    if (activeDiceIsLFSR) lastEventMessage = "Switched to LFSR Dice!";
    else lastEventMessage = "Switched to Linear Dice!";
  } 
  else if (playerPos == SQUARE_SPEED_UP) {
    noInterrupts();
    if (clockSpeedMs > 2) clockSpeedMs -= 5; 
    if (clockSpeedMs < 1) clockSpeedMs = 1;  
    interrupts();
    lastEventMessage = "Speed Up! Hardware rolls faster!";
  } 
  else if (playerPos == SQUARE_SPEED_DOWN) {
    noInterrupts();
    clockSpeedMs += 10; 
    interrupts();
    lastEventMessage = "Speed Down! Hardware rolls slower!";
  } 
  else if (playerPos == SQUARE_FORWARD_2) {
    playerPos += 2;
    lastEventMessage = "Forward 2 Bonus!";
  } 
  else if (playerPos == SQUARE_BACKWARD_2) {
    playerPos -= 2;
    if (playerPos < 0) playerPos = 0; 
    lastEventMessage = "Fell Back 2 Spaces!";
  }
}

// HELPER FUNCTION: Sends the current game state to Python
void sendStateToPython(int rollValue, unsigned long turnDuration) {
    unsigned long overallGameTime = customMillis() - gameStartTime;
    
    Serial.print("{\"player\":"); Serial.print(currentPlayer);
    Serial.print(",\"roll\":"); Serial.print(rollValue);
    Serial.print(",\"dice\":\""); 
    if (activeDiceIsLFSR) Serial.print("LFSR"); else Serial.print("Linear");
    Serial.print("\",\"p1_pos\":"); Serial.print(player1Pos);
    Serial.print(",\"p2_pos\":"); Serial.print(player2Pos);
    Serial.print(",\"p1_time\":"); Serial.print(p1TotalTime / 1000.0, 2);
    Serial.print(",\"p2_time\":"); Serial.print(p2TotalTime / 1000.0, 2);
    Serial.print(",\"turn_time\":"); Serial.print(turnDuration / 1000.0, 2);
    Serial.print(",\"game_time\":"); Serial.print(overallGameTime / 1000.0, 2);
    Serial.print(",\"event\":\""); Serial.print(lastEventMessage); Serial.print("\"");
    Serial.print(",\"game_over\":"); Serial.print(gameOver ? 1 : 0);
    Serial.println("}");
}

// ==========================================
// MAIN PROGRAM
// ==========================================
void setup() {
  Serial.begin(115200);
  
  pinMode(buttonPin, INPUT_PULLUP); 
  pinMode(btn1Pin, INPUT_PULLUP);
  pinMode(btn2Pin, INPUT_PULLUP);
  
  pinMode(clockPin, OUTPUT); digitalWrite(clockPin, LOW);
  
  pinMode(pin3, INPUT); pinMode(pin2, INPUT); 
  pinMode(pin1, INPUT); pinMode(pin0, INPUT);
  pinMode(seedPin, OUTPUT); digitalWrite(seedPin, HIGH);
  
  pinMode(dice2Pin, INPUT); pinMode(dice1Pin, INPUT); pinMode(dice0Pin, INPUT);

  setupTimer1();
  attachInterrupt(digitalPinToInterrupt(buttonPin), buttonISR, FALLING);
  
  Serial.println(">>> ARDUINO BOARD GAME ENGINE INITIALIZED <<<");
  Serial.println(">>> Waiting for Python GUI to connect... <<<");
  
  gameStartTime = customMillis();
  turnStartTime = gameStartTime;
}

void loop() {
  // ---------- Listen for Console Commands ----------
  if (Serial.available() > 0) {
    String command = Serial.readStringUntil('\n');
    command.trim(); command.toLowerCase();

    if (command == "switch" || command == "s") {
      activeDiceIsLFSR = !activeDiceIsLFSR; 
    } 
    else if (command.startsWith("speed ")) {
      int newSpeed = command.substring(6).toInt(); 
      if (newSpeed > 0) {
        noInterrupts(); clockSpeedMs = newSpeed; interrupts();
      }
    }
    else if (command == "reset") {
      resetRequested = true; // Use the same flag logic!
    }
  }

  // ---------- Background Seed Maintenance ----------
  int currentState = (digitalRead(pin3) << 3) | (digitalRead(pin2) << 2) | 
                     (digitalRead(pin1) << 1) | digitalRead(pin0);
  if (currentState == 8 || currentState == 0) digitalWrite(seedPin, LOW);
  else digitalWrite(seedPin, HIGH);


  // ---------- Live Dice Broadcast ----------
  if (customMillis() - lastLiveUpdate >= clockSpeedMs) {
    lastLiveUpdate = customMillis();
    
    // Read the current live state of the pins
    int liveLfsr = (digitalRead(pin3) << 3) | (digitalRead(pin2) << 2) | (digitalRead(pin1) << 1) | digitalRead(pin0);
    int liveLinear = (digitalRead(dice2Pin) << 2) | (digitalRead(dice1Pin) << 1) | digitalRead(dice0Pin);

    int liveRollValue = 0;
    
    // Calculate the math based on the active dice
    if (activeDiceIsLFSR) {
      int q3 = (liveLfsr & 8) >> 3; 
      int mag = liveLfsr & 7; 
      liveRollValue = mag * ((q3 == 1) ? 1 : -1); 
    } else {
      liveRollValue = liveLinear;
      if (liveRollValue < 1 || liveRollValue > 6) liveRollValue = 0; 
    }

    // Send the "Skinny" JSON
    Serial.print("{\"live_roll\":"); 
    Serial.print(liveRollValue); 
    Serial.println("}");
  }
  
  // ==========================================
  // BUTTON 1: RESET GAME LOGIC
  // ==========================================
  if (resetRequested) {
    noInterrupts(); resetRequested = false; interrupts();
    
    player1Pos = 0; player2Pos = 0;
    p1TotalTime = 0; p2TotalTime = 0;
    currentPlayer = 1; gameOver = false;
    lastEventMessage = "Game Reset via Button!";
    
    gameStartTime = customMillis();
    turnStartTime = gameStartTime; 
    
    // Update the Python GUI immediately with a dummy roll of 0
    sendStateToPython(0, 0); 
  }

  // ==========================================
  // BUTTON 2: END GAME LOGIC
  // ==========================================
  if (endGameRequested) {
    noInterrupts(); endGameRequested = false; interrupts();
    
    if (!gameOver) {
      gameOver = true;
      lastEventMessage = "Game Ended Early!";
      sendStateToPython(0, customMillis() - turnStartTime);
    }
  }

  // ==========================================
  // BUTTON 3: ROLL DICE LOGIC
  // ==========================================
  if (newRollReady) {
    noInterrupts();
    int printLfsr = lockedLfsrState;
    int printDice = lockedDiceState;
    newRollReady = false; 
    interrupts();

    if (gameOver) return; // Do nothing if the game is already over

    // 1. Calculate Timers
    unsigned long currentTime = customMillis();
    unsigned long turnDuration = currentTime - turnStartTime;

    // 2. Clear the event message for the new turn
    lastEventMessage = "None";

    // 3. Calculate Roll
    if (activeDiceIsLFSR) {
      int q3 = (printLfsr & 8) >> 3; 
      diceMagnitude = printLfsr & 7; 
      diceDirection = (q3 == 1) ? 1 : -1; 
    } else {
      diceMagnitude = printDice;
      diceDirection = 1; 
      if (diceMagnitude < 1 || diceMagnitude > 6) diceMagnitude = 0; 
    }

    int rollValue = diceMagnitude * diceDirection;

    // 4. Apply Movement & Run Special Event Checks
    if (currentPlayer == 1) {
      player1Pos += rollValue;
      if (player1Pos < 0) player1Pos = 0; 
      
      checkSpecialStates(player1Pos);
      p1TotalTime += turnDuration; 

      if (player1Pos >= 50) gameOver = true;

    } else {
      player2Pos += rollValue;
      if (player2Pos < 0) player2Pos = 0; 
      
      checkSpecialStates(player2Pos);
      p2TotalTime += turnDuration; 

      if (player2Pos >= 50) gameOver = true;
    }

    // 5. SEND DATA TO PYTHON VIA JSON
    sendStateToPython(rollValue, turnDuration);

    // 6. Housekeeping for Next Turn
    if (!gameOver) {
      if (currentPlayer == 1) currentPlayer = 2;
      else currentPlayer = 1;
    }

    // Reset the clock for the next player
    turnStartTime = customMillis(); 
  }
}