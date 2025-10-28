import socket
import threading
import json
import time
import random
from backend import WordleGame

HOST = '127.0.0.1'
PORT = 65432
GAME_DURATION = 120

def load_word_lists():
    answer_list = []
    guess_list = []
    
    try:
        with open("words.txt") as f:
            answer_list = [line.strip().upper() for line in f.readlines()]
        print(f"Đã tải {len(answer_list)} từ đáp án từ word.txt")

        with open("guess.txt") as f:
            guess_list = [line.strip().upper() for line in f.readlines()]
        print(f"Đã tải {len(guess_list)} từ đoán thêm từ guess.txt")

        full_guess_set = set(answer_list)
        full_guess_set.update(guess_list)
        
        full_guess_list = list(full_guess_set)
        print(f"Tổng cộng có {len(full_guess_list)} từ đoán hợp lệ.")
        
        if not answer_list:
            raise FileNotFoundError("word.txt rỗng hoặc không tìm thấy.")
            
        return answer_list, full_guess_list

    except FileNotFoundError as e:
        print(f"Lỗi: Không tìm thấy file! {e}")
        print("Vui lòng đảm bảo 'word.txt' và 'guess.txt' nằm cùng thư mục với server.py")
        exit(1)
    except Exception as e:
        print(f"Lỗi khi tải file từ: {e}")
        exit(1)


class GameRoom:
    def __init__(self, conn1, conn2, answer_list, full_guess_list):
        self.connections = [conn1, conn2]
        
        self.secret_word = random.choice(answer_list).upper()
        
        self.game_instances = [
            WordleGame(full_guess_list),
            WordleGame(full_guess_list)
        ]
        
        self.game_instances[0].secret_word = self.secret_word
        self.game_instances[1].secret_word = self.secret_word
        
        print(f"[GAME ROOM] New game started. Secret word: {self.secret_word}")

        self.game_state = {
            'player_0': {'guesses': [], 'feedbacks': []},
            'player_1': {'guesses': [], 'feedbacks': []},
            'time_left': GAME_DURATION,
            'game_over': False,
            'winner_info': {}
        }
        self.start_time = time.time()
        self.game_over = False
        
        threading.Thread(target=self.game_timer_thread, daemon=True).start()

    def broadcast(self, message):
        try:
            message_json = json.dumps(message) + '\n'
            for conn in self.connections:
                conn.sendall(message_json.encode('utf-8'))
        except (BrokenPipeError, ConnectionResetError) as e:
            print(f"[BROADCAST ERROR] {e}")
            self.end_game_by_disconnect()

    def send_to_player(self, player_id, message):
        try:
            message_json = json.dumps(message) + '\n'
            self.connections[player_id].sendall(message_json.encode('utf-8'))
        except (BrokenPipeError, ConnectionResetError) as e:
            print(f"[SEND ERROR] {e}")
            self.end_game_by_disconnect()

    def game_timer_thread(self):
        while not self.game_over:
            time_elapsed = time.time() - self.start_time
            time_left = max(0, GAME_DURATION - int(time_elapsed))
            
            if self.game_state['time_left'] != time_left:
                self.game_state['time_left'] = time_left
                self.broadcast({'type': 'time_update', 'time_left': time_left})

            if time_left == 0:
                print("[GAME ROOM] Time's up!")
                self.calculate_winner_by_score()
                break
            
            time.sleep(0.5)

    def process_guess(self, player_id, guess):
        if self.game_over:
            return

        game = self.game_instances[player_id]
        if game.is_game_over():
            self.send_to_player(player_id, {'type': 'error', 'message': 'Bạn đã hết lượt đoán'})
            return

        try:
            feedback = game.make_guess(guess)
            
            self.game_state[f'player_{player_id}']['guesses'].append(guess)
            self.game_state[f'player_{player_id}']['feedbacks'].append(feedback)
            
            self.broadcast({
                'type': 'state_update',
                'player_id': player_id,
                'guess': guess,
                'feedback': feedback,
                'attempts_left': game.attempts
            })
            
            if guess == self.secret_word:
                self.game_over = True
                self.game_state['game_over'] = True
                self.game_state['winner_info'] = {
                    'reason': 'solved',
                    'winner_id': player_id,
                    'secret_word': self.secret_word
                }
                print(f"[GAME ROOM] Player {player_id} won!")
                self.broadcast({'type': 'game_over', 'data': self.game_state['winner_info']})
            
            elif game.attempts <= 0:
                 other_player_id = 1 - player_id
                 other_game = self.game_instances[other_player_id]
                 if not other_game.is_game_over():
                     pass
                 else:
                     print("[GAME ROOM] Both players ran out of attempts.")
                     self.calculate_winner_by_score()

        except ValueError as e:
            self.send_to_player(player_id, {'type': 'error', 'message': str(e)})

    def _get_best_score(self, player_id):
        max_score = -1
        feedbacks = self.game_state[f'player_{player_id}']['feedbacks']
        
        if not feedbacks:
            return 0
            
        for fb in feedbacks:
            current_score = 0
            for status in fb:
                if status == 'correct':
                    current_score += 2
                elif status == 'present':
                    current_score += 1
            max_score = max(max_score, current_score)
        return max_score

    def calculate_winner_by_score(self):
        if self.game_over:
            return
            
        self.game_over = True
        self.game_state['game_over'] = True

        p0_score = self._get_best_score(0)
        p1_score = self._get_best_score(1)

        print(f"[GAME ROOM] Scores - P0: {p0_score}, P1: {p1_score}")

        winner_id = 'draw'
        if p0_score > p1_score:
            winner_id = 0
        elif p1_score > p0_score:
            winner_id = 1
        
        self.game_state['winner_info'] = {
            'reason': 'timeout',
            'winner_id': winner_id,
            'scores': [p0_score, p1_score],
            'secret_word': self.secret_word
        }
        self.broadcast({'type': 'game_over', 'data': self.game_state['winner_info']})

    def end_game_by_disconnect(self):
        if self.game_over:
            return
        
        self.game_over = True
        self.game_state['game_over'] = True
        
        winner_id = -1
        try:
            self.connections[0].sendall(b' ')
        except:
            winner_id = 1
            
        try:
            self.connections[1].sendall(b' ')
        except:
            if winner_id == 1:
                 winner_id = 'draw'
            else:
                 winner_id = 0

        if winner_id == -1:
            winner_id = 'draw'

        print(f"[GAME ROOM] Player disconnected. Winner: {winner_id}")
        self.game_state['winner_info'] = {
            'reason': 'disconnect',
            'winner_id': winner_id,
            'secret_word': self.secret_word
        }
        self.broadcast({'type': 'game_over', 'data': self.game_state['winner_info']})


