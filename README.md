# Wordle
## Contributed by Võ Đình Cao Minh Hào - 24127035
### Overview
Wordle is a popular guessing word game. This is a self-project contributed by Võ Đình Cao Minh Hào - 24127035, this project is for Computation Thinking Course by VNUHCM-University of Science.

Thank you __**[pythonmcpi](https://github.com/pythonmcpi)**__ for  wordlist dataset: https://github.com/pythonmcpi/wordle-wordlist

### Features
- **Real-time Multiplayer**: Two players connect to a central server and guess the same secret word.
- **Timer**: A countdown timer adds urgency to the game.
- **Scoring**: The first player to guess wins. If time runs out, scores are calculated based on the best guess.
- **Opponent Progress**: See your opponent's progress via colored squares in a sidebar.
- **Animations**: Includes flip, bounce, and shake animations for a better user experience.
- **Warning Box**: Provides clear feedback for invalid inputs without clearing the current guess.

### How to Play

1. **Guess the word** - Type a 5-letter word using your keyboard and press Enter to submit your guess
3. **Check feedback**:
   - **Green** - Correct letter in correct position
   - **Yellow** - Correct letter in wrong position
   - **Gray** - Letter not in the word
4. **Win** - Guess the word within 6 tries

### Installation

**Python version: 3.11+**

#### 1. Clone the repository 

Clone the repository to your local machine:
```
git clone https://github.com/vdcmhaodl/Wordle
cd Wordle
```
#### 2. Download Required Resources
The necessary word lists and font files are not included in this repository due to submission constraints. You need to download them separately.

##### 1. Go to the resource repository: https://github.com/vdcmhaodl/Word-list

##### 2. Download the following files:

- `guess.txt`

- `words.txt`

- The `assets` folder (containing `FreeSansBold.ttf`)

##### 3. Place `guess.txt` and `words.txt` directly into the Wordle folder you cloned in Step 1.

##### 4. Place the entire `assets` folder (with the font file inside) directly into the `Wordle` folder.

Your `Wordle` folder structure should now look like this:
```
Wordle/
├── assets/
│   └── FreeSansBold.ttf
├── backend.py
├── client.py
├── server.py
├── guess.txt
├── words.txt
├── requirements.txt
└── README.md
```
#### 3. Create a Virtual Environment (Optional but Recommended)
Create a virtual environment to avoid conflicts with other projects.
```
python -m venv venv
```

Activate it:

- On **Windows**:
    ```
    .\venv\Scripts\activate
    ```
- On **MacOS/Linux**:
    ```
    source venv/bin/activate
    ```
#### 4. Install Dependencies
Install the required packages using requirements.txt
```
pip install -r requirements.txt
```
#### 5. Run the game
This is a client-server application. You need to run the server first, and then each player runs a client.
##### 1. Start the Server
- On Windows:
```
py server.py
```
- On MacOS/Linus:
```
python3 server.py
```
The server will start and wait for two players to connect.
##### 2. Start Client 1 (Player 0):
- On Windows:
```
py client.py
```
- On MacOS/Linus:
```
python3 client.py
```
A Pygame window will open, showing a "Waiting for opponent..." message.
##### 3. Start Client 2 (Player 1):
- On Windows:
```
py client.py
```
- On MacOS/Linus:
```
python3 client.py
```
Once the second client connects, the game will start automatically on both client windows.
#### 6. Deactivate your Environment
Deactivate it:

```
deactivate
```
<u> **Note**</u>: To play over the internet (WAN) instead of just on the same computer (LAN), you will need to configure port forwarding on the server host's router and provide the server's public IP address to the connecting client. See guides on port forwarding for details.
