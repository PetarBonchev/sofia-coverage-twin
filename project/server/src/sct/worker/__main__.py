"""Worker service: takes jobs from the job table and runs them."""
import time

import psycopg

from sct import jobs
from sct.heartbeat import beat
from sct.settings import database_url

POLL_S = 0.1


def main() -> None:
    while True:
        try:
            with psycopg.connect(database_url()) as conn:
                jobs.recover(conn)
                while True:
                    beat("worker")
                    if not jobs.run_next(conn):
                        time.sleep(POLL_S)
        except psycopg.OperationalError:
            time.sleep(POLL_S)


if __name__ == "__main__":
    main()
