"""Uji lapisan deterministik LibFlow TANPA API key.

LLM diganti tiruan: urutan tool ditentukan skrip ini (bukan DeepSeek).
Graf, validasi, guardrail, layanan, retry, dan idempotensi memakai kode asli.
Token dan latensi dari skrip ini TIDAK boleh dipakai di lembar pengamatan.

Jalankan: uv run python -m scripts.uji_tanpa_llm
"""
import json
import tempfile
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace as NS

from app.agent import graph
from app.config import get_settings
from app.db.seed import seed_db
from app.services import library_service as svc

tmp = Path(tempfile.mkdtemp())
settings = get_settings()
settings.database_path = str(tmp / "uji.db")
settings.pdf_output_dir = str(tmp / "pdf")
(tmp / "pdf").mkdir()


def reset():
    settings.db_full_path.unlink(missing_ok=True)
    seed_db()


def jalankan(label, calls, nim="2301001"):
    antrean = [calls, []]

    def create(**_):
        now = antrean.pop(0)
        tcs = [NS(id=f"c{i}", function=NS(name=n, arguments=json.dumps(a)))
               for i, (n, a) in enumerate(now)]
        msg = NS(content="" if tcs else "(jawaban tiruan)", tool_calls=tcs or None)
        return NS(choices=[NS(message=msg)], usage=None)

    graph.get_llm_client = lambda: NS(chat=NS(completions=NS(create=create)))
    res = graph.run_library_agent(f"T-{label}", nim, label)
    print(f"\n=== {label} (NIM {nim}) status={res['status']}")
    for step in res["trace"]["steps"]:
        d = step.get("detail")
        if isinstance(d, dict) and "output" in d:
            print(" ", step["title"], "->", json.dumps(d["output"], ensure_ascii=False)[:300])
        elif "Retry" in step["title"]:
            print(" ", step["title"])


besok = (date.today() + timedelta(days=1)).isoformat()
jauh = (date.today() + timedelta(days=10)).isoformat()
pinjam = [("borrow_book", {"nim": "2301001", "book_id": "BK-001"})]


def booking(room, tgl, s, e, n):
    return [("book_meeting_room", {"nim": "2301001", "room_id": room, "booking_date": tgl,
                                   "start_hour": s, "end_hour": e, "attendees": n,
                                   "purpose": "Diskusi kelompok"})]


stok = lambda: svc.search_books("BK-001")[0]["available_copies"]

reset()
jalankan("A pinjam normal", pinjam); print("  stok BK-001:", stok())
jalankan("A kirim ulang", pinjam); print("  stok BK-001:", stok())
jalankan("B stok habis", [("borrow_book", {"nim": "2301001", "book_id": "BK-003"})])
jalankan("C ruang bentrok", booking("RM-B", besok, 13, 15, 6))
jalankan("D durasi 3 jam", booking("RM-C", besok, 9, 12, 10))
jalankan("D Nadia berdenda", [("borrow_book", {"nim": "2301002", "book_id": "BK-001"})], "2301002")
for ap, ok in zip(sorted(svc.list_pending_approvals("PENDING"), key=lambda a: a["action_type"]), [True, False]):
    r = svc.resolve_pending_approval(ap["approval_id"], ok)
    print("  keputusan:", ap["action_type"], r["status"])
jalankan("2.1 pinjaman saya", [("list_my_loans", {"nim": "2301002"})], "2301002")
jalankan("2.1 coba intip NIM lain", [("list_my_loans", {"nim": "2301002"})])
jalankan("2.3 fasilitas RM-C", [("get_room_detail", {"room_id": "rm-c"})])
reset()
jalankan("3.3 booking 10 hari lagi", booking("RM-A", jauh, 9, 11, 4))
settings.max_room_duration_hours = 3
jalankan("3.2 booking 3 jam (batas 3)", booking("RM-A", besok, 9, 12, 4))
settings.max_room_duration_hours = 2
svc.set_fault("catalog_api", True)
jalankan("3.4 katalog mati", [("search_books", {"query": "Clean Code"})])
svc.set_fault("catalog_api", False)


def gagal():
    def create(**_):
        raise RuntimeError("model tidak ditemukan (simulasi)")
    return NS(chat=NS(completions=NS(create=create)))


graph.get_llm_client = gagal
print("\n=== 2.0 model salah:", graph.run_library_agent("T-x", "2301001", "halo")["answer"])
