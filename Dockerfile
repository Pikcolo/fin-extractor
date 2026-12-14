# OCR service (FastAPI + OpenThai OCR บน GPU) — เทียบกับ docs/00-setup-and-usage.md ยังไม่เคย build จริง (ดู docs/18)
# รุ่น Python/torch ตามที่ docs/00 ระบุว่าทดสอบแล้ว: Python 3.13, torch 2.11.0 + torchvision 0.26.0 (cu128)
FROM python:3.13-slim

# opencv ต้องการ libGL/libglib (ใช้ opencv-contrib-python ไม่ใช่ headless ตาม pyproject)
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# torch ลงก่อนจาก index cu128 ไม่งั้น pip อาจดึง build CPU มาทับตอนลงแพ็กเกจถัดไป
RUN pip install --no-cache-dir torch==2.11.0 torchvision==0.26.0 --index-url https://download.pytorch.org/whl/cu128

# editable: config.py หา configs/default.yaml จากตำแหน่งซอร์ส (PROJECT_ROOT) ต้องอยู่ใต้ /app
COPY pyproject.toml README.md ./
COPY src ./src
COPY configs ./configs
COPY assets ./assets
# paddlepaddle รุ่น CPU: ตัวจำแนกทิศทางหน้า (PP-LCNet_x1_0_doc_ori) ใช้ Paddle ถ้าขาด ขั้นเตรียมภาพอ่านทิศทางไม่ได้ (คืนมุม 0 + error)
# ใช้รุ่น CPU เพื่อไม่ชนกับ cuDNN ของ torch (สองตัวนี้ใช้ cuDNN คนละรุ่น อยู่ในโปรเซสเดียวกันไม่ได้ ดู docs/15)
# onnxruntime + pyclipper: ตัวอ่านเสริม OpenThai Text ของชั้นตรวจความครบ (ไม่มี = ข้ามชั้นนี้เงียบ ๆ)
# ส่วนนี้เพิ่มจากการตรวจโค้ดหลังเขียน Dockerfile ครั้งแรก ยังไม่เคย build จริง
RUN pip install --no-cache-dir paddlepaddle \
    && pip install --no-cache-dir -e ".[openthai,api,paddle]" onnxruntime pyclipper

# ไม่รันเป็น root; data/ (งานชั่วคราว) และ models/ (ไม่ได้อยู่ใน image: ใหญ่และไม่ commit) mount เป็น volume
RUN useradd --create-home app && mkdir -p /app/data /app/models && chown -R app:app /app/data
USER app

ENV PYTHONUNBUFFERED=1 \
    FIN_API_HOST=0.0.0.0
EXPOSE 8000
CMD ["python", "-X", "utf8", "-m", "fin_extractor.api", "--config", "configs/docker.yaml"]
