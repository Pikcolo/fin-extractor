# 15 · Flow ทั้งระบบ (pipeline + FastAPI service)

> เขียนเมื่อ 2026-12-12 จากโค้ดที่ commit `67daa35` (branch `feature/fastapi-service`) ทุกข้อความตรวจกับโค้ดโดยการอ่าน ไม่ได้รัน pipeline/OCR/LLM/service
> ที่ไหนอ้างเทสต์ จะบอกชื่อเทสต์ ที่ไหนไม่มีเทสต์และไม่ได้ตรวจ จะเขียนว่า "ยังไม่ได้ตรวจ"
> เอกสารนี้ **ไม่ซ้ำ** เอกสารเดิม: ภาพรวมเหตุผล/ผลวัดอยู่ที่ [13-system-overview.md](13-system-overview.md) · แผนและสถานะ service อยู่ที่ [14-fastapi-tdd-plan.md](14-fastapi-tdd-plan.md) · วิธีรันอยู่ที่ [00-setup-and-usage.md](00-setup-and-usage.md) · ดัชนีอยู่ที่ [README.md](README.md)

## สารบัญ

1. [ภาพรวมทั้งระบบ](#1-ภาพรวมทั้งระบบ)
2. [ชั้น API](#2-ชั้น-api) (endpoint · sequence · สถานะงาน · เริ่ม/ปิด service · การลบข้อมูล)
3. [Pipeline ทีละขั้น](#3-pipeline-ทีละขั้น) (ขั้น 1–6)
4. [Process และทรัพยากร](#4-process-และทรัพยากร)
5. [โครงข้อมูลของหนึ่งงาน](#5-โครงข้อมูลของหนึ่งงาน)
6. [ค่าตั้ง (config knobs)](#6-ค่าตั้ง-config-knobs)
7. [กรณีล้มเหลวและกรณีขอบ](#7-กรณีล้มเหลวและกรณีขอบ)
8. [แผนที่โมดูล](#8-แผนที่โมดูล)
9. [ข้อจำกัดและสิ่งที่ยังไม่ทำ](#9-ข้อจำกัดและสิ่งที่ยังไม่ทำ)
10. [ข้อความในเอกสารอื่นที่ไม่ตรงกับโค้ดแล้ว](#10-ข้อความในเอกสารอื่นที่ไม่ตรงกับโค้ดแล้ว)

---

## 1. ภาพรวมทั้งระบบ

service รับไฟล์ครั้งละหนึ่งไฟล์ผ่าน HTTP แล้วรัน flow หลักของ CLI (`python -m fin_extractor sections`) เป็น **subprocess** หนึ่งตัวต่อหนึ่งงาน
ผลสุดท้ายคือ JSON ตาม schema `ExtractionResult` ที่ child เขียนลงดิสก์ แล้ว API อ่านกลับมาตอบ
service จริง (`create_cli_app`) **รอจนงานจบแล้วตอบใน request เดียว** (HTTP 200 ทั้งกรณี `done` และ `failed`)

แผนภาพนี้แยกตาม process (กล่อง subgraph = process ระบบปฏิบัติการคนละตัว) และบอกว่าแต่ละขั้นใช้ CPU, GPU หรือเรียก Ollama

```mermaid
flowchart TD
    CL["Client<br/>curl หรือ Swagger UI"]

    subgraph PA["Process A - API server uvicorn - CPU"]
        A1["FastAPI handler<br/>ตรวจชนิด ว่าง ขนาด"]
        A2["TaskStore<br/>dict ในหน่วยความจำ + คิว"]
        A3["Worker thread เดียว<br/>ทำทีละงาน"]
        A4["SubprocessRunner<br/>copy ไฟล์ เปิด child ตั้ง timeout"]
        A5["Sweeper thread<br/>ลบงานหมดอายุ"]
    end

    subgraph PB["Process B - child ชื่อ sections"]
        B2["ขั้น 2 preprocess<br/>เรียก grandchild แล้วรอ"]
        B3["ขั้น 3 layout regions<br/>CPU ไม่กี่วินาที"]
        B4["ขั้น 4 OCR OpenThai<br/>torch บน GPU"]
        B4b["ชั้นตรวจความครบ<br/>OpenThai Text onnx บน CPU"]
        B5["ขั้น 5 สกัด rules ก่อน<br/>แล้ว hybrid ถามเฉพาะช่องที่ค้าง"]
        B6["ขั้น 6 ตรวจ check<br/>สถานะ review เขียน JSON"]
    end

    subgraph PC["Process C - grandchild preprocess"]
        C1["โหลดไฟล์ ปรับภาพ<br/>ตัวจำแนกทิศ Paddle"]
    end

    OL["Process D - Ollama<br/>qwen2.5:3b คนละ service"]
    DK[("data 01_input ถึง 05_extract<br/>ใต้ชื่อ task_id")]

    CL -->|"POST file"| A1
    A1 --> A2
    A2 --> A3
    A3 --> A4
    A5 -.->|"expire"| A2
    A4 -->|"Popen"| B2
    B2 -->|"subprocess run"| C1
    C1 --> DK
    B2 --> B3
    B3 --> B4
    B4 --> B4b
    B4b --> B5
    B5 -.->|"HTTP localhost 11434"| OL
    B5 --> B6
    B6 -->|"เขียน hybrid JSON"| DK
    DK -->|"collect อ่าน JSON"| A4
    A4 -->|"results"| A2
    A2 -->|"200 TaskStatus"| CL
```

อ่านแผนภาพ: ขั้น 1 (load) เกิดภายใน Process C ขั้น 6 (validation) เกิดภายใน Process B ในคำสั่ง `extract` เดียวกับขั้น 5 (`cmd_sections` เรียก `a.func(a, cfg)` ตรง ๆ ใน process เดียว ไม่ได้เปิด process ใหม่)

---

## 2. ชั้น API

### 2.1 Endpoint

โค้ด: `src/fin_extractor/api/app.py` · โมเดลตอบ: `src/fin_extractor/api/models.py`

| Method | Path | Request | Response | Status |
|---|---|---|---|---|
| GET | `/health` | ไม่มี | `{"status": "ok"}` | 200 (`test_health_returns_ok_status`) |
| POST | `/api/v1/ocr/extract` | `multipart/form-data` มี field เดียวคือ `file` (ไม่มี `engine`/`wait` ใน service จริง) | service จริง (`create_cli_app`, `always_wait=True`): `TaskStatus` ที่ `status` เป็น `done` หรือ `failed` | **200** ทั้ง done และ failed (`test_always_wait_app_returns_finished_task_at_post_without_any_query_param`, `test_always_wait_app_returns_200_failed_when_runner_raises_and_keeps_validation`) |
| | | | นามสกุลไม่อยู่ใน `SUPPORTED_EXTS` (`.jpg .jpeg .png .tif .tiff .bmp .webp .pdf`) → `detail` ขึ้นต้น "ไม่รองรับไฟล์" | **422** (`test_extract_rejects_unsupported_extension_with_422`) |
| | | | ไฟล์ว่าง (0 ไบต์) → `detail` "ไฟล์ว่าง" | **422** (`test_extract_rejects_empty_file_with_422`) |
| | | | ขนาดเกิน `max_upload_mb` → `detail` "ไฟล์ใหญ่เกินกำหนด" ไม่สร้างงาน | **413** (`test_upload_over_limit_gets_413_and_creates_no_task`; เท่าขีดพอดีรับ: `test_upload_exactly_at_limit_is_accepted`) |
| | | | ไม่ส่ง field `file` | 422 จากการตรวจของ FastAPI เอง (ยังไม่ได้ตรวจด้วยเทสต์) |
| GET | `/api/v1/ocr/tasks/{task_id}` | path = `task_id` (uuid4 hex 32 ตัว) | `TaskStatus` | 200 · **404** `detail` "ไม่พบงาน" เมื่อไม่รู้จัก id หรือหมดอายุแล้ว (`test_get_unknown_task_returns_404`) |

รูป body `TaskStatus`: มี `task_id` กับ `status` เสมอ · มี `results` เฉพาะ `done` (รายการ `ExtractionResult`) · มี `error` เฉพาะ `failed` · คีย์ที่ไม่มีค่าถูกตัดทิ้ง (`test_task_body_keys_are_exactly_those_present_per_status`) · เงินเป็น string (`test_done_result_serializes_money_as_string_and_keeps_null_fields_as_null`)
`status` มี 4 ค่า: `queued` `running` `done` `failed`

`create_app` เปล่า ๆ (ไม่ผ่าน `create_cli_app`) ยังมีโหมดเดิม: POST ตอบ **202** `{"task_id"}` ทันที และมี query `wait=true` เพื่อรอแบบ 200 โหมดนี้ใช้ในเทสต์/ผู้เรียกอื่น service จริงไม่เปิดให้ใช้ (`test_always_wait_openapi_extract_route_has_no_wait_param_and_documents_only_200`)

ฟังที่ `127.0.0.1` เท่านั้น (ค่าคงที่ `HOST` ใน `api/__main__.py` ตั้งใจให้เปลี่ยนไม่ได้ เพราะไม่มี login) พอร์ตตั้งต้น 8000

### 2.2 ลำดับของหนึ่ง request (service จริง)

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant H as FastAPI handler
    participant S as TaskStore
    participant W as Worker thread
    participant R as SubprocessRunner
    participant P as child sections

    C->>H: POST /api/v1/ocr/extract file
    alt นามสกุลไม่รองรับ
        H-->>C: 422
    else นามสกุลรองรับ
        H->>H: อ่านทีละ 64 KiB สะสมขนาด
        alt เกิน max_upload_mb
            H-->>C: 413 ไม่สร้างงาน
        else ไม่เกิน
            alt ไฟล์ว่าง
                H-->>C: 422
            else มีเนื้อหา
                H->>S: submit ชื่อไฟล์ เนื้อหา engine
                S->>S: สร้าง temp root task_id เขียนไฟล์
                S->>S: status queued ใส่คิว
                H->>H: poll store.get ทุก 0.05 วินาที
                W->>S: ดึง task_id จากคิว
                S->>S: status running
                W->>R: runner path engine
                R->>R: copy ไฟล์เข้า data 01_input task_id
                R->>P: Popen sections --engine openthai --llm hybrid
                alt จบก่อน timeout และ exit 0
                    P-->>R: เขียน JSON ใน 05_extract hybrid
                    R->>R: collect อ่าน JSON เรียงตามเลขหน้า
                else เกิน timeout_s
                    R->>P: kill ทั้งต้นไม้ process
                    R->>R: raise RuntimeError timed out
                else exit ไม่ใช่ 0
                    R->>R: raise RuntimeError child exit
                end
                R->>R: finally ลบโฟลเดอร์ task_id ใต้ data 5 ที่
                R-->>W: results หรือ exception
                W->>S: validate ExtractionResult
                W->>S: status done หรือ failed + finished_at
                H->>S: เห็นสถานะ done หรือ failed
                H-->>C: 200 TaskStatus
            end
        end
    end
```

จุดที่ตรวจกับโค้ด:

- ตรวจชนิดไฟล์จาก **นามสกุลชื่อไฟล์เท่านั้น** ไม่ได้ดูเนื้อไฟล์ (`app.py` `Path(file.filename).suffix`)
- นับขนาดทีละก้อนและหยุดทันทีที่เกินเพดาน (`CHUNK_BYTES` = 64 KiB เป็นค่าจำกัดหน่วยความจำต่อครั้ง ไม่กระทบผล) แต่ Starlette รับ body เข้ามาก่อนถึง handler แล้ว จึงกันหน่วยความจำของ handler ไม่ใช่การรับข้อมูล ([14](14-fastapi-tdd-plan.md) สถานะ)
- `await asyncio.sleep(0.05)` ใน loop รอ จึงไม่บล็อก event loop (`test_waiting_extract_does_not_block_other_requests_and_returns_done_after_release`) ไม่มี timeout ของฝั่ง HTTP เพิ่ม
- `timeout_s` นับจากตอน `communicate()` เริ่ม (หลังเริ่ม child) **ไม่นับเวลารอคิว** และครอบทั้ง child: โหลดโมเดล + preprocess + OCR + coverage + สกัด
- `cleanup` อยู่ใน `finally` ของ `SubprocessRunner.__call__` จึงทำงานทั้งกรณีสำเร็จ ล้มเหลว และ timeout (`test_task_data_is_deleted_even_when_cli_fails`, `test_task_data_is_deleted_from_every_stage_folder_after_success`)
- worker เรียก `ExtractionResult.model_validate` ผลทุกหน้า ถ้า schema ไม่ผ่านก็เข้ากรณี `failed` (ข้อความ error = `str(exc)`) ตามโค้ด ไม่มีเทสต์เฉพาะ
- ข้อความ `error` ไม่มี traceback (`test_task_fails_without_traceback_when_runner_raises`): `child timed out after <timeout_s> seconds` หรือ `child exit <code>: <ท้าย stderr 300 ตัวอักษร>`

### 2.3 สถานะของงานและใครลบอะไรเมื่อไหร่

```mermaid
stateDiagram-v2
    [*] --> queued : submit เขียนไฟล์ใน temp root
    queued --> running : worker หยิบจากคิว
    running --> done : runner คืนผลและผ่าน schema
    running --> failed : exception timeout หรือ child exit ไม่ใช่ 0
    done --> expired : sweeper เรียก expire เมื่อเลย TTL
    failed --> expired : sweeper เรียก expire เมื่อเลย TTL
    expired --> [*] : ลบ task จากหน่วยความจำและลบโฟลเดอร์ temp
```

`expired` ไม่ใช่ค่า `status` ที่ client เห็น: งานที่หมดอายุถูกลบออกจาก dict แล้ว GET ได้ 404 (`test_expire_removes_finished_task_and_its_temp_dir_after_ttl`)

| ใครลบ | อะไร | เมื่อไหร่ |
|---|---|---|
| `SubprocessRunner` (`finally`) | โฟลเดอร์ `{task_id}` ใต้ `data/01_input`, `02_preprocess`, `03_sections`, `04_ocr`, `05_extract` | ทันทีหลัง child จบ/ล้ม/ถูกฆ่า (หลังอ่าน JSON เข้าหน่วยความจำแล้ว) |
| `TaskStore.expire()` (เรียกโดย sweeper) | รายการงานใน dict + โฟลเดอร์ `{temp}/fin_extractor_api/{task_id}` (ไฟล์อัปโหลด + โฟลเดอร์ `out/` ว่าง) | เฉพาะงานที่มี `finished_at` และ `now - finished_at > ttl_seconds` (`queued`/`running` ไม่หมดอายุ) |
| `TaskStore.__init__` | ทุกอย่างใต้ temp root ตั้งต้น | ตอนสร้าง store (เฉพาะเมื่อไม่ได้ส่ง `root` เอง: `test_store_never_wipes_an_explicitly_passed_root`) |
| `sweep_orphan_datasets` | โฟลเดอร์ที่ชื่อตรง `[0-9a-f]{32}` เป๊ะ ใน 5 โฟลเดอร์ข้อมูล | ตอนสร้าง app (`test_cli_app_creation_sweeps_orphan_task_datasets_but_keeps_named_datasets`) |

sweeper ตื่นทุก `sweep_interval_s` ซึ่งใน `create_cli_app` ค่าตั้งต้น = `ttl_seconds` (ไม่เพิ่มตัวเลขใหม่) จึงงานที่จบแล้วอยู่ได้นานสุด **ราว 2 เท่าของ TTL** (1800 → ไม่เกิน ~3600 วินาที) นาฬิกาเป็น `time.monotonic`

### 2.4 เริ่มและปิด service

```mermaid
flowchart TD
    S0["uvicorn เรียก create_cli_app<br/>factory ผ่าน python -m fin_extractor.api"]
    S1["load_config<br/>default.yaml + --config ถ้ามี"]
    S2["sweep_orphan_datasets<br/>ลบ dataset ชื่อ hex 32 ตัวใน 5 โฟลเดอร์"]
    S3["อ่าน ttl_seconds และ max_upload_mb<br/>max_upload_bytes = MB x 1024 x 1024"]
    S4["make_cli_runner<br/>timeout_s extractor ตรวจว่า rules หรือ hybrid"]
    S5["TaskStore.__init__<br/>ล้าง temp root ตั้งต้น แล้วเริ่ม worker thread"]
    S6["create_app always_wait=True<br/>sweep_interval = ttl"]
    S7["lifespan เริ่ม<br/>เริ่ม sweeper thread"]
    S8["รับ request"]
    S9["lifespan จบ<br/>stop.set และ join sweeper"]
    S10["worker thread เป็น daemon<br/>ไม่มีขั้นรอ ไม่มีการลบตอนปิด"]

    S0 --> S1 --> S2 --> S3 --> S4 --> S5 --> S6 --> S7 --> S8
    S8 -->|"ปิด service"| S9
    S9 --> S10
```

ตอนปิด: lifespan หยุดเฉพาะ sweeper ส่วน worker เป็น daemon thread ที่ตายพร้อม process และไม่มีโค้ดลบอะไรตอนปิด ของที่ค้างจะถูกเก็บตอนเริ่มรอบหน้า (ดู 2.5)

### 2.5 การลบข้อมูลและช่วงที่ยังมีข้อมูลค้าง

```mermaid
flowchart TD
    U1["upload เข้า temp root<br/>ตอน submit"]
    U2["runner copy เข้า data 01_input<br/>child สร้างภาพและผลใน data 02 ถึง 05"]
    U3["child จบ ล้ม หรือถูกฆ่า"]
    U4["finally ลบ data ของ task_id 5 ที่"]
    U5["ผล JSON อยู่ในหน่วยความจำ<br/>ไฟล์อัปโหลดยังอยู่ใน temp root"]
    U6["TTL เลย แล้ว sweeper ตื่น<br/>expire ลบ dict และ temp"]
    U7["ไม่มีใครลบ"]
    U8["โปรเซสถูกฆ่ากลางงาน"]
    U9["เริ่ม service รอบหน้า<br/>wipe temp root และ sweep data"]

    U1 --> U2 --> U3 --> U4 --> U5 --> U6
    U2 -.->|"ถ้า API ถูกฆ่า"| U8
    U8 --> U9
    U5 -.->|"ช่วงรอ TTL"| U7
```

ช่วงที่ข้อมูลเอกสารยังอยู่บนเครื่อง (ตรวจจากโค้ด):

1. **ตั้งแต่ submit จนถึง expire**: ไฟล์อัปโหลดต้นฉบับ `{temp}/fin_extractor_api/{task_id}/{ชื่อไฟล์}` ไม่ถูกลบตอน runner จบ (cleanup ลบเฉพาะใต้ `data/`) ถูกลบเมื่อ `expire()` เท่านั้น จึงค้างได้ราว 1–2 เท่าของ TTL หลังงานจบ
2. **ตั้งแต่เริ่มงานจนถึงจบ child**: ภาพ preprocess, crop, ข้อความ OCR (`.md`) ใต้ `data/…/{task_id}/` และสำเนาไฟล์ใน `01_input`
3. **ผลลัพธ์ใน RAM** จน expire: ใครรู้ `task_id` ก็ GET ได้ (ไม่มี auth; id สุ่ม uuid4) `raw_text` ไม่อยู่ใน JSON เพราะ `cmd_extract` ไม่รับ `--keep-raw` มาจาก service (`extract_stage_argv` ไม่ส่ง)
4. **โปรเซสตายกลางงาน**: ข้อมูลใต้ `data/` และ temp ค้างจนเริ่ม service รอบหน้า (แล้วถูกล้างตามตาราง 2.3)
5. `shutil.rmtree(..., ignore_errors=True)` ทุกที่ ถ้าลบไม่สำเร็จ (เช่น ไฟล์ถูกล็อกบน Windows) จะเงียบ ยังไม่ได้ตรวจกรณีนี้
6. ข้อความที่สกัดถูกส่งไป Ollama ที่ `localhost:11434` (เครื่องเดียวกัน ตาม `llm_extractor.base_url`) ในโหมด hybrid

---

## 3. Pipeline ทีละขั้น

ลำดับขั้นในคำสั่ง `sections` (โค้ด `cli.py` `cmd_sections`, ชื่อขั้นใน `sections/flow.py` `STAGES`): `preprocess → layout → images → ocr → extract` เมื่อใช้ผัง `regions` (ค่าตั้งต้น) ขั้น `images` **ไม่ทำงาน** (`variants = ()` เมื่อ variant คือ `regions-luma`) service ไม่ส่ง `--from/--to/--only/--redo` จึงรันครบทุกขั้นกับ dataset ใหม่เสมอ

คำสั่งที่ service ประกอบ (จาก `make_cli_runner`): `python -X utf8 -m fin_extractor [--config X] sections 01_input/{task_id} --engine openthai --llm hybrid`

### 3.0 ตัวควบคุมขั้นของ `cmd_sections`

```mermaid
flowchart TD
    Q0["cmd_sections"]
    Q1{"layout เป็น regions<br/>และ variant เป็น luma ?"}
    Q1x["ออกด้วยข้อความ error<br/>ถ้า variant ไม่ใช่ luma"]
    Q2["ตั้ง variant = regions-luma"]
    Q3{"from มาหลัง to ?"}
    Q4["รัน preprocess ใน process ใหม่<br/>ถ้าไม่ผ่านออก preprocess ล้ม"]
    Q5{"พบภาพ final ใน 02_preprocess ?"}
    Q6["ขั้น layout<br/>run_dataset ทำใหม่ทุกครั้ง"]
    Q7["ขั้น images ข้าม<br/>เพราะ regions-luma"]
    Q8["ขั้น ocr<br/>read_dataset แล้ว check_dataset"]
    Q9["ขั้น extract<br/>เรียก cmd_extract ใน process เดียวกัน"]
    Q10["แจ้งเตือนถ้าตรวจทิศไม่ได้<br/>พิมพ์ที่อยู่ผล"]

    Q0 --> Q1
    Q1 -->|"ไม่ใช่"| Q1x
    Q1 -->|"ใช่"| Q2 --> Q3
    Q3 -->|"ใช่"| Q1x
    Q3 -->|"ไม่"| Q4 --> Q5
    Q5 -->|"ไม่พบ"| Q1x
    Q5 -->|"พบ"| Q6 --> Q7 --> Q8 --> Q9 --> Q10
```

กติกา "ข้ามถ้าผลยังใช้ได้" (`sections/flow.py`) มีไว้ให้รันซ้ำ: layout/images ตรวจพารามิเตอร์และเวลาไฟล์ · ocr ตรวจลายนิ้วมือผัง + `complete` · extract ทำใหม่เสมอ สำหรับ service ที่ dataset ใหม่ทุกงาน กติกาเหล่านี้ไม่มีผล (ไม่มีผลเก่าให้ข้าม) ยกเว้นขั้น layout ที่ regions ทำใหม่ทุกครั้งอยู่แล้ว

### 3.1 ขั้น 1–2: load และ preprocess (CPU, Process C)

โค้ด: `io/loader.py` · `stages.py` `prepared_pages` · `preprocessing/pipeline.py` · `cli.py` `cmd_preprocess`

```mermaid
flowchart TD
    P0["cmd_preprocess<br/>วนทุกไฟล์ในโฟลเดอร์"]
    P1{"settings.json ตรงกับค่าที่ขอ<br/>และมีภาพครบทุกหน้า<br/>และไม่ --force ?"}
    P2["ใช้ภาพ final ที่เก็บไว้"]
    P3{"มี settings เก่าที่ไม่ตรง ?"}
    P3x["ValueError ให้เปลี่ยน profile หรือ --force"]
    P4["load_pages<br/>PDF render 300 dpi ภาพโหลดตรง ๆ"]
    P5["keep_color true<br/>คงภาพสี"]
    P6["upscale ถ้าด้านยาว น้อยกว่า 1600"]
    P7["ตรวจทิศ 0 90 180 270<br/>ตัวจำแนกของ Paddle แล้วหมุน"]
    P8["deskew ไม่เกิน 15 องศา"]
    P9["denoise none clahe false<br/>binarize none remove_borders false<br/>ข้ามหมด"]
    P10["เขียน final p N png<br/>และ p N meta json และ settings json"]

    P0 --> P1
    P1 -->|"ใช่"| P2
    P1 -->|"ไม่"| P3
    P3 -->|"ใช่ และไม่ force"| P3x
    P3 -->|"ไม่ หรือ force"| P4 --> P5 --> P6 --> P7 --> P8 --> P9 --> P10
```

- `remove_streaks` มีในโค้ดแต่ใน yaml ปิดไว้เป็นคอมเมนต์ (ไม่เปิดในค่าตั้งต้น)
- ถ้าตัวตรวจทิศล้ม: ใช้มุม 0 และบันทึก `orientation_error` ใน `meta.json` แล้ว `cmd_sections` พิมพ์คำเตือนตอนจบ (ภาพอาจตะแคง) ผลยังออกต่อ
- service ไม่มีทางส่ง `--orientation` มือ จึงตรวจทิศได้แค่อัตโนมัติ
- preprocess เขียนหน้าทุกหน้าของ PDF แต่ขั้นถัดไปอ่านเฉพาะหน้า 1 ดู 7 (หลายหน้า)
- ยังไม่ได้ตรวจว่าขั้นตรวจทิศของ Paddle ใช้ GPU หรือ CPU ในกรณีของ service (ในโค้ด `orient.py` ไม่เห็นการเลือก device ตรง ๆ)

### 3.2 ขั้น 3: layout แบบ regions (CPU)

โค้ด: `sections/regions/run.py` `run_page` / `run_dataset` · ค่า: `configs/regions/pipeline.yaml` (ทุกเอกสารใช้ชุดเดียว)

```mermaid
flowchart TD
    G0["ภาพ final 1 หน้า"]
    G1["ย่อเป็นสำเนา ref_dpi 200<br/>ไม่ขยายภาพที่เล็กกว่า"]
    G2["normalize<br/>ตัดเหลือขอบเขตเนื้อหา + ขอบขาว"]
    G3{"mask_codes เปิดอยู่<br/>และพบ QR หรือบาร์โค้ด ?"}
    G3a["ระบายขาวทั้งบนสำเนาและภาพเต็ม<br/>เก็บข้อมูลที่ถอดได้ใน manifest"]
    G4["หาเส้นนอนและเส้นตั้ง<br/>แบ่ง region ตามเส้น<br/>เส้นยาวน้อยกว่า 3 เส้นแบ่งตามช่องว่าง"]
    G5{"โหมด region แรกเป็น generic lines ?"}
    G5a["สร้างตาราง<br/>เส้นตั้งแบ่งช่อง แถวแรกเป็นหัว"]
    G6["merge_ruled<br/>ตารางมีคอลัมน์รวมเป็น region เดียวกับหัว"]
    G7["หดกรอบตามหมึกจริง<br/>ตัดท่อนถ้าสูงกว่า 0.3 ของหน้า"]
    G8{"กรอบว่าง หรือหมึกน้อยกว่า 0.002 ?"}
    G9{"ท่อนมีชิ้นข้อความ ไม่ถึง 4 ?"}
    G10["ข้าม ไม่ส่ง OCR"]
    G11["เขียน crops ภาพ luma<br/>แปะหัวคอลัมน์ซ้ำบนท่อนที่ไม่มีหัว"]
    G12["write_ocr_index<br/>sections.json และ crops index.json"]

    G0 --> G1 --> G2 --> G3
    G3 -->|"ใช่"| G3a --> G4
    G3 -->|"ไม่"| G4
    G4 --> G5
    G5 -->|"ใช่"| G5a --> G6 --> G7
    G5 -->|"ไม่"| G7
    G7 --> G8
    G8 -->|"ใช่"| G10
    G8 -->|"ไม่"| G9
    G9 -->|"ใช่"| G10
    G9 -->|"ไม่"| G11 --> G12
```

- ค่าตัวเลข (200, 0.3, 4, 0.002, 3 เส้น) มาจาก `configs/regions/pipeline.yaml` พร้อมที่มาในคอมเมนต์ของไฟล์นั้น: `ref_dpi` 200 = ภาพฝัง PDF กว้าง 1632 px (A4 ที่ 200 dpi) · `max_piece_frac` 0.3 **ยืม**จาก `MAX_PIECE_FRAC` ของผัง section เดิม ยังไม่ได้วัดกับโหมดนี้ · `min_text_components` 4 วัดบนสแกนทดสอบ 150 ท่อน 2026-11-24 (ท่อนว่างมากสุด 3 ชิ้น) · `min_ink_frac` 0.002 ไม่มีที่มาในคอมเมนต์
- OCR อ่านเฉพาะ **region** (ท่อน) ไม่อ่าน "ช่องตาราง" (`crops/tables/`) ช่องตารางถูกตัดและเก็บคู่ key/value ใน manifest แต่ `write_ocr_index` ไม่ใส่ในผังที่ส่ง OCR (เหตุผลในโค้ด: ข้อความช่องอยู่ใน region เดียวกันแล้ว อ่านซ้ำจะซ้อนสองชุด)
- ล้างโฟลเดอร์ผลของหน้านั้นก่อนเขียนทุกครั้ง (`run_page` ต้นฟังก์ชัน)
- **กรอบเลขภาษี (comb) ไม่อยู่ในขั้นนี้**: `run_page` ไม่เรียกตัวหากรอบเลข (ดู 3.6)

### 3.3 ขั้น 4: OCR และชั้นตรวจความครบ (GPU + CPU)

โค้ด: `sections/read.py` `read_dataset` · `sections/coverage.py` `check_dataset`

```mermaid
flowchart TD
    O0["read_dataset"]
    O1["ตรวจอินพุตทุกไฟล์ก่อนโหลดโมเดล<br/>ไม่มีผังหรือ index ไม่ตรง ออกทันที"]
    O2{"ทุกไฟล์มีผลที่ complete<br/>และลายนิ้วมือผังตรง ?"}
    O2a["ข้ามขั้น ocr ไม่โหลดโมเดล"]
    O3["make_reader openthai<br/>โหลดโมเดล torch บน GPU"]
    O4["วนทีละ section ตามผัง"]
    O5{"keep เป็นเท็จ หรือไม่มีภาพ ?"}
    O5a["บันทึก skipped blank"]
    O6["reader.recognize ภาพ luma<br/>บันทึก .sections.json ทีละภาพ"]
    O7{"เกิด exception ?"}
    O7a["บันทึกที่ทำไว้ แล้วออกด้วยข้อความ<br/>child จบด้วย exit ไม่ใช่ 0"]
    O8["save complete แล้ว write_markdown<br/>.md และ .chunks.json"]

    O0 --> O1 --> O2
    O2 -->|"ใช่"| O2a
    O2 -->|"ไม่"| O3 --> O4 --> O5
    O5 -->|"ใช่"| O5a --> O4
    O5 -->|"ไม่"| O6 --> O7
    O7 -->|"ใช่"| O7a
    O7 -->|"ไม่"| O4
    O4 -->|"ครบทุก section"| O8
```

ชั้นตรวจความครบ (`check_dataset`) ทำต่อทันทีหลังอ่านหลัก (ปิดได้ด้วย `--no-coverage-check` หรือ `coverage_check.enabled: false`) service เปิดไว้:

```mermaid
flowchart TD
    V0["check_dataset"]
    V1{"enabled และ engine ไม่ใช่<br/>openthai-text และไม่ใช่ color ?"}
    V1x["ข้ามชั้นตรวจ"]
    V2["โหลด OpenThai Text onnx บน CPU"]
    V2x["โหลดไม่ได้<br/>พิมพ์ว่าข้ามและไปต่อ ไม่ทำ flow ล้ม"]
    V3["อ่านภาพย่อยชุดเดียวกันซ้ำ<br/>เทียบกับข้อความของตัวอ่านหลัก"]
    V4{"ตัวอ่านเสริมเห็นยอดเงิน วันที่ หรือ<br/>รหัสยาวที่ตัวอ่านหลักไม่เห็น ?"}
    V5["หาจุดแยกซ้ายขวา split_column<br/>แนวว่างใกล้กึ่งกลาง"]
    V6["โหลดตัวอ่านหลักบน GPU<br/>อ่านครึ่งซ้ายและขวาใหม่"]
    V7{"ค่าที่ขาดลดลง ?"}
    V7a["รับผลที่แยก"]
    V7b["คงข้อความเดิม"]
    V8{"ยังขาดยอดเงิน วันที่<br/>หรือเลขภาษีที่ผ่าน checksum ?"}
    V9["flagged แนบข้อความเสริมท้าย .md<br/>supplement openthai-text"]
    V10["เขียน .coverage.json .split.json<br/>และเขียน .md ใหม่"]

    V0 --> V1
    V1 -->|"ไม่"| V1x
    V1 -->|"ใช่"| V2
    V2 -->|"ล้ม"| V2x
    V2 --> V3 --> V4
    V4 -->|"ไม่"| V8
    V4 -->|"ใช่"| V5
    V5 -->|"ไม่มีจุดแยก"| V8
    V5 -->|"มี"| V6 --> V7
    V7 -->|"ใช่"| V7a --> V8
    V7 -->|"ไม่"| V7b --> V8
    V8 -->|"ใช่"| V9 --> V10
    V8 -->|"ไม่"| V10
```

- เลขที่แนบข้อความเสริม: ยอดเงิน, วันที่, เลขภาษีที่ผ่าน checksum (ไม่ใช้ "รหัสทั่วไป" ตัดสินแนบ เพราะตัวอ่านเสริมอ่าน O/0 I/1 เพี้ยนบ่อย) ข้อความเสริมถูกต่อท้าย **หลังท่อนหลักทุกท่อน** ค่าจากตัวอ่านหลักจึงชนะเมื่อมีทั้งคู่
- เมื่อค่าไหนมาจากข้อความเสริมและไม่มี check ยืนยัน สถานะสุดท้ายจะถูกกดจาก `ready` เป็น `check` (ดู 3.5)
- ขั้น OCR/โหลดตัวอ่าน ไม่มี timeout ของตัวเอง ที่ครอบคือ `api.timeout_s` ของ child ทั้งตัว
- engine ของ service คือ `openthai` เสมอ (ตัวอ่านที่ใช้ torch: `TORCH_ENGINES = ("openthai", "openthai21")`)

### 3.4 ขั้น 5: สกัด field (rules ก่อน แล้ว hybrid) — CPU + Ollama

โค้ด: `cli.py` `cmd_extract` → `pipeline.py` `FinanceOCRPipeline.process_raw` → `build_result` → `extract_traced` → `_extract`
`cmd_extract` อ่าน `.md` จาก `04_ocr/{task_id}/openthai/regions-luma/` (ไม่อ่านภาพ) ทีละไฟล์ทีละหน้า

```mermaid
flowchart TD
    E0["ข้อความดิบ .md<br/>ตัดคอมเมนต์ sNN ตัดหัวตารางที่อ่านซ้ำ"]
    E1["extract_fields<br/>rules อ่านฟิลด์แกนกลาง"]
    E2["classify โปรไฟล์ชนิดเอกสาร<br/>จาก aliases และ document_type"]
    E3["ฟิลด์ประจำชนิด<br/>party_blocks ถ้าโปรไฟล์มี"]
    E4["ชื่อผู้ซื้อผู้ขายจากป้าย<br/>unmix_parties assign_addresses"]
    E5["derive_total<br/>remark และ unmapped"]
    E6{"มี LLM ?<br/>llm เป็น hybrid ใน service"}
    E7["ผล rules ล้วน<br/>sources ทุกคีย์ = rules"]
    E8["_extract_hybrid<br/>ดูแผนภาพ 3.4b"]

    E0 --> E1 --> E2 --> E3 --> E4 --> E5 --> E6
    E6 -->|"ไม่มี llm off"| E7
    E6 -->|"hybrid"| E8
```

กลยุทธ์อื่นที่มีในโค้ดแต่ service ไม่ใช้: `--llm on|auto` = `winner` (rules กับ LLM สกัดทั้งชุดแยกกัน แล้วเลือกชุดที่คะแนน check ดีกว่า `>=` เลือก LLM แล้ว `fill_missing`) ใช้ได้จาก CLI `extract` เท่านั้น

#### 3.4b ด่านของ hybrid

โค้ด: `pipeline.py` `_extract_hybrid` · `extraction/hybrid.py` `unresolved_keys` / `merge_llm`

```mermaid
flowchart TD
    H0["run_checks บนผล rules"]
    H1["unresolved<br/>ฟิลด์ required ที่ว่าง + ยอดหลักที่ว่าง<br/>+ ฟิลด์ของ check ที่ไม่ผ่าน<br/>+ vendor.address buyer.address ที่ว่าง"]
    H2{"schema ของโปรไฟล์มี property<br/>ที่ถามได้ ?"}
    H2a["คืนผล rules ไม่เรียก LLM"]
    H3["LLM extract เฉพาะ property ที่ค้าง<br/>พร้อมค่าที่รู้แล้วเป็นบริบท"]
    H3x["exception<br/>llm_failed เป็นจริง คืนผล rules"]
    H4["merge_llm ตรวจทีละคีย์"]
    H5{"ผ่านด่านครบ ?<br/>1 พบในข้อความ<br/>2 สาขาถูกรูปแบบ<br/>3 เลขภาษีผ่าน checksum<br/>4 ไม่ซ้ำกับอีกฝ่าย"}
    H5a["ปัดตก เก็บเหตุผลใน rejected<br/>ช่องนั้นยังว่าง"]
    H6["รับค่าเป็น source llm"]
    H7{"มียอดเงินหรือ items ที่รับ<br/>และคะแนน check รวมแย่ลงกว่า rules ?"}
    H7a["ทิ้งยอดเงินและ items ชุดนั้น<br/>เหตุผล ทำให้ check รวมแย่ลง"]
    H8["ผลรวม + sources + agree<br/>remark ใช้ของ rules เท่านั้น"]

    H0 --> H1 --> H2
    H2 -->|"ไม่มี"| H2a
    H2 -->|"มี"| H3
    H3 -->|"ล้ม"| H3x
    H3 -->|"ได้ผล"| H4 --> H5
    H5 -->|"ไม่ผ่าน"| H5a --> H7
    H5 -->|"ผ่าน"| H6 --> H7
    H7 -->|"ใช่"| H7a --> H8
    H7 -->|"ไม่"| H8
```

เงื่อนไขรับค่าจาก LLM ตาม `merge_llm` (ละเอียดกว่าแผนภาพ):

| เงื่อนไข | ผล |
|---|---|
| คีย์ `items[...]` | แยกจัดการเป็นชุด: รับทั้งชุดเมื่อถาม `items` และ LLM ได้รายการ และ (rules ไม่มีรายการ หรือมี `items[` อยู่ใน unresolved) และไม่มีเซลล์ไหน grounded เป็นเท็จ ไม่งั้นปัด "ไม่พบในข้อความ" |
| rules มีค่าแล้วและไม่อยู่ใน unresolved | ไม่ให้ LLM แตะ (ข้ามเงียบ ๆ ไม่ใช่ปัดตก) |
| ค่า LLM เท่ากับค่า rules | ข้าม |
| `grounded` เป็น False (ไม่พบในข้อความ) | ปัด "ไม่พบในข้อความ" (ถ้า grounded เป็น None = ไม่รู้ ไม่ปัด) |
| `.branch` ผิดรูปแบบสาขา | ปัด "รูปแบบสาขาไม่ถูก" |
| ฟิลด์ลงท้าย `tax_id` ไม่ผ่าน checksum | ปัด "เลขภาษีไม่ผ่าน checksum" |
| `name`/`tax_id`/`address` ของ vendor/buyer เหมือนของอีกฝ่าย | ปัด "ซ้ำกับค่าของอีกฝ่าย" |
| อื่น ๆ | รับเป็นค่า scalar |
| ยอดเงินแกนกลางหรือ items ที่รับ และ `score(merged) < score(rules)` | ทิ้งยอดเงินและ items ทั้งหมดที่เพิ่งรับ ปัด "ทำให้ check รวมแย่ลง" (`score` = จำนวน check ที่ผ่าน ลบจำนวนที่ไม่ผ่าน) ฟิลด์ที่ไม่ใช่ยอดไม่ถูกทิ้งด้วยเหตุนี้ |

ไม่มีเกณฑ์ตัวเลขที่ตั้งเองในด่านเหล่านี้ (ตามคอมเมนต์ใน `hybrid.py`) ข้อความอ้างอิงที่ด่านใช้คือ `"\n".join(lines)` ของข้อความ OCR

**LLM ล้ม:** `self.llm_failed = True` (ตั้งใหม่ทุกหน้าใน `_extract`) ผลเท่ากับ rules ล้วน และ `engine_name` เปลี่ยน `llm:` เป็น `llm-failed:` เช่น `{ชื่อตัวอ่าน}+rules+llm-failed:qwen2.5:3b` ส่วน `status` `review` `checks` และ schema ไม่เปลี่ยน งานยังเป็น `done` (`tests/test_llm_failed_engine.py`: hybrid, winner, และไม่รั่วข้ามหน้า) เมื่อ LLM สำเร็จชื่อคือ `{ชื่อตัวอ่าน}+rules+llm:qwen2.5:3b`

### 3.5 ขั้น 6: validation → สถานะ → review → JSON

โค้ด: `pipeline.py` `assess` / `build_result` · `validation/checks.py` · `validation/scoring.py` `decide_status` · `validation/evidence.py`

```mermaid
flowchart TD
    D0["ผลสกัดของหน้า"]
    D1["run_checks ตามโปรไฟล์<br/>checksum เลขภาษี items_sum<br/>before_vat_plus_vat vat_rate discount<br/>date_range amount_in_words income_rows_sum<br/>ที่ไม่ใช้กับชนิดนี้ passed เป็น null"]
    D2{"ยอดหลัก primary_amount<br/>ว่าง ?"}
    D2a["สถานะ incomplete"]
    D3{"ฟิลด์ required ครบ<br/>และไม่มี check ที่ passed เป็น false<br/>และมี check ผ่านที่ยืนยันตัวเลขได้ ?"}
    D3a["สถานะ ready"]
    D3b["สถานะ check"]
    D4{"สถานะ ready แต่มีค่าจากตัวอ่านเสริม<br/>ที่ระดับหลักฐานไม่ใช่ verified ?"}
    D4a["กดเป็น check"]
    D5["build_field_evidence<br/>แล้ว review_from_evidence<br/>ระดับ conflict missing unverified<br/>verified not_applicable"]
    D6["ExtractionResult<br/>engine checks review status rejected"]
    D7["เขียน 05_extract ... hybrid ไฟล์ p N json<br/>raw_text เป็น null ถ้าไม่ --keep-raw"]

    D0 --> D1 --> D2
    D2 -->|"ใช่"| D2a --> D5
    D2 -->|"ไม่"| D3
    D3 -->|"ใช่"| D3a --> D4
    D3 -->|"ไม่"| D3b --> D5
    D4 -->|"ใช่"| D4a --> D5
    D4 -->|"ไม่"| D5
    D5 --> D6 --> D7
```

เงื่อนไขจริงใน `decide_status`:

| สถานะ | เงื่อนไข |
|---|---|
| `incomplete` | `primary_amount` ของโปรไฟล์ไม่ถูกตั้งเป็น null/ไม่อยู่ใน `not_applicable` และค่าว่าง (ใบกำกับ = `total_amount` · 50 ทวิ = `document_fields.total_paid`) |
| `ready` | ไม่มีฟิลด์ `required` ที่ขาด **และ** มี check ที่ `passed is True` และชื่อไม่อยู่ใน `NOT_CORROBORATING` (`date_range`, `vendor_tax_id_checksum`, `buyer_tax_id_checksum`) **และ** ไม่มี check ใดที่ `passed is False` |
| `check` | กรณีอื่นทั้งหมด |

สถานะคือ "ลำดับความเร่งในการตรวจ" ไม่ใช่การอนุมัติ (เจ้าหน้าที่ตรวจทุกใบ) ไม่มีสถานะ `failed` ในผล (Literal มีแค่ `ready/check/incomplete`)
`assess` ไม่ส่ง `handwritten` ให้ `decide_status` จึงกฎลายมือไม่ทำงานใน flow นี้

ระดับ review รายฟิลด์ (`evidence.py` ลำดับกฎ ข้อแรกที่ตรงชนะ): `missing` (ไม่มีค่า) → `not_applicable` (ชนิดเอกสารไม่มีช่องนั้น) → `conflict` (format ไม่ผ่าน / อยู่ใน check ที่ไม่ผ่าน / ไม่พบในข้อความ / สองแหล่งได้ค่าต่างกัน) → `verified` (มี check ที่ผ่านและยืนยันค่านี้ได้อย่างน้อย 1 ข้อ) → `unverified` ลำดับแสดง: conflict, missing, unverified, verified, not_applicable เลขภาษีไม่มีวันเป็น `verified` (checksum ไม่นับเป็นตัวยืนยัน)

ในเส้นทาง `sections` ไม่เห็นโค้ดที่เขียน `<ไฟล์>_p1.meta.json` ข้างข้อความดิบ (`load_raw` จึงได้ meta ว่าง) ดังนั้น check `reader_complete` (กรณีตัวอ่านชนเพดาน token) **ไม่ถูกเพิ่ม** ในผลของ service ธง `truncated` ยังอยู่ใน `.sections.json`/`.chunks.json` แต่ไม่ไหลเข้าสถานะ (อ่านโค้ด ไม่ได้รันยืนยัน)

### 3.6 สิ่งที่ยังไม่ต่อเข้า flow หลัก และของเก่า

| รายการ | สถานะ | หลักฐาน |
|---|---|---|
| อ่านกรอบเลขภาษี/ช่องตัวเลข (`comb`) | **ไม่ได้ต่อ**ใน flow ของ CLI/service: `read_page_combs` ไม่ถูกเรียกจาก `run_page`, `cmd_sections`, `cmd_extract`; `process_raw(..., comb_reads=None)` ทำให้ `apply_combs` คืน `{}` ใช้เฉพาะในเว็บเดโม `scripts/demo/ocr_demo_app.py` ทั้งที่ `configs/default.yaml` มี `combs.enabled: true, mode: auto, min_cells: 8` (ค่านี้อ่านโดย `pipeline.comb_mode` เมื่อมีผู้เรียกอ่านกรอบเลข) | `grep read_combs/comb_reads/read_page_combs` ใน `src` และ `scripts` |
| ผัง section แบบเดิม (`--layout sections`) และขั้น `images` | ไม่ใช่ค่าตั้งต้น เก็บไว้เทียบ service ไม่ใช้ | `cli.py` help ของ `--layout` |
| ตัวเลือกอ่านทั้งหน้า (Paddle/Typhoon ทั้งหน้า) | ลบแล้ว ไม่มีในโค้ด | `docs/README.md` "อ่านทั้งหน้าแบบเดิม" |
| `--llm on/auto` (strategy `winner`) | มีใน CLI `extract`/`sections` ไม่ใช้ใน service | `pipeline.py` `_extract` |
| engine `openthai21`, `typhoon`, `paddle`, `openthai-text` เป็นตัวอ่านหลัก | มีใน CLI; service ล็อก `openthai` | `create_cli_app(engine="openthai")` |

---

## 4. Process และทรัพยากร

```mermaid
flowchart TD
    T0["Process A uvicorn<br/>event loop + threadpool<br/>worker thread + sweeper thread"]
    T1["Process B child sections<br/>python -X utf8 -m fin_extractor sections"]
    T2["Process C grandchild preprocess<br/>Paddle ตัวจำแนกทิศ"]
    T3["Process D Ollama<br/>ไม่ใช่ลูกของ A หรือ B"]
    T0 -->|"Popen"| T1
    T1 -->|"subprocess run และรอ"| T2
    T1 -.->|"HTTP"| T3
```

| Process | อะไรรันอยู่ | ทรัพยากร | หมายเหตุ |
|---|---|---|---|
| A. API server | handler (async), GET handler (threadpool), worker thread เดียว, sweeper thread | CPU | ทุก thread อยู่ใน process เดียว งาน OCR ไม่รันที่นี่ |
| worker thread (ใน A) | เรียก runner และบล็อกที่ `communicate(timeout)` | CPU | thread เดียว = ทีละงาน ตามเหตุผลเดิมว่าเครื่องเดียว GPU เดียว (`store.py` docstring) |
| B. child `sections` | ขั้น 3 layout, ขั้น 4 OCR (torch + OpenThai บน GPU), ชั้นตรวจ (onnxruntime CPU + โหลดตัวอ่านหลักซ้ำบน GPU เมื่อต้องแยกซ้ายขวา), ขั้น 5–6 สกัดและตรวจ | CPU + GPU | เปิดใหม่ต่องาน จึงโหลดโมเดลทุกงาน (ราว 1 นาทีต่อหน้า ตาม [00](00-setup-and-usage.md); `BITKUB-001.jpg` ~52 วินาที ในเทสต์ integration ที่ติด `slow`) |
| C. grandchild `preprocess` | load + ปรับภาพ + ตรวจทิศ Paddle | ยังไม่ได้ตรวจว่า CPU หรือ GPU | B เปิดด้วย `subprocess.run` และรอจบก่อนไปขั้นถัดไป จึงไม่ทำงานซ้อนกับ OCR |
| D. Ollama | LLM `qwen2.5:3b` ของขั้นสกัด hybrid | ตามที่ Ollama ตั้ง (ยังไม่ได้ตรวจ) | service แยกที่ผู้ใช้เปิดเอง B เรียกผ่าน HTTP `llm_extractor.base_url` |

**ทำไม Paddle กับ torch แยก process:** คอมเมนต์ใน `cli.py` (ก่อน `subprocess.run` ของ preprocess) และ `readers/__init__.py`: cuDNN ของ Paddle (ตัวตรวจทิศ) กับของ torch (OpenThai ขั้น OCR) เป็นคนละรุ่น อยู่ process เดียวกันไม่ได้ จึงให้ preprocess เป็น grandchild ที่ตายก่อน OCR เริ่ม

**timeout ฆ่าอะไร:** `_kill_tree(proc.pid)` ใช้ `psutil` ฆ่าลูกหลานทั้งหมด (`children(recursive=True)`) แล้วฆ่า B เอง (ถ้า C ยังไม่จบก็ถูกฆ่าด้วย) เพราะบน Windows `subprocess` ฆ่าได้แค่ลูกตรง (`test_timeout_kills_grandchild_process_too`) **ไม่ฆ่า** Ollama (ไม่ใช่ลูกหลาน) และไม่ฆ่า worker thread (thread จับ exception แล้วตั้ง `failed`) ว่า Ollama หยุดคำนวณที่ค้างอยู่หรือไม่: ยังไม่ได้ตรวจ

---

## 5. โครงข้อมูลของหนึ่งงาน

`task_id` = `uuid.uuid4().hex` (32 ตัวฐานสิบหกพิมพ์เล็ก) และใช้เป็น **ชื่อ dataset** ตลอด pipeline: `dataset_of(path)` = ชื่อโฟลเดอร์ที่ไฟล์อยู่ (`paths.py`) ทุกขั้นใช้ชื่อ dataset และชื่อไฟล์เดียวกัน

ตัวอย่างงานหนึ่งไฟล์ ชื่อ `doc.jpg` (หนึ่งไฟล์ ไม่เกิน `NEST_OVER` = 2 จึงไม่มีโฟลเดอร์ย่อยต่อไฟล์ ยกเว้นขั้น OCR ที่ใช้ `doc_dir(..., nest=True)` เสมอ):

```text
{temp}/fin_extractor_api/{task_id}/        <- API: submit เขียนไฟล์อัปโหลด  (ลบโดย expire)
    doc.jpg
    out/                                   <- runner สร้าง ว่างเปล่า (CLI จริงไม่เขียนที่นี่)

data/                                      <- paths.data_dir  (ลบโดย runner finally)
  01_input/{task_id}/doc.jpg               <- runner copy2 (argv_factory)
  02_preprocess/{task_id}/default/         <- ขั้น 2
      settings.json  manifest.json
      final/doc_p1.png  doc_p1.meta.json   (PDF หลายหน้า: _p2 ... ด้วย)
  03_sections/{task_id}/default/regions/   <- ขั้น 3
      summary.json  contact_sheet.png      (เขียนเมื่อรันทั้งชุด ไม่ใช้ --only)
      doc/
        01_normalize.png ... 06_pieces.png (ภาพตรวจ ถ้าไม่ปิด debug)
        crops/{NN}_{region}[_tNN]__luma.png  <- ภาพที่ส่ง OCR
        crops/tables/t*_r*_c*__luma.png      <- ช่องตาราง (ไม่ส่ง OCR)
        crops/index.json  sections.json  manifest.json
  04_ocr/{task_id}/openthai/regions-luma/doc/   <- ขั้น 4
      doc_p1.sections.json  doc_p1.md  doc_p1.chunks.json
      doc_p1.coverage.json  doc_p1.split.json   (ชั้นตรวจความครบ; split เมื่อมีการแยก)
  05_extract/{task_id}/openthai/regions-luma/hybrid/   <- ขั้น 5-6
      doc_p1.json                          <- ผลตาม schema (สิ่งที่ API อ่านกลับ)
      manifest.json                        <- ไม่ถูกอ่านกลับ (iter_results ตัดทิ้ง)
```

ถ้า `api.extractor: rules` โฟลเดอร์สุดท้ายคือ `rules/` (`collect` เลือกตาม `extractor`)

| สิ่งที่ถูกส่งกลับ client | สิ่งที่ถูกลบ |
|---|---|
| เนื้อ JSON ของ `05_extract/…/hybrid/*.json` (เรียงตามเลขหน้า) ผ่าน `TaskStatus.results` | โฟลเดอร์ `{task_id}` ใต้ 5 โฟลเดอร์ข้อมูล ลบทันทีหลัง child จบ (`finally`) |
| `raw_text` เป็น null (ไม่ส่ง `--keep-raw`) | temp root `{task_id}` ลบเมื่อ TTL หมด |
| ไม่มีภาพ ไม่มี crop ไม่มี `.md` ส่งกลับ | ผลใน RAM หายเมื่อ expire หรือ restart |

---

## 6. ค่าตั้ง (config knobs)

ไฟล์: `configs/default.yaml` (override ด้วย `python -m fin_extractor.api --config X`; service ส่ง `--config` ต่อให้ child ด้วย `config_path`: `test_cli_app_passes_config_path_to_the_child_command`)

### 6.1 หัวข้อ `api:`

| คีย์ | ค่า | ควบคุมอะไร | ที่มาของตัวเลข |
|---|---|---|---|
| `api.timeout_s` | 120 | วินาทีสูงสุดต่อ child หนึ่งตัว (ไม่นับรอคิว) เกิน = ฆ่าทั้งต้นไม้ แล้ว `failed` | ผู้ใช้เลือก 2026-12-10 (yaml) |
| `api.max_upload_mb` | 10 | เพดานไฟล์อัปโหลด (MB = 1024x1024 ไบต์) เกิน = 413 | ผู้ใช้เลือก 2026-12-12 อิงชุดสแกนจริง ไฟล์ใหญ่สุด 0.33 MB (yaml) |
| `api.ttl_seconds` | 1800 | อายุงานที่จบแล้ว (30 นาที) ก่อน `expire()` ลบ และเป็นช่วงตื่นของ sweeper | ผู้ใช้เลือก 2026-12-12 (yaml) |
| `api.extractor` | `hybrid` | `rules` = ไม่เรียก LLM · `hybrid` = rules นำ LLM เติมช่องที่ค้าง (ต้องมี Ollama + โมเดล) ค่าอื่นเกิด `ValueError` ตอนสร้าง runner | ผู้ใช้เลือก 2026-12-12 (yaml) |

ค่าที่ฝังในโค้ด (ไม่ใช่ config): `engine="openthai"` (`create_cli_app`) · host `127.0.0.1` · พอร์ตตั้งต้น 8000 (`DEFAULT_PORT` ไม่มีที่มาในคอมเมนต์) · `WAIT_POLL_S` 0.05 และ `CHUNK_BYTES` 64 KiB (โค้ดบอกว่ากระทบแค่ latency/หน่วยความจำ ไม่กระทบผล) · ช่วงตื่นของ sweeper = `ttl_seconds` (ตั้งใจไม่เพิ่มตัวเลขใหม่)

### 6.2 ค่าอื่นที่ service flow อ่าน

| คีย์ | ค่า | ควบคุมอะไร | ที่มา |
|---|---|---|---|
| `paths.data_dir` | `data` | รากโฟลเดอร์ 01_input ถึง 05_extract | yaml |
| `loader.pdf_dpi` | 300 | ความละเอียด render PDF | yaml (ไม่มีเหตุผลเฉพาะ) |
| `preprocessing.min_long_side` | 1600 | upscale ถ้าด้านยาวเล็กกว่า | yaml: "ยังไม่ได้วัดผลของขั้นนี้" |
| `preprocessing.fix_orientation` / `deskew` / `max_skew_angle` | true / true / 15.0 | หมุน 90/180/270 ด้วยตัวจำแนกทิศ Paddle · แก้เอียงไม่เกิน 15 องศา | yaml (15.0 ไม่มีที่มาในคอมเมนต์) |
| `preprocessing.denoise` / `clahe` / `binarize` / `remove_borders` | none / false / none / false | ปิดหมด | yaml: NL-means+CLAHE ช้าและไม่ทำให้อ่านได้มากขึ้น วัดกับชุดสังเคราะห์ ([02](02-preprocessing.md)) |
| `preprocessing.keep_color` | true | คงภาพสี | yaml: ภาพสีอ่านค่าสำคัญได้ครบกว่า |
| `openthai.*` | backend `transformers` · `model_dir` `models/OpenThai2.0-OCR-Markdown` · `device` null (cuda ถ้ามี) · `repetition_penalty` 1.1 · `max_tokens` 8744 · `parse_mode` single | ตัวอ่านหลักของขั้น 4 | yaml: 1.1 "ค่าตามตัวอย่างของผู้ทำโมเดล" |
| `coverage_check.enabled` / `engine` | true / `openthai-text` | ชั้นตรวจความครบ | yaml: วัด 2026-11-25 ยอดเงินถูก 27→34 ([04-openthai-ocr.md](04-openthai-ocr.md) §7) |
| `openthai-text.threads` / `retry_empty_det_limit` | 1 / 1920 | ตัวอ่านเสริม CPU: จำนวน thread ตาม model card · ขนาดอ่านซ้ำเมื่อตัวตรวจจับไม่เจอบรรทัด | yaml: 1920 เลือกจากหลักฐานส่วนเดียว (ยอมรับในคอมเมนต์) |
| `llm_extractor.provider` / `base_url` / `model` | `ollama` / `http://localhost:11434` / `qwen2.5:3b` | LLM ของ hybrid | yaml |
| `llm_extractor.temperature` / `max_tokens` / `num_ctx` / `timeout` | 0.0 / 4096 / 8192 / 300 | พารามิเตอร์การเรียก LLM (`timeout` 300 ใช้จริงใน `llm_client.py`) | yaml (ไม่มีที่มาในคอมเมนต์) |
| `validation.amount_tolerance` / `default_vat_rate` | 0.02 / 0.07 | ความคลาดเคลื่อนที่ยอมในการเทียบยอด (บาท) · VAT 7% | yaml: ปัดเศษ / อัตรา VAT |
| `document_kinds`, `document_types`, `core_labels` | (ตารางยาว) | ชนิดเอกสาร โปรไฟล์ required/checks/primary_amount | yaml ระบุ source เป็นรหัสสแกนที่เห็นป้ายนั้น |
| `combs.*` | enabled true · mode auto · min_cells 8 | กรอบเลขภาษี | **ไม่มีผลต่อ service** (ไม่ได้ต่อ ดู 3.6) |
| `configs/regions/pipeline.yaml` | `ref_dpi` 200 · `min_len_frac` 0.25 · `min_lines` 3 · `keep_ruled_tables` true · `min_ink_frac` 0.002 · `min_text_components` 4 · `trim_pad_px` 6 · `max_piece_frac` 0.3 | ผัง region/ตาราง | ที่มาของแต่ละค่าอยู่ในคอมเมนต์ของไฟล์ (บางค่า "ยืม" มา ยังไม่ได้วัดกับโหมดนี้) |

---

## 7. กรณีล้มเหลวและกรณีขอบ

"client เห็น" ของ service จริงคือ HTTP status + body ของ POST (ไม่มีขั้นโพล)

| สถานการณ์ | เกิดอะไรขึ้น | client เห็น | หลักฐาน |
|---|---|---|---|
| นามสกุลไม่รองรับ | ปฏิเสธก่อนอ่านเนื้อไฟล์ ไม่สร้างงาน | 422 "ไม่รองรับไฟล์ …" | `test_extract_rejects_unsupported_extension_with_422` |
| ไฟล์ว่าง | ปฏิเสธ ไม่สร้างงาน | 422 "ไฟล์ว่าง" | `test_extract_rejects_empty_file_with_422` |
| ไฟล์เกิน 10 MB | หยุดอ่านทันทีที่เกิน ไม่สร้างงาน | 413 "ไฟล์ใหญ่เกินกำหนด" | `test_upload_over_limit_gets_413_and_creates_no_task` · `test_cli_app_takes_upload_limit_from_config_in_megabytes` |
| ตรวจ 422/413 ก่อนรอเสมอ | ไม่รอคิวถ้าไฟล์ไม่ผ่าน | เหมือนด้านบน | `test_extract_wait_true_still_rejects_bad_type_with_422_and_oversize_with_413` |
| ไม่มี field `file` | FastAPI ปฏิเสธเอง | 422 รูปแบบของ FastAPI | ยังไม่ได้ตรวจ |
| ไฟล์ชื่อ `.png` แต่เนื้อไม่ใช่ภาพ | ผ่านด่านชนิด (ตรวจแค่นามสกุล) ไปล้มใน child | 200 `failed` พร้อมท้าย stderr ถ้า child exit ไม่ใช่ 0 | อนุมานจากโค้ด ยังไม่ได้ตรวจ |
| timeout 120 วินาที | ฆ่าทั้งต้นไม้ process ลบข้อมูลใน `finally` | 200 `failed` `error` = "child timed out after 120 seconds" (แสดงตามค่า `timeout_s`) | `test_task_fails_and_child_is_killed_when_subprocess_exceeds_timeout` · `test_timeout_kills_grandchild_process_too` |
| child exit ไม่ใช่ 0 (เช่น OCR error กลางทาง `sys.exit` ใน `read_dataset`) | ตั้ง `failed` ลบข้อมูล | 200 `failed` "child exit N: …" ท้าย stderr ไม่เกิน 300 ตัวอักษร | `test_runner_raises_runtime_error_with_stderr_tail_on_nonzero_exit` · `test_always_wait_app_returns_200_failed_when_runner_raises_and_keeps_validation` |
| ผลของ runner ไม่ผ่าน schema | worker จับ exception ตั้ง `failed` | 200 `failed` ข้อความ error ของ pydantic | จากโค้ด ไม่มีเทสต์เฉพาะ |
| Ollama ไม่ขึ้น (เรียกไม่ได้ ใน hybrid) | `llm_failed` เป็นจริง ใช้ผล rules ล้วน | 200 `done` ผลเหมือน `--llm off` และ `engine` ลงท้าย `+llm-failed:qwen2.5:3b` | `test_hybrid_llm_failure_is_marked_in_the_engine_and_result_equals_llm_off` (LLM ปลอมที่ล้ม ไม่ได้ทดสอบ Ollama จริง) |
| Ollama ตอบช้าจนค้าง | LLM timeout ตั้งไว้ 300 วินาที แต่ `api.timeout_s` 120 ตัดก่อน จึงถูกฆ่าทั้ง child | 200 `failed` (timeout) ไม่ตกกลับเป็น rules | อนุมานจากค่าสองตัว ยังไม่ได้ตรวจ |
| ยังไม่ได้ `ollama pull qwen2.5:3b` | ยังไม่ได้ตรวจ ว่าเข้ากรณี `llm_failed` หรือไม่ | — | ยังไม่ได้ตรวจ |
| ชั้นตรวจความครบใช้ไม่ได้ (ไม่มี onnxruntime/โมเดล) | พิมพ์ข้อความแล้วข้ามชั้นนั้น flow ไปต่อ ผลอาจขาดค่าที่ชั้นนี้เคยช่วย | 200 `done` (ไม่มีสัญญาณใน body) | จากโค้ด `coverage.py` ไม่มีเทสต์ |
| อัปโหลดสองไฟล์พร้อมกัน | ทำทีละงาน งานที่สองเป็น `queued` จนงานแรกจบ request ที่สองเปิดค้างระหว่างรอ เวลารอไม่นับเข้า timeout ไม่มีเพดานความยาวคิว | request ที่สองช้า แต่ 200 ปกติ | `test_second_task_stays_queued_until_first_finishes` · `test_waiting_extract_does_not_block_other_requests_and_returns_done_after_release` |
| GET `task_id` ที่ไม่รู้จัก | 404 | 404 "ไม่พบงาน" | `test_get_unknown_task_returns_404` |
| GET หลังหมด TTL | งานถูกลบจาก dict และ temp | 404 | `test_expire_removes_finished_task_and_its_temp_dir_after_ttl` · `test_background_sweeper_removes_expired_task_and_dir_without_manual_expire` · `test_cli_app_expires_finished_task_after_ttl_from_config` |
| restart/โปรเซส API ตายตอนงานรัน | สถานะอยู่ใน RAM จึงหายทั้งหมด client โดนตัดการเชื่อมต่อ ข้อมูลใน temp และ `data/…/{hex32}` ถูกล้างตอนเริ่มรอบหน้า | connection ขาด (ไม่มี body) | `test_store_startup_removes_leftovers_from_earlier_runs_in_default_root` · `test_cli_app_creation_sweeps_orphan_task_datasets_but_keeps_named_datasets` · child ที่ยังรันอยู่หลัง API ตายจะถูกฆ่าหรือไม่: ยังไม่ได้ตรวจ (โค้ดฆ่าต้นไม้เฉพาะตอน timeout) |
| client ตัดการเชื่อมต่อระหว่างรอ | งานอยู่ที่ worker ไม่ผูกกับ connection จึงรันจนจบและอยู่ใน store จน TTL (อ่านผลซ้ำได้ด้วย GET ถ้ารู้ id แต่ id ไม่เคยถูกส่งให้ client ใน body ของโหมด wait) | — | อ่านจากโค้ด/`docs/00` ไม่มีเทสต์ |
| PDF หลายหน้า | preprocess ทำทุกหน้า แต่ layout/OCR/extract อ่านเฉพาะ `*_p1.png` (`page_images` glob `_p1.png`, `read.py` ตั้ง `"page": 1`) ผลมีรายการเดียวคือหน้า 1 | 200 `done` พร้อม `results` 1 รายการ | อ่านจากโค้ด `sections/build.py:29` `sections/read.py` ยังไม่ได้รันยืนยัน |
| ไม่มีผลหน้าใดเลย / หน้าว่าง (ไม่พบ region) | `write_ocr_index` ไม่เขียน `sections.json` ขั้น OCR ออกด้วย "ไม่มีผัง … รัน regions" | น่าจะเป็น 200 `failed` | อนุมานจากโค้ด ยังไม่ได้ตรวจ |
| หลายเธรดยิงพร้อมกันขณะ sweeper ทำงาน | ไม่พบงานหาย (ไม่มี lock) | ปกติ | `test_many_threads_submitting_and_polling_while_sweeper_runs_lose_no_task` |

---

## 8. แผนที่โมดูล

| โมดูล | หน้าที่ |
|---|---|
| `src/fin_extractor/api/app.py` | `create_app` (routes, lifespan, sweeper), `create_cli_app` (ประกอบ service จริง) |
| `src/fin_extractor/api/store.py` | `TaskStore`: dict งาน, คิว, worker thread, `expire`, ล้าง temp root ตอนเริ่ม |
| `src/fin_extractor/api/runner.py` | `SubprocessRunner` (Popen, timeout, kill tree), `make_cli_runner` (argv, copy, collect, cleanup), `sweep_orphan_datasets` |
| `src/fin_extractor/api/models.py` | `TaskStatus`, `ExtractAccepted` (OpenAPI และการตัดคีย์ที่ไม่มีค่า) |
| `src/fin_extractor/api/__main__.py` | `python -m fin_extractor.api` (host/พอร์ต/`--config`) |
| `src/fin_extractor/cli.py` | คำสั่ง `preprocess`, `sections` (ตัวควบคุมขั้น), `extract`, `regions`, `compare`, `schema` |
| `src/fin_extractor/paths.py` | ที่เดียวที่รู้ตำแหน่งโฟลเดอร์ข้อมูลทุกขั้น (`DataPaths`, `dataset_of`) |
| `src/fin_extractor/io/loader.py` | โหลดไฟล์/แปลง PDF เป็นภาพ, `SUPPORTED_EXTS` |
| `src/fin_extractor/stages.py` | `prepared_pages` (cache preprocess), `raw_pages`, `load_raw` |
| `src/fin_extractor/preprocessing/` | ปรับภาพ: upscale, ทิศ (`orient.py` Paddle), deskew ฯลฯ |
| `src/fin_extractor/sections/flow.py` | ชื่อขั้น + กติกา "ผลยังใช้ได้" |
| `src/fin_extractor/sections/regions/` | ผัง regions: QR, region, ตาราง, ตัดท่อน (`run.py`) |
| `src/fin_extractor/sections/read.py` | ขั้น OCR ทีละท่อน เขียน `.sections.json/.md/.chunks.json` |
| `src/fin_extractor/sections/coverage.py` | ชั้นตรวจความครบ (OpenThai Text, แยกซ้ายขวา, ข้อความเสริม) |
| `src/fin_extractor/readers/` | ตัวอ่านทุก engine (`make_reader`, `TORCH_ENGINES`) |
| `src/fin_extractor/pipeline.py` | `FinanceOCRPipeline`: สกัด (rules/hybrid/winner), `assess`, `build_result`, `engine_name`, `llm_failed` |
| `src/fin_extractor/extraction/` | rules (`rule_extractor`, `profile_extractor`...), LLM (`llm_extractor`), `hybrid.py` (ด่านรับค่า LLM), `comb_*` (ไม่ได้ต่อ) |
| `src/fin_extractor/validation/` | `checks.py` (check ตัวเลข), `scoring.py` (สถานะ), `evidence.py` (ระดับ review) |
| `src/fin_extractor/schema.py` | `ExtractionResult` และโครงข้อมูลผลลัพธ์ |
| `src/fin_extractor/llm_client.py` | ตัวเรียก Ollama/OpenAI-compatible (`timeout` จาก config) |
| `configs/default.yaml` · `configs/regions/pipeline.yaml` | ค่าตั้งทั้งหมด (ดู 6) |

---

## 9. ข้อจำกัดและสิ่งที่ยังไม่ทำ

- **สถานะงานอยู่ในหน่วยความจำ** restart แล้วหาย (RQ + Redis ผู้ใช้เลือกไม่ทำตอนนี้ [14](14-fastapi-tdd-plan.md))
- **service ตัวเดียวต่อเครื่อง**: หลาย instance จะล้าง temp root และ `data/…/{hex32}` ของกันและกัน
- **ไม่มี auth** จึงฟังที่ `127.0.0.1` เท่านั้น ใครรู้ `task_id` อ่านผลได้จน TTL
- **ทำทีละงาน** ไม่มีเพดานความยาวคิว และไม่มี timeout ฝั่ง HTTP (request ที่ต่อคิวเปิดค้างจนถึงคิว)
- **ได้แค่หน้าแรกของแต่ละไฟล์**: layout/OCR/extract ผูกกับ `_p1` ข้อความของ [14](14-fastapi-tdd-plan.md) ที่ว่า "ตอบเป็นรายการ ExtractionResult ต่อหน้า" จึงเป็นจริงเฉพาะเมื่อมีหลายไฟล์/หน้า 1 ต่อไฟล์
- **โหลดโมเดลทุกงาน** เพราะเปิด child ใหม่ต่องาน (ราว 1 นาทีต่อหน้าบนเครื่องผู้พัฒนา)
- **ไฟล์ใน temp ค้างได้ถึง ~2 เท่าของ TTL** หลังงานจบ (ช่วงตื่น sweeper = TTL)
- **กรอบเลขภาษียังไม่ต่อเข้า flow หลัก** (มีเฉพาะในเว็บเดโม)
- **ไม่มีตัวตรวจลายมือและ `model_conf`** ([07](07-handwriting-and-field-confidence.md)) · check `reader_complete` ไม่ไหลเข้าสถานะในเส้นทาง service (3.5)
- ตรวจชนิดไฟล์ด้วยนามสกุลเท่านั้น
- ไม่มี Docker/deployment, ไม่มี HITL เชื่อมระบบบัญชี ([13](13-system-overview.md) เฟส 4–5)
- ค่ารอใน integration test (`MARGIN_S` 30 วินาที) เป็นค่าประมาณของผู้เขียนเทสต์ ไม่ได้วัด

---

## 10. ข้อความในเอกสารอื่นที่ไม่ตรงกับโค้ดแล้ว

ตรวจเมื่อเขียนเอกสารนี้ (ไม่ได้แก้ไฟล์เหล่านั้น):

| ที่ | ข้อความ | ความจริงในโค้ด |
|---|---|---|
| `docs/13-system-overview.md` บรรทัด 19 | เฟส 3 "ยังขาด TTL อัตโนมัติ ขนาดไฟล์ RQ" | TTL อัตโนมัติ (sweeper) และจำกัดขนาดไฟล์ (413) ทำแล้ว เหลือแต่ RQ ที่ผู้ใช้เลือกไม่ทำ |
| `docs/13-system-overview.md` บรรทัด 17 | เฟส 1 "Sync/Async API ยังไม่ออกแบบจริง" | มี endpoint จริง; service จริงเป็นแบบรอจนจบ (sync-style) โหมด 202 ยังอยู่ใน `create_app` |
| `docs/00-setup-and-usage.md` บรรทัด 249 | "ไฟล์อัปโหลดใน temp ยังค้างจนกว่าจะมีตัวกวาด TTL (ยังไม่ทำ)" | มีตัวกวาดแล้ว (`create_app` lifespan, `TaskStore.expire`) บรรทัด 262 ในไฟล์เดียวกันพูดถูก |
| `docs/14-fastapi-tdd-plan.md` ตารางหัวข้อ "เป้าหมาย" และบรรทัด 7, 12 | `POST` ตอบ 202 + `task_id` ทันที | จริงเฉพาะ `create_app` เปล่า ๆ; service จริง (`create_cli_app`) ตอบ 200 + `TaskStatus` หลังงานจบ (ตารางสถานะท้ายไฟล์ถูกแล้ว) |
| `docs/14-fastapi-tdd-plan.md` หัวข้อ "ยังไม่ตัดสิน" (บรรทัด 67–70) | ขนาดไฟล์/TTL ยังไม่ตัดสิน | ตัดสินแล้ว (10 MB, 1800 วินาที) ตามสถานะท้ายไฟล์ |
| `src/fin_extractor/validation/evidence.py:259` (ข้อความที่ผู้ใช้เห็นใน review) | "ไม่มีค่านี้สถานะจะเป็น failed" | ไม่มีสถานะ `failed` ในผล: ค่าคือ `incomplete` (`scoring.py` `Status`) |
| `configs/default.yaml:152` (คอมเมนต์) | "ยอดที่ใช้ตัดสิน failed" | เช่นเดียวกัน ควรเป็น `incomplete` |

## 11. ส่วนที่เพิ่มหลัง commit `67daa35` (2026-12-14)

```mermaid
flowchart LR
    U["นักบัญชี (เบราว์เซอร์)"] --> F["Flask UI (ui/)"]
    F -->|enqueue| Q[("Redis / RQ")]
    Q --> W["worker"]
    W -->|POST /api/v1/ocr/extract| A["FastAPI service"]
    A --> P["pipeline: extract → validate/review → decide"]
    P -->|ExtractionResult 4.2 + decision| A
    W --> M[("MongoDB: documents / ledger / edits")]
    F <--> M
```

- **decide** (ท้าย `build_result`): `decision.mode` = off | shadow | enabled เพิ่มบล็อก `decision` ใน JSON (schema 4.2) ไม่ต้องแก้ API ดู [16](16-decision-engine.md)
- **ui/**: หน้า review + ledger + edit log ดู [17](17-review-ui.md)
- CLI `fin-extractor decide <path>` รัน decide ซ้ำบนผลที่เก็บไว้โดยไม่ OCR

### เพิ่มหลังจากนั้น (2026-12-14, docs/18)

- **async + webhook:** `POST /api/v1/ocr/tasks` (multipart + `callback_url` ไม่บังคับ) ตอบ 202 + `task_id` ทันที ถามผลด้วย `GET /api/v1/ocr/tasks/{id}` เหมือนเดิม · `/extract` ไม่เปลี่ยน (ยังรอจนจบ 200) · webhook: ต้องมีโฮสต์ใน `api.webhook.allowed_hosts` (ว่าง = ปิด ค่าตั้งต้น) และ env `WEBHOOK_SECRET` · ส่งครั้งเดียวไม่ลองซ้ำ body = `TaskStatus` เซ็น `X-Signature: sha256=<HMAC>` · ผลการส่งอยู่ที่ `webhook` ใน `GET tasks/{id}` ล้มแล้วงานยังเป็น done
- **`duration_s`** ใน `TaskStatus` (วินาทีที่รันจริง ไม่รวมรอคิว) ไว้วัด latency
- **`FIN_API_HOST`**: ค่าตั้งต้น 127.0.0.1 ตั้งเป็น IP อื่นได้ (container ใช้ 0.0.0.0) ค่าผิด = หยุด ไม่ผูกทุกอินเทอร์เฟซเงียบ ๆ
- **Docker:** `Dockerfile` + โปรไฟล์ `ocr` ใน `docker-compose.yml` (api + ollama) ยังไม่เคย build จริง
- **วัดผล:** `fin_extractor.evaluation` (CER, latency p50/p95, report) + `scripts/eval/evaluate_report.py`

