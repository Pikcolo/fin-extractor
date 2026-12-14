"""RQ worker (ใช้ใน container Linux; RQ Worker ใช้ fork ไม่ทำงานบน Windows)"""
import os

from redis import Redis
from rq import Queue, Worker

from app.queueing import _get_runtime

if __name__ == "__main__":
    _get_runtime()  # สร้าง repo/config จาก env ล่วงหน้า
    conn = Redis.from_url(os.environ["REDIS_URL"])
    Worker([Queue("ocr", connection=conn)], connection=conn).work()
