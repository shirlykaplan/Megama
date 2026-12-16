"""Runs several StudyFlow clients at the same time (each in its own thread) against a running server."""

import logging
import os
import threading
from collections import Counter

NUM_CLIENTS = 10

os.environ["STUDYFLOW_AUTOMATION"] = "1"

import client_gui  # noqa: E402  (the real client of the project)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(threadName)s] %(message)s", datefmt="%H:%M:%S")

results = []
results_lock = threading.Lock()
start_together = threading.Event()


def run_one_client():
    start_together.wait()
    try:
        outcome = client_gui.run_client()
    except BaseException as exc:
        outcome = f"CRASHED: {exc}"
    with results_lock:
        results.append(outcome)


def main():
    threads = [threading.Thread(target=run_one_client, name=f"client-{i}") for i in range(NUM_CLIENTS)]
    for thread in threads:
        thread.start()
    logging.info("starting %d clients at once", NUM_CLIENTS)
    start_together.set()
    for thread in threads:
        thread.join()

    print(f"\nFinished {NUM_CLIENTS} clients:")
    for outcome, count in sorted(Counter(str(r).split(":")[0] for r in results).items()):
        print(f"  {outcome}: {count}")


if __name__ == "__main__":
    main()
