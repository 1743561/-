"""指数退避 + 抖动的重试：只对可重试异常重试，最多 attempts 次。"""
import random
import time


def retry_call(fn, attempts=3, base_delay=0.5, max_delay=8.0, jitter=True,
               retry_on=(Exception,)):
    if attempts < 1:
        raise ValueError("attempts must be >= 1")
    for i in range(attempts):
        try:
            return fn()
        except retry_on:
            if i == attempts - 1:
                raise
            delay = min(max_delay, base_delay * (2 ** i))
            if jitter:
                delay = random.uniform(0, delay)
            time.sleep(delay)