def handle_client_thread(conn, player_id, game_room):
    try:
        for line in conn.makefile('r', encoding='utf-8'):
            try:
                message = json.loads(line)
                if message['action'] == 'guess':
                    guess = message['word'].strip().upper()
                    print(f"[PLAYER {player_id}] Guessed: {guess}")
                    game_room.process_guess(player_id, guess)
            except json.JSONDecodeError:
                print(f"[PLAYER {player_id}] Sent invalid JSON.")
            except KeyError:
                print(f"[PLAYER {player_id}] Sent malformed message.")
            
            if game_room.game_over:
                break
    except (ConnectionResetError, BrokenPipeError):
        print(f"[PLAYER {player_id}] Disconnected.")
    finally:
        game_room.end_game_by_disconnect()
        conn.close()


def main():
    answer_list, full_guess_list = load_word_lists()
    
    clients = []
    
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind((HOST, PORT))
        s.listen()
        print(f"Server listening on {HOST}:{PORT}")
        print("Waiting for 2 players to connect...")
        
        while True:
            conn, addr = s.accept()
            clients.append(conn)
            print(f"Player {len(clients)} connected from {addr}")
            
            player_id = len(clients) - 1
            try:
                id_msg = json.dumps({'type': 'assign_id', 'player_id': player_id}) + '\n'
                conn.sendall(id_msg.encode('utf-8'))
            except:
                clients.pop()
                continue

            if len(clients) == 2:
                print("2 players connected. Starting game room...")
                conn1, conn2 = clients
                clients = []
                
                game_room = GameRoom(conn1, conn2, answer_list, full_guess_list)
                
                start_message = {
                    'type': 'game_start',
                    'time_limit': GAME_DURATION,
                    'secret_word_length': len(game_room.secret_word)
                }
                game_room.broadcast(start_message)
                
                threading.Thread(target=handle_client_thread, args=(conn1, 0, game_room), daemon=True).start()
                threading.Thread(target=handle_client_thread, args=(conn2, 1, game_room), daemon=True).start()
                
                print("Game started. Waiting for 2 new players...")


if __name__ == "__main__":
    main()