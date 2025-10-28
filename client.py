import pygame
import math
import socket
import threading
import json
import queue
import sys

SERVER_HOST = '127.0.0.1'
SERVER_PORT = 65432
SCREEN_WIDTH = 750
SCREEN_HEIGHT = 830

BG_COLOR = pygame.Color("#FFFFFF")
BLACK = pygame.Color("#000000")
LIGHT_GRAY = pygame.Color("#d3d6da")
GREEN = pygame.Color("#6aaa64")
YELLOW = pygame.Color("#c9b458")
DARK_GRAY = pygame.Color("#787c7e")
BORDER = pygame.Color("#878a8c")
RED = pygame.Color("#FF0000")

KEYBOARD_Y_BASE = 645

class Button:
    def __init__(self, x, y, width, height, text, font, color, hover_color, text_color=BLACK, action=None):
        self.rect = pygame.Rect(x, y, width, height)
        self.text = text
        self.font = font
        self.hover_color = hover_color
        self.current_color = color
        self.text_color = text_color
        self.action = action
    def draw(self, screen):
        pygame.draw.rect(screen, self.current_color, self.rect)
        text_surf = self.font.render(self.text, True, self.text_color)
        text_rect = text_surf.get_rect(center=self.rect.center)
        screen.blit(text_surf, text_rect)
    def isPressed(self, x, y):
        return self.rect.collidepoint(x, y)

class NetworkClient:
    def __init__(self, host, port):
        self.host = host
        self.port = port
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.message_queue = queue.Queue()
        self.connected = False

    def connect(self):
        try:
            self.sock.connect((self.host, self.port))
            self.connected = True
            threading.Thread(target=self.listen_to_server, daemon=True).start()
            return True
        except ConnectionRefusedError:
            print("Không thể kết nối đến server.")
            return False

    def listen_to_server(self):
        try:
            f = self.sock.makefile('r', encoding='utf-8')
            for line in f:
                try:
                    message = json.loads(line)
                    self.message_queue.put(message)
                except json.JSONDecodeError:
                    pass
        except (ConnectionResetError, BrokenPipeError):
            print("Mất kết nối với server.")
            self.connected = False
            self.message_queue.put({'type': 'error', 'message': 'Mất kết nối server'})
        finally:
            self.sock.close()

    def send_message(self, message_dict):
        if self.connected:
            try:
                message_json = json.dumps(message_dict) + '\n'
                self.sock.sendall(message_json.encode('utf-8'))
            except (ConnectionResetError, BrokenPipeError):
                print("Không thể gửi tin nhắn, mất kết nối.")
                self.connected = False
                self.message_queue.put({'type': 'error', 'message': 'Mất kết nối server'})

class MultiplayerFrontend:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption("Wordle Multiplayer")
        self.font = pygame.font.Font('assets/FreeSansBold.ttf', 30)
        self.small_font = pygame.font.Font('assets/FreeSansBold.ttf', 13)
        self.timer_font = pygame.font.Font('assets/FreeSansBold.ttf', 40)
        self.status_font = pygame.font.Font('assets/FreeSansBold.ttf', 20)

        self.clock = pygame.time.Clock()
        self.network_client = NetworkClient(SERVER_HOST, SERVER_PORT)

        self.my_player_id = -1 # Sẽ là 0 hoặc 1
        self.game_state = {
            'player_0': {'guesses': [], 'feedbacks': []},
            'player_1': {'guesses': [], 'feedbacks': []},
            'time_left': 0,
            'game_over': False,
            'winner_info': {}
        }

        self.current_guess = ""
        self.game_running = False
        self.game_over_screen_active = False

        self.bounce_state = [0] * 5
        self.bounce_time = 200
        self.bounce_max_scale = 1.1
        self.shake_state = 0
        self.shake_time = 400
        self.shake_magnitude = 10
        self.flip_state = [0] * 5
        self.flip_time = 500
        self.flip_delay = 300
        self.flipping_row_index = -1
        self.key_colors = {}

        self.game_over_pending = False

        self.warning_message = ""
        self.warning_box_timer = 0
        self.warning_box_y = -40
        self.warning_box_target_y = -40
        self.WARNING_BOX_SPEED = 200

    def show_status_screen(self, message):
        self.screen.fill(BG_COLOR)
        text_surf = self.font.render(message, True, BLACK)
        text_rect = text_surf.get_rect(center=(SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2))
        self.screen.blit(text_surf, text_rect)
        pygame.display.flip()

    def draw_opponent_sidebar(self, player_id, x_offset):
        player_data = self.game_state[f'player_{player_id}']
        feedbacks = player_data['feedbacks']

        title = f"ĐỐI THỦ (P{player_id})" # Hiển thị 0 hoặc 1
        title_surf = self.status_font.render(title, True, BLACK)
        title_rect = title_surf.get_rect(center=(x_offset + 50, 25))
        self.screen.blit(title_surf, title_rect)

        box_size = 15
        padding = 3
        start_y = 50

        for row in range(6):
            row_y_offset = (row * 20)
            for col in range(5):
                x = x_offset + col * (box_size + padding)
                y = start_y + row_y_offset

                rect = pygame.Rect(x, y, box_size, box_size)

                if row < len(feedbacks):
                    feedback = feedbacks[row][col]
                    color = DARK_GRAY
                    if feedback == 'correct': color = GREEN
                    elif feedback == 'present': color = YELLOW
                    pygame.draw.rect(self.screen, color, rect)
                else:
                    pygame.draw.rect(self.screen, LIGHT_GRAY, rect, 2)

        time_title_surf = self.small_font.render("TIME", True, DARK_GRAY)
        time_title_rect = time_title_surf.get_rect(center=(x_offset + 50, 240))
        self.screen.blit(time_title_surf, time_title_rect)

        timer_x = x_offset + 50
        timer_y = 285
        timer_radius = 35

        time_left = self.game_state['time_left']
        time_color = GREEN
        if time_left < 30: time_color = YELLOW
        if time_left < 10: time_color = RED

        pygame.draw.circle(self.screen, LIGHT_GRAY, (timer_x, timer_y), timer_radius)

        try:
            total_time = self.game_state.get('total_duration', 120)
            if total_time == 0: total_time = 120

            angle_percent = time_left / total_time
            start_angle = 3 * math.pi / 2
            end_angle = start_angle + (angle_percent * 2 * math.pi)

            arc_rect = pygame.Rect(timer_x - timer_radius, timer_y - timer_radius, timer_radius * 2, timer_radius * 2)
            pygame.draw.arc(self.screen, time_color, arc_rect, start_angle, end_angle, 7)
        except Exception:
             pygame.draw.circle(self.screen, time_color, (timer_x, timer_y), timer_radius, 7)

        time_text = str(time_left)
        time_surf = self.timer_font.render(time_text, True, BLACK)
        time_rect = time_surf.get_rect(center=(timer_x, timer_y))
        self.screen.blit(time_surf, time_rect)

    def draw_board_for_player(self, player_id, x_offset):
        player_data = self.game_state[f'player_{player_id}']
        guesses = player_data['guesses']
        feedbacks = player_data['feedbacks']

        shake_x_offset = 0
        if self.shake_state > 0:
            time = (self.shake_time - self.shake_state) / self.shake_time
            shake_x_offset = self.shake_magnitude * math.sin(time * math.pi * 8) * (1.0 - time)

        title = f"BẠN (Player {player_id})" # Hiển thị 0 hoặc 1
        title_surf = self.font.render(title, True, BLACK)
        title_rect = title_surf.get_rect(center=(x_offset + 275, 25))
        self.screen.blit(title_surf, title_rect)

        for row in range(6):
            current_row_shake_offset = 0
            if row == len(guesses) and self.shake_state > 0:
                current_row_shake_offset = shake_x_offset

            for col in range(5):
                x = col * 100 + 55 + x_offset + current_row_shake_offset
                y = row * 100 + 50

                if row == self.flipping_row_index:
                    time_left = self.flip_state[col]
                    total_time = self.flip_time + (col * self.flip_delay)
                    time_elapsed = total_time - time_left
                    flip_progress = (time_elapsed - (col * self.flip_delay)) / self.flip_time
                    flip_progress = min(1.0, max(0.0, flip_progress))

                    scale_y_box = 1.0
                    if flip_progress > 0:
                        if flip_progress < 0.5:
                            scale_y_box = 1.0 - (flip_progress * 2)
                        else:
                            scale_y_box = (flip_progress - 0.5) * 2

                    cur_h = 90 * scale_y_box
                    cur_y = y + (90 - cur_h) / 2
                    cur_rect = pygame.Rect(x, cur_y, 90, cur_h)

                    letter_to_draw = guesses[row][col]
                    if flip_progress >= 0.5:
                        feedback = feedbacks[row]
                        color = LIGHT_GRAY
                        if feedback[col] == 'correct': color = GREEN
                        elif feedback[col] == 'present': color = YELLOW
                        elif feedback[col] == 'absent': color = DARK_GRAY
                        pygame.draw.rect(self.screen, color, cur_rect)
                        if cur_h > 5:
                            original_surf = self.font.render(letter_to_draw, True, BG_COLOR)
                            original_size = original_surf.get_size()
                            scaled_h = int(original_size[1] * scale_y_box)
                            if scaled_h < 1: scaled_h = 1
                            scaled_surf = pygame.transform.smoothscale(original_surf, (original_size[0], scaled_h))
                            scaled_rect = scaled_surf.get_rect(center=cur_rect.center)
                            self.screen.blit(scaled_surf, scaled_rect)
                    else:
                        pygame.draw.rect(self.screen, BG_COLOR, cur_rect)
                        pygame.draw.rect(self.screen, BORDER, cur_rect, 2)
                        if cur_h > 5:
                            original_surf = self.font.render(letter_to_draw, True, BLACK)
                            original_size = original_surf.get_size()
                            scaled_h = int(original_size[1] * scale_y_box)
                            if scaled_h < 1: scaled_h = 1
                            scaled_surf = pygame.transform.smoothscale(original_surf, (original_size[0], scaled_h))
                            scaled_rect = scaled_surf.get_rect(center=cur_rect.center)
                            self.screen.blit(scaled_surf, scaled_rect)

                else:
                    base_rect = pygame.Rect(x, y, 90, 90)
                    pygame.draw.rect(self.screen, BG_COLOR, base_rect)

                    cur_x, cur_y, cur_w, cur_h = x, y, 90, 90

                    if row == len(guesses) and col < len(self.current_guess) and self.bounce_state[col] > 0:
                        time = self.bounce_time - self.bounce_state[col]
                        if time < self.bounce_time / 2:
                            scale = 1 + (self.bounce_max_scale - 1) * (time / (self.bounce_time / 2))
                        else:
                            scale = self.bounce_max_scale - (self.bounce_max_scale - 1) * ((time - self.bounce_time / 2) / (self.bounce_time / 2))
                        cur_w = 90 * scale
                        cur_h = 90 * scale
                        cur_x = x - (cur_w - 90) / 2
                        cur_y = y - (cur_h - 90) / 2

                    rect = pygame.Rect(cur_x, cur_y, cur_w, cur_h)
                    pygame.draw.rect(self.screen, BG_COLOR, rect)
                    pygame.draw.rect(self.screen, LIGHT_GRAY, rect, 2)

                    if row < len(guesses):
                        guess = guesses[row]
                        feedback = feedbacks[row]
                        color = LIGHT_GRAY
                        if feedback[col] == 'correct': color = GREEN
                        elif feedback[col] == 'present': color = YELLOW
                        elif feedback[col] == 'absent': color = DARK_GRAY
                        pygame.draw.rect(self.screen, color, rect)
                        letter_surf = self.font.render(guess[col], True, BG_COLOR)
                        letter_rect = letter_surf.get_rect(center=rect.center)
                        self.screen.blit(letter_surf, letter_rect)

                    elif row == len(guesses):
                        if col < len(self.current_guess):
                            pygame.draw.rect(self.screen, BORDER, rect, 2)
                            letter_surf = self.font.render(self.current_guess[col], True, BLACK)
                            letter_rect = letter_surf.get_rect(center=rect.center)
                            self.screen.blit(letter_surf, letter_rect)

    def draw_keyboard(self):
        keyboard = ["QWERTYUIOP", "ASDFGHJKL", "ZXCVBNM"]
        key_width = 45
        key_height = 55

        board_center_x = 430
        row1_width = (10 * key_width + 9 * 5)
        start_x = board_center_x - (row1_width / 2)

        for row, keys in enumerate(keyboard):
            row_offset = row * 35
            current_start_x = start_x + row_offset
            for col, key in enumerate(keys):
                x = current_start_x + col * (key_width + 5)
                y = KEYBOARD_Y_BASE + (row * (key_height + 5))

                color = self.key_colors.get(key, LIGHT_GRAY)
                key_rect = pygame.Rect(x, y, key_width, key_height)
                pygame.draw.rect(self.screen, color, key_rect)

                text_color = BLACK if color == LIGHT_GRAY else BG_COLOR
                key_surf = self.font.render(key, True, text_color)
                key_rect_surf = key_surf.get_rect(center=key_rect.center)
                self.screen.blit(key_surf, key_rect_surf)

        new_key_width = key_width * 1.8
        row3_start_x = start_x + (2 * 35)
        del_x = row3_start_x - new_key_width - 5
        del_y = KEYBOARD_Y_BASE + (2 * (key_height + 5))

        del_rect = pygame.Rect(del_x, del_y, new_key_width, key_height)
        pygame.draw.rect(self.screen, LIGHT_GRAY, del_rect)
        del_surf = self.font.render("Del", True, BLACK)
        del_rect_surf = del_surf.get_rect(center=del_rect.center)
        self.screen.blit(del_surf, del_rect_surf)

        m_key_x = row3_start_x + 6 * (key_width + 5)
        m_key_right_edge = m_key_x + key_width
        enter_x = m_key_right_edge + 5
        enter_y = KEYBOARD_Y_BASE + (2 * (key_height + 5))

        enter_rect = pygame.Rect(enter_x, enter_y, new_key_width, key_height)
        pygame.draw.rect(self.screen, LIGHT_GRAY, enter_rect)
        enter_surf = self.font.render("Enter", True, BLACK)
        enter_rect_surf = enter_surf.get_rect(center=enter_rect.center)
        self.screen.blit(enter_surf, enter_rect_surf)

    def _trigger_warning_box(self, message):
        self.warning_message = message.upper()
        self.warning_box_target_y = 15
        self.warning_box_y = 10
        self.warning_box_timer = 1500

    def draw_and_update_warning_box(self, dt_sec):
        if self.warning_box_timer > 0:
            self.warning_box_timer -= (dt_sec * 1000)
            if self.warning_box_timer <= 0:
                self.warning_box_target_y = -40

        if self.warning_box_y != self.warning_box_target_y:
            move_dist = self.WARNING_BOX_SPEED * dt_sec
            if self.warning_box_y < self.warning_box_target_y:
                self.warning_box_y = min(self.warning_box_y + move_dist, self.warning_box_target_y)
            else:
                self.warning_box_y = max(self.warning_box_y - move_dist, self.warning_box_target_y)

        if self.warning_box_y > -40:
            text_surf = self.small_font.render(self.warning_message, True, BG_COLOR)
            text_size = text_surf.get_size()

            box_width = text_size[0] + 20
            box_height = text_size[1] + 10

            board_center_x = 430
            box_x = board_center_x - (box_width / 2)

            rect = pygame.Rect(box_x, self.warning_box_y, box_width, box_height)
            pygame.draw.rect(self.screen, BLACK, rect)
            text_rect = text_surf.get_rect(center=rect.center)
            self.screen.blit(text_surf, text_rect)

    def draw_game_state(self):
        dt_ms = self.clock.tick(60)
        dt_sec = dt_ms / 1000.0

        self.screen.fill(BG_COLOR)

        if not self.game_running:
            return

        for i in range(len(self.bounce_state)):
            if self.bounce_state[i] > 0:
                self.bounce_state[i] -= dt_ms
                if self.bounce_state[i] < 0: self.bounce_state[i] = 0

        if self.shake_state > 0:
            self.shake_state -= dt_ms
            if self.shake_state < 0: self.shake_state = 0

        all_flips_done = True
        if self.flipping_row_index != -1:
            player_data = self.game_state[f'player_{self.my_player_id}'] # Dùng ID 0 hoặc 1
            feedback = player_data['feedbacks'][self.flipping_row_index]
            guess = player_data['guesses'][self.flipping_row_index]

            for i in range(5):
                if self.flip_state[i] > 0:
                    all_flips_done = False
                    old_time = self.flip_state[i]
                    self.flip_state[i] -= dt_ms
                    half = self.flip_time / 2
                    if old_time > (self.flip_time + (i * self.flip_delay) - half) and self.flip_state[i] <= (self.flip_time + (i * self.flip_delay) - half):
                        letter = guess[i]
                        fb = feedback[i]
                        current_key_color = self.key_colors.get(letter, LIGHT_GRAY)
                        if fb == 'correct': self.key_colors[letter] = GREEN
                        elif fb == 'present' and current_key_color != GREEN: self.key_colors[letter] = YELLOW
                        elif fb == 'absent' and current_key_color not in (GREEN, YELLOW): self.key_colors[letter] = DARK_GRAY
                    if self.flip_state[i] < 0: self.flip_state[i] = 0
            if all_flips_done:
                self.flipping_row_index = -1

        if self.my_player_id != -1:
            opponent_id = 1 - self.my_player_id # Tính đối thủ (0 hoặc 1)
            self.draw_opponent_sidebar(opponent_id, x_offset=20)

        if self.my_player_id != -1:
            self.draw_board_for_player(self.my_player_id, x_offset=130) # Dùng ID 0 hoặc 1

        self.draw_keyboard()

        self.draw_and_update_warning_box(dt_sec)

        pygame.display.flip()

    def _submit_guess(self):
        if len(self.current_guess) == 5:
            self.network_client.send_message({
                'action': 'guess',
                'word': self.current_guess
            })
            self.bounce_state = [0] * 5
        else:
            self.shake_state = self.shake_time
            self._trigger_warning_box("Chưa đủ 5 chữ cái")

    def handle_input(self, event):
        if not self.game_running or self.game_over_screen_active or self.game_over_pending:
            return

        if event.type == pygame.MOUSEBUTTONDOWN:
            x, y = event.pos

            keyboard = ["QWERTYUIOP", "ASDFGHJKL", "ZXCVBNM"]
            key_width = 45
            key_height = 55

            board_center_x = 430
            row1_width = (10 * key_width + 9 * 5)
            start_x = board_center_x - (row1_width / 2)

            for row, keys in enumerate(keyboard):
                row_offset = row * 35
                current_start_x = start_x + row_offset
                for col, key in enumerate(keys):
                    rect = pygame.Rect(current_start_x + col * (key_width + 5),
                                       KEYBOARD_Y_BASE + (row * (key_height + 5)),
                                       key_width, key_height)
                    if rect.collidepoint(x, y):
                        if len(self.current_guess) < 5:
                            self.current_guess += key
                            self.bounce_state[len(self.current_guess) - 1] = self.bounce_time
                            return

            new_key_width = key_width * 1.8
            row3_start_x = start_x + (2 * 35)
            del_x = row3_start_x - new_key_width - 5
            del_y = KEYBOARD_Y_BASE + (2 * (key_height + 5))
            del_rect = pygame.Rect(del_x, del_y, new_key_width, key_height)
            if del_rect.collidepoint(x, y):
                if len(self.current_guess) > 0:
                    self.bounce_state[len(self.current_guess) - 1] = 0
                self.current_guess = self.current_guess[:-1]
                return

            m_key_x = row3_start_x + 6 * (key_width + 5)
            m_key_right_edge = m_key_x + key_width
            enter_x = m_key_right_edge + 5
            enter_y = KEYBOARD_Y_BASE + (2 * (key_height + 5))
            enter_rect = pygame.Rect(enter_x, enter_y, new_key_width, key_height)
            if enter_rect.collidepoint(x, y):
                self._submit_guess()
                return

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_BACKSPACE:
                if len(self.current_guess) > 0:
                    self.bounce_state[len(self.current_guess) - 1] = 0
                self.current_guess = self.current_guess[:-1]
            elif event.key == pygame.K_RETURN:
                self._submit_guess()
            elif event.unicode.isalpha():
                if len(self.current_guess) < 5:
                    self.current_guess += event.unicode.upper()
                    self.bounce_state[len(self.current_guess) - 1] = self.bounce_time

    def update_key_colors(self, feedback, guess):
        for i, ch in enumerate(guess):
            fb = feedback[i]
            current_key_color = self.key_colors.get(ch, LIGHT_GRAY)
            if fb == 'correct': self.key_colors[ch] = GREEN
            elif fb == 'present' and current_key_color != GREEN: self.key_colors[ch] = YELLOW
            elif fb == 'absent' and current_key_color not in (GREEN, YELLOW): self.key_colors[ch] = DARK_GRAY

    def process_network_messages(self):
        try:
            while not self.network_client.message_queue.empty():
                msg = self.network_client.message_queue.get_nowait()
                msg_type = msg.get('type')

                if msg_type == 'assign_id':
                    self.my_player_id = msg['player_id'] # Nhận 0 hoặc 1
                    print(f"Server gán cho tôi ID: {self.my_player_id}")

                elif msg_type == 'game_start':
                    print("Game bắt đầu!")
                    self.game_running = True
                    self.game_state['time_left'] = msg['time_limit']
                    self.game_state['total_duration'] = msg['time_limit']

                elif msg_type == 'time_update':
                    self.game_state['time_left'] = msg['time_left']

                elif msg_type == 'state_update':
                    player_id = msg['player_id'] # Nhận 0 hoặc 1
                    guess = msg['guess']
                    feedback = msg['feedback']

                    self.game_state[f'player_{player_id}']['guesses'].append(guess)
                    self.game_state[f'player_{player_id}']['feedbacks'].append(feedback)

                    if player_id == self.my_player_id:
                        self.flipping_row_index = len(self.game_state[f'player_{player_id}']['guesses']) - 1
                        for i in range(5):
                            self.flip_state[i] = self.flip_time + i * self.flip_delay
                        self.current_guess = ""
                    else:
                        pass

                elif msg_type == 'error':
                    print(f"Server error: {msg['message']}")
                    self.shake_state = self.shake_time
                    self._trigger_warning_box(msg['message'])

                elif msg_type == 'game_over':
                    print("Game kết thúc! (Đang chờ lật xong)")
                    self.game_over_pending = True
                    self.game_state['game_over'] = True
                    self.game_state['winner_info'] = msg['data']

        except queue.Empty:
            pass

    def show_game_over_screen(self):
        info = self.game_state['winner_info']
        reason = info['reason']
        winner_id = info['winner_id'] # Đây là 0, 1, hoặc 'draw'
        secret_word = info['secret_word']

        self.screen.fill(BG_COLOR)
        if self.my_player_id != -1:
            opponent_id = 1 - self.my_player_id
            self.draw_opponent_sidebar(opponent_id, x_offset=20)
            self.draw_board_for_player(self.my_player_id, x_offset=130)
        self.draw_keyboard()

        background_copy = self.screen.copy()
        self.screen.blit(background_copy, (0, 0))

        rect_h = 30
        start_y = -rect_h
        end_y = 15
        cur_y = start_y
        animation_speed = 120

        ratings = ["Genius", "Magnificent", "Impressive", "Splendid", "Great", "Phew"]
        banner_text = ""

        my_data = self.game_state[f'player_{self.my_player_id}']
        my_guesses = my_data['guesses']

        if my_guesses and my_guesses[-1] == secret_word:
            banner_text = ratings[len(my_guesses) - 1]
        else:
            banner_text = secret_word

        text_surf = self.small_font.render(banner_text, True, BG_COLOR)
        text_rect_size = text_surf.get_size()
        rect_w = text_rect_size[0] + 20
        rect_x = (SCREEN_WIDTH - rect_w) / 2

        aim_loop = True
        while aim_loop:
            dt_sec = self.clock.tick(60) / 1000.0
            cur_y += animation_speed * dt_sec
            if cur_y >= end_y:
                cur_y = end_y
                aim_loop = False
            self.screen.blit(background_copy, (0, 0))
            rect = pygame.Rect(rect_x, cur_y, rect_w, rect_h)
            pygame.draw.rect(self.screen, BLACK, rect)
            text_rect = text_surf.get_rect(center=rect.center)
            self.screen.blit(text_surf, text_rect)
            pygame.display.flip()

        pause_time = 1000
        time_elapsed = 0
        pause_loop = True
        while pause_loop:
            dt_ms = self.clock.tick(60)
            time_elapsed += dt_ms
            if time_elapsed >= pause_time:
                pause_loop = False
            self.screen.blit(background_copy, (0, 0))
            rect = pygame.Rect(rect_x, end_y, rect_w, rect_h)
            pygame.draw.rect(self.screen, BLACK, rect)
            text_rect = text_surf.get_rect(center=rect.center)
            self.screen.blit(text_surf, text_rect)
            pygame.display.flip()

        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
        overlay.fill(BG_COLOR)
        overlay.set_alpha(200)
        self.screen.blit(overlay, (0, 0))

        message = ""
        if reason == 'disconnect':
            message = "Đối thủ mất kết nối!"
        elif reason == 'solved':
            if winner_id == self.my_player_id: message = "Bạn thắng! (Giải nhanh hơn)"
            else: message = "Bạn thua! (Đối thủ giải nhanh hơn)"
        elif reason == 'timeout':
            scores = info['scores'] # List [score_p0, score_p1]
            my_score = scores[self.my_player_id]
            opponent_id = 1 - self.my_player_id
            opp_score = scores[opponent_id]

            message = f"Hết giờ! Điểm: {my_score} - {opp_score}."
            if winner_id == 'draw': message += " Kết quả HÒA!"
            elif winner_id == self.my_player_id: message += " Bạn THẮNG!"
            else: message += " Bạn THUA!"

        msg_surf = self.font.render(message, True, BLACK)
        msg_rect = msg_surf.get_rect(center=(SCREEN_WIDTH/2, SCREEN_HEIGHT/2 - 50))
        self.screen.blit(msg_surf, msg_rect)

        word_surf = self.font.render(f"Từ bí mật là: {secret_word}", True, BLACK)
        word_rect = word_surf.get_rect(center=(SCREEN_WIDTH/2, SCREEN_HEIGHT/2))
        self.screen.blit(word_surf, word_rect)

        quit_button = Button(SCREEN_WIDTH/2 - 85, SCREEN_HEIGHT/2 + 80, 170, 60, "Quit", self.font, DARK_GRAY, LIGHT_GRAY, BG_COLOR)

        running = True
        while running:
            mouse_pos = pygame.mouse.get_pos()
            if quit_button.rect.collidepoint(mouse_pos):
                quit_button.current_color = quit_button.hover_color
            else:
                quit_button.current_color = DARK_GRAY
            quit_button.draw(self.screen)
            pygame.display.flip()

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                if event.type == pygame.MOUSEBUTTONDOWN:
                    if quit_button.rect.collidepoint(event.pos):
                        running = False

        pygame.quit()
        sys.exit()

    def run(self):
        self.show_status_screen("Đang kết nối đến server...")
        if not self.network_client.connect():
            self.show_status_screen("Kết nối thất bại. Vui lòng chạy server.")
            pygame.time.wait(3000)
            return

        self.show_status_screen("Đã kết nối. Đang chờ người chơi khác...")

        while not self.game_running and not self.game_over_screen_active:
            self.process_network_messages()
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
            self.clock.tick(10)

        while self.game_running:
            self.process_network_messages()
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.game_running = False
                self.handle_input(event)
            self.draw_game_state()

            if self.game_over_pending and self.flipping_row_index == -1:
                self.game_running = False
                self.game_over_screen_active = True

        if self.game_over_screen_active:
            self.show_game_over_screen()

        pygame.quit()
        sys.exit()


if __name__ == "__main__":
    try:
        frontend = MultiplayerFrontend()
        frontend.run()
    except Exception as e:
        print(f"Lỗi: {e}")
        import traceback
        traceback.print_exc()
    finally:
        pygame.quit()
        sys.exit()