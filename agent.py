import argparse
import json
import os
import re
import socket
import time
from pathlib import Path


class Agent:
    def __init__(self, name):
        self.name = name
        self.directory = Path("/tmp") / f"gb-ipc-{os.getuid()}"
        self.directory.mkdir(mode=0o700, exist_ok=True)
        self.path = self.directory / f"{name}.sock"

    def broadcast(self, sock, number):
        message = {"type": "HELLO", "sender": self.name, "data": number}
        data = json.dumps(message).encode("utf-8")

        for peer in sorted(self.directory.glob("*.sock")):
            if peer == self.path:
                continue
            try:
                sock.sendto(data, str(peer))
                print(f"[{self.name}] SEND -> {peer.stem}: {message}", flush=True)
            except OSError as error:
                print(f"[{self.name}] Cannot reach {peer.stem}: {error}", flush=True)

    def receive(self, sock):
        try:
            data, _ = sock.recvfrom(4096)
        except TimeoutError:
            return

        try:
            message = json.loads(data.decode("utf-8"))
            if not isinstance(message, dict):
                return
            print(f"[{self.name}] RECV <- {message.get('sender')}: {message}", flush=True)
        except (UnicodeDecodeError, json.JSONDecodeError):
            print(f"[{self.name}] Invalid message", flush=True)

    def run(self):
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as sock:
            try:
                sock.bind(str(self.path))
            except OSError as error:
                raise SystemExit(f"Cannot bind {self.path}: {error}") from error

            try:
                sock.settimeout(0.5)
                print(f"[{self.name}] Agent started: {self.path}", flush=True)

                number = 1
                next_send = 0.0

                while True:
                    if time.monotonic() >= next_send:
                        self.broadcast(sock, number)
                        number += 1
                        next_send = time.monotonic() + 3

                    self.receive(sock)
            except KeyboardInterrupt:
                print(f"\n[{self.name}] Agent stopped", flush=True)
            finally:
                self.path.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Local blockchain agent")
    parser.add_argument("name")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,20}", args.name):
        parser.error("Use 1-20 letters, digits, underscores or hyphens.")
    Agent(args.name).run()
