"""Worker service: takes jobs from the jobs table (P0-05). For now it only beats."""
import time

from sct.heartbeat import beat

POLL_S = 2


def main() -> None:
    while True:
        beat("worker")
        time.sleep(POLL_S)


if __name__ == "__main__":
    main()
