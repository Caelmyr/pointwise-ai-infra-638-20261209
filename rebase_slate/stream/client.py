"""Paced client used by operators to replay one complete receipt at a time."""
import os
import select
import subprocess
import time
from contextlib import contextmanager
from dataclasses import dataclass

from .contract import Bad
from .lines import MAX_RECORD
from .messages import read_receipt


class ReplayError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class ChildReceipt:
    body: bytes
    seconds: float


class ReceiptClient:
    def __init__(self, child, chunk, timeout):
        self.child = child
        self.chunk = chunk
        self.timeout = timeout
        self.pending = bytearray()
        self.request_number = 0

    def request(self, body):
        self.request_number += 1
        data = body if body.endswith(b'\n') else body + b'\n'
        expires = time.monotonic() + self.timeout
        started = time.monotonic()
        for i in range(0, len(data), self.chunk):
            self._send(memoryview(data)[i:i + self.chunk], expires)
        line = self._receive(expires)
        try:
            read_receipt(line)
        except Bad as exc:
            raise ReplayError(f'request {self.request_number}: {exc}') from exc
        return ChildReceipt(line, time.monotonic() - started)

    def _remaining(self, expires):
        return max(0, expires - time.monotonic())

    def _send(self, data, expires):
        fd = self.child.stdin.fileno()
        while data:
            _, writable, _ = select.select([], [fd], [], self._remaining(expires))
            if not writable:
                raise ReplayError(f'request {self.request_number}: input write timed out')
            try:
                count = os.write(fd, data)
            except BrokenPipeError as exc:
                raise ReplayError(f'request {self.request_number}: input pipe closed') from exc
            except BlockingIOError:
                continue
            data = data[count:]

    def _receive(self, expires):
        fd = self.child.stdout.fileno()
        while True:
            split = self.pending.find(b'\n')
            if split >= 0:
                if split > MAX_RECORD:
                    raise ReplayError('oversized receipt')
                line = bytes(self.pending[:split + 1])
                del self.pending[:split + 1]
                return line
            if len(self.pending) > MAX_RECORD:
                raise ReplayError('oversized receipt')
            readable, _, _ = select.select([fd], [], [], self._remaining(expires))
            if not readable:
                raise ReplayError(f'request {self.request_number}: receipt timed out')
            data = os.read(fd, 8192)
            if not data:
                raise ReplayError(f'request {self.request_number}: child closed output')
            self.pending.extend(data)

    def finish(self):
        self.child.stdin.close()
        if self.pending:
            raise ReplayError('extra bytes after last receipt')
        try:
            status = self.child.wait(timeout=self.timeout)
        except subprocess.TimeoutExpired as exc:
            raise ReplayError('child did not exit after EOF') from exc
        if status:
            raise ReplayError(f'child exited with status {status}')
        if os.read(self.child.stdout.fileno(), 1):
            raise ReplayError('extra output after last receipt')


@contextmanager
def child_client(command, chunk, timeout):
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0) as child:
        os.set_blocking(child.stdin.fileno(), False)
        client = ReceiptClient(child, chunk, timeout)
        try:
            yield client
            client.finish()
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()
