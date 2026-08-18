import hashlib


def do_work(payload: dict, iterations: int = 1000) -> dict:
    message = str(payload.get("message", ""))
    iterations = max(1, min(int(iterations), 100_000))
    value = message.encode()
    for _ in range(iterations):
        value = hashlib.sha256(value).digest()
    return {"message": message, "iterations": iterations, "digest": value.hex()}
