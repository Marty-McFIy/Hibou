"""carnet.py <commande> [arguments] : outil en ligne de commande."""
import json
import sys

from commandes import COMMANDES


def main(argv):
    if not argv or argv[0] not in COMMANDES:
        print(open("aide.txt", encoding="utf-8").read())
        return 2
    return COMMANDES[argv[0]](json.load(open("carnet.json", encoding="utf-8")), argv[1:])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
