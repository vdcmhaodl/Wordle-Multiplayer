from backend import WordleGame
from frontend import WordleFrontend
def load_word_list():
    with open("words.txt") as f:
        return [line.strip().upper() for line in f.readlines()]
def main():
    word_list = load_word_list()
    frontend = WordleFrontend(word_list)
    frontend.run()
if __name__ == "__main__":
    main()