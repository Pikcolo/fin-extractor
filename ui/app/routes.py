import os
import uuid

from flask import (Blueprint, Response, current_app, flash, jsonify, redirect, render_template,
                   request, url_for)
from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.utils import secure_filename

from . import review as rv
from .export import XLSX_MIME, build_workbook
from .repo import now_iso

bp = Blueprint("ui", __name__)

ALLOWED_EXT = {".jpg", ".jpeg", ".png", ".pdf", ".tif", ".tiff", ".bmp", ".webp"}


def repo():
    return current_app.repo


def _user() -> str:
    # ยังไม่มี auth: รับชื่อจาก header X-User หรือช่องชื่อในฟอร์มเท่านั้น
    return (request.headers.get("X-User") or request.form.get("approved_by") or "").strip()


@bp.app_errorhandler(RequestEntityTooLarge)
def too_large(_e):
    flash(f"ไฟล์ใหญ่เกินกำหนด (สูงสุด {current_app.config['MAX_UPLOAD_MB']} MB)", "error")
    return redirect(url_for("ui.index"))


@bp.get("/health")
def health():
    return jsonify(status="ok")


@bp.get("/")
def index():
    docs = repo().list_documents()
    for d in docs:
        d["attention"] = rv.attention_count(d.get("results")) if d["status"] == "done" else None
    return render_template("index.html", docs=docs)


@bp.get("/how-it-works")
def how():
    """อธิบาย flow ทั้งระบบและที่มาของระดับความมั่นใจ (เนื้อหาตรงกับ docs/16-decision-engine.md)."""
    return render_template("how.html")


@bp.post("/upload")
def upload():
    f = request.files.get("file")
    if not f or not f.filename:
        flash("กรุณาเลือกไฟล์ก่อนอัปโหลด", "error")
        return redirect(url_for("ui.index"))
    ext = os.path.splitext(f.filename)[1].lower()
    if ext not in ALLOWED_EXT:
        flash("ไม่รองรับไฟล์ชนิดนี้ (รองรับ: " + ", ".join(sorted(ALLOWED_EXT)) + ")", "error")
        return redirect(url_for("ui.index"))
    blob = f.read()
    if not blob:
        flash("ไฟล์ว่างเปล่า", "error")
        return redirect(url_for("ui.index"))
    if len(blob) > current_app.config["MAX_UPLOAD_MB"] * 1024 * 1024:
        flash(f"ไฟล์ใหญ่เกินกำหนด (สูงสุด {current_app.config['MAX_UPLOAD_MB']} MB)", "error")
        return redirect(url_for("ui.index"))

    doc_id = uuid.uuid4().hex
    os.makedirs(current_app.config["UPLOAD_DIR"], exist_ok=True)
    path = os.path.abspath(os.path.join(current_app.config["UPLOAD_DIR"], doc_id + ext))
    with open(path, "wb") as fh:
        fh.write(blob)
    repo().create_document({
        "id": doc_id, "filename": secure_filename(f.filename) or doc_id + ext, "upload_path": path,
        "status": "queued", "error": None, "created_at": now_iso(), "results": [], "approved": False})
    current_app.dispatcher.enqueue(doc_id)
    return redirect(url_for("ui.document", doc_id=doc_id))


def _doc_or_404(doc_id):
    doc = repo().get_document(doc_id)
    if not doc:
        from flask import abort
        abort(404)
    return doc


@bp.get("/documents/<doc_id>/status")
def status(doc_id):
    d = _doc_or_404(doc_id)
    return jsonify(status=d["status"], error=d.get("error"), approved=bool(d.get("approved")))


@bp.post("/documents/<doc_id>/retry")
def retry(doc_id):
    d = _doc_or_404(doc_id)
    if d["status"] != "failed":
        return redirect(url_for("ui.document", doc_id=doc_id))
    if not os.path.exists(d.get("upload_path") or ""):
        flash("ไม่พบไฟล์ต้นฉบับแล้ว กรุณาอัปโหลดใหม่", "error")
        return redirect(url_for("ui.index"))
    repo().update_document(doc_id, status="queued", error=None)
    current_app.dispatcher.enqueue(doc_id)
    return redirect(url_for("ui.document", doc_id=doc_id))


@bp.get("/documents/<doc_id>")
def document(doc_id):
    d = _doc_or_404(doc_id)
    if d.get("approved"):
        flash("เอกสารนี้อนุมัติแล้ว แสดงค่าที่บันทึกในบัญชีแยกประเภท", "info")
        return redirect(url_for("ui.ledger_detail", doc_id=doc_id))
    if d["status"] != "done":
        return render_template("progress.html", doc=d)
    return render_template("review.html", doc=d, pages=rv.build_pages(d["results"]))


@bp.post("/documents/<doc_id>/approve")
def approve(doc_id):
    d = _doc_or_404(doc_id)
    if d.get("approved"):
        flash("เอกสารนี้อนุมัติไปแล้ว แก้ไขไม่ได้ (ledger เป็นแบบเพิ่มอย่างเดียว)", "error")
        return redirect(url_for("ui.ledger_detail", doc_id=doc_id))
    if d["status"] != "done":
        flash("เอกสารยังประมวลผลไม่เสร็จ", "error")
        return redirect(url_for("ui.document", doc_id=doc_id))

    user = _user()
    errors = [] if user else ["กรุณาระบุชื่อผู้อนุมัติ"]
    per_page = []
    for i, result in enumerate(d["results"]):
        vals, absent = rv.parse_form(request.form, i)
        errors += rv.validate_page(result, i, vals, absent)
        per_page.append(vals)
    if errors:
        for e in errors:
            flash(e, "error")
        pages = rv.build_pages(d["results"])
        rv.apply_form(pages, request.form)
        return render_template("review.html", doc=d, pages=pages, approver=user), 400

    # atomic: ผู้ที่มาก่อนเท่านั้นที่ผ่าน กันกดซ้ำ/สองคนพร้อมกัน
    if not repo().mark_approved(doc_id):
        flash("เอกสารนี้อนุมัติไปแล้ว แก้ไขไม่ได้", "error")
        return redirect(url_for("ui.ledger_detail", doc_id=doc_id))

    ts = now_iso()
    ledger, edits = [], []
    for i, (result, vals) in enumerate(zip(d["results"], per_page)):
        rows = rv.build_diff(result, i, vals)
        ledger.append({"document_id": doc_id, "page": i + 1, "filename": d["filename"],
                       "values": rv.final_values(rows), "approved_by": user, "approved_at": ts})
        edits += [{**r, "document_id": doc_id, "user": user, "ts": ts} for r in rows]
    repo().add_ledger(ledger)
    repo().add_edits(edits)
    flash("อนุมัติและบันทึกลงบัญชีแยกประเภทแล้ว", "success")
    return redirect(url_for("ui.ledger_detail", doc_id=doc_id))


@bp.get("/ledger")
def ledger():
    return render_template("ledger.html", entries=repo().list_ledger())


def _xlsx(entries, filename):
    return Response(build_workbook(entries), mimetype=XLSX_MIME,
                    headers={"Content-Disposition": f"attachment; filename={filename}"})


@bp.get("/ledger.xlsx")
def ledger_xlsx():
    return _xlsx(repo().list_ledger(), "ledger.xlsx")


@bp.get("/ledger/<doc_id>/export.xlsx")
def ledger_detail_xlsx(doc_id):
    entries = repo().ledger_for_document(doc_id)
    if not entries:
        from flask import abort
        abort(404)
    return _xlsx(entries, "ledger-" + secure_filename(doc_id) + ".xlsx")


@bp.get("/ledger/<doc_id>")
def ledger_detail(doc_id):
    entries = repo().ledger_for_document(doc_id)
    if not entries:
        from flask import abort
        abort(404)
    return render_template("ledger_detail.html", entries=entries, label=rv._label)


@bp.get("/stats")
def stats():
    st = rv.edit_stats(repo().list_edits(), current_app.config.get("STATS_MIN_N"))
    return render_template("stats.html", st=st, min_n=current_app.config.get("STATS_MIN_N"))
