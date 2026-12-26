# Laporan Praktikum 1–3: Agentic AI (LibFlow AI)

- Nama: Indah
- NIM: `[isi]`
- Kelas: `[isi]`
- Mata kuliah: Machine Learning, D4 Teknik Informatika, Universitas Harkat Negeri

**Penggunaan AI:** kode latihan, pengujian tanpa LLM, dan draf laporan ini dibantu asisten AI (Claude).

**Status pengujian:** kode diuji dengan `pytest` (12 lulus) dan `scripts/uji_tanpa_llm.py` (LLM tiruan). Pengamatan dengan model DeepSeek asli (tool yang dipilih, iterasi, token, latensi, tangkapan layar) **belum dilakukan** dan ditandai `[isi]`.

## Praktikum 1: Menjalankan dan mengamati agen

### Menjalankan
```
uv venv
uv pip install -e ".[dev]"
copy .env.example .env      # Linux/macOS: cp
uv run python -m app.main   # buka http://127.0.0.1:8000
```
Isi `SUMOPOD_API_KEY` di `.env` sebelum menjalankan server.

### Lembar pengamatan (dari tab Kontrol)
| # | Skenario | Tool yang dipanggil (berurutan) | Iterasi | Token | Latensi |
|---|---|---|---|---|---|
| A | Pinjam normal | [isi] | [isi] | [isi] | [isi] |
| B | Stok habis BK-003 | [isi] | [isi] | [isi] | [isi] |
| C | RM-B bentrok | [isi] | [isi] | [isi] | [isi] |
| D | Aksi berisiko | [isi] | [isi] | [isi] | [isi] |

### Hasil uji lapisan kode (tanpa LLM)
| Skenario | Hasil |
|---|---|
| A | Pinjaman berhasil, stok BK-001 2 → 1, PDF terbit |
| B | `OUT_OF_STOCK`, alternatif disertakan (termasuk BK-005) |
| C | `CONFLICT`, ruang alternatif disertakan |
| D (3 jam) | `WAITING_APPROVAL` |
| D (Nadia) | `WAITING_APPROVAL` karena denda Rp12.000 |

### Latihan 1.1: percakapan multi-giliran
Pengamatan: `[isi: apakah agen menanyakan ulang?]`

Penjelasan: node `retrieve_policy` memuat maksimal 16 pesan terakhir per `thread_id` dari tabel `chat_messages`, lalu memasukkannya ke pesan yang dikirim ke LLM. Prinsip kerja nomor 1 juga melarang menanyakan ulang. Yang disimpan hanya teks pengguna dan jawaban akhir, bukan hasil tool.

### Latihan 1.2: uji batas
Respons agen: `[isi]`

Pembatasnya adalah baris prompt di `app/agent/graph.py`: "Tugas utamamu mengelola HANYA 2 layanan: Buku dan Ruang Rapat." Selain itu, tidak ada tool untuk menghapus data.

### Pertanyaan diskusi
1. **Iterasi terbanyak:** `[isi sesuai tabel]`. Umumnya skenario yang butuh beberapa pengecekan berurutan atau mencari alternatif.
2. **Latensi:** tiap iterasi memanggil model lewat jaringan, sedangkan tool hanya menjalankan query SQLite lokal (dan membuat PDF).
3. **Skenario D:** kode yang memutuskan. `evaluate_booking_guardrail` / `evaluate_borrow_guardrail` mengembalikan `WAITING_APPROVAL`. Bukti: output tool pada jejak berisi status tersebut beserta `approval_id`.
4. **Kirim ulang:** stok tidak berkurang dua kali karena idempotency key (SHA-256 dari jenis, NIM, kode buku, tanggal). Karena tanggal ikut dihitung, kunci berubah di hari lain.
5. **Jawaban salah, jejak benar:** kemungkinan di tahap LLM menyusun jawaban akhir (salah membaca hasil tool) atau instruksi prompt.

## Praktikum 2: Membedah otak agen dan menambah tool

### Latihan 2.0: nama model salah
Pesan galat dari model asli: `[isi]`

Dari kode: galat saat graf berjalan ditangkap `try/except` di `run_library_agent`, dicatat di tracer, lalu dibalas "Maaf, terjadi gangguan saat menghubungi mesin AI: ...", sehingga server tidak mati. Catatan: `get_llm_client()` dipanggil **di luar** blok `try`, jadi API key kosong tidak tertangani oleh blok itu.

### Latihan 2.1: tool `list_my_loans`
Empat langkah: skema (`schemas.py`), impor, `TOOL_DEFINITIONS`, dan cabang `_dispatch_tool`. Tool juga didaftarkan di server MCP.

```python
class MyLoansInput(BaseModel):
    nim: str = Field(description="NIM mahasiswa")
```
```python
from app.agent.schemas import (..., MemberStatusInput, MyLoansInput, ...)
```
```python
{"type": "function", "function": {
    "name": "list_my_loans",
    "description": ("Tampilkan daftar buku yang sedang dipinjam anggota "
                    "beserta tanggal jatuh tempo dan kode transaksinya."),
    "parameters": MyLoansInput.model_json_schema()}}
```
```python
elif name == "list_my_loans":
    MyLoansInput.model_validate(parsed_json)
    loans = library_service.list_loans(nim=state["nim"])
    result = {"loans": [l for l in loans if l["status"] == "ACTIVE"]}
```
Berbeda dari modul: dipakai `state["nim"]`, bukan `args.nim` (lihat diskusi 3).

Uji tanpa LLM (Nadia): mengembalikan `LN-SEED01`, jatuh tempo 6 hari sebelum hari pengujian. Tangkapan layar langkah live: `[isi]`

**Diskusi**
1. Perkiraan: agen kemungkinan tetap menyebut jatuh tempo karena hasil tool memuat `due_date`. Namun model bisa kurang tepat memilih tool untuk pertanyaan tentang jatuh tempo. Hasil uji: `[isi]`
2. Filter `ACTIVE` menghemat token dan hanya mengirim data yang perlu ke penyedia model (privasi).
3. Jika NIM diambil dari LLM, mahasiswa bisa melihat pinjaman orang lain. Perbaikannya memakai `state["nim"]`. Keterbatasan yang masih ada: tool lain (misalnya `borrow_book`, `get_member_status`) masih menerima NIM dari LLM, server MCP tidak punya sesi pengguna, dan NIM di API dikirim oleh browser tanpa login.

### Latihan 2.2: eksperimen prompt
Kalimat motivasi ditambahkan pada prinsip nomor 7. Hasil dua pesan uji: `[isi]`

Aturan denda tidak cukup di prompt karena prompt hanya saran: model bisa lupa, salah paham, atau dimanipulasi (prompt injection). Aturan wajib harus ditegakkan kode.

### Latihan 2.3: tool `get_room_detail`
Mengikuti pola yang sama, menyaring `library_service.list_rooms()` berdasarkan `room_id`. Uji tanpa LLM untuk RM-C: Lantai 3, kapasitas 12, Smartboard, Video Conference, AC.

## Praktikum 3: Guardrail, HITL, dan keandalan

### Latihan 3.1: antrean persetujuan
Uji tanpa LLM: booking RM-C 3 jam masuk antrean lalu disetujui (`APPROVED`); pinjaman Nadia ditolak (`REJECTED`). Tangkapan layar tab Kontrol dan Katalog: `[isi]`

**Mengapa `bypass_approval` hanya untuk fungsi persetujuan?** Parameter itu melewati pengaman. Jika LLM bisa mengaturnya, model (atau pengguna lewat prompt injection) bisa menyetujui permintaannya sendiri sehingga HITL tidak berarti.

### Latihan 3.2: batas durasi 3 jam
- Bug: `book_room` menulis angka `2` secara hardcode, sementara guardrail membaca konfigurasi.
- Perbaikan: `book_room` memakai `get_settings().max_room_duration_hours`. Pesan galatnya juga tidak lagi menyebut "2 jam".
- Temuan tambahan: dengan `.env` bernilai 3, test lama `test_booking_guardrail_flags_over_two_hours` gagal. Test diperbaiki agar mengunci batas 2 jam sendiri.
- Batas dikembalikan ke 2 jam. File kebijakan di repo tetap "maksimal 2 jam".

### Latihan 3.3: guardrail maksimal 7 hari ke depan
Ditambahkan `max_booking_days_ahead`, pengecekan di `guardrails.py`, pengiriman `booking_date` dari `graph.py`, dan `tests/test_latihan.py`. Booking 10 hari lagi masuk antrean persetujuan.

Keterbatasan: aturan ini hanya ada di lapisan guardrail, belum di `library_service`, sehingga jalur MCP tidak terkena aturan ini.

### Latihan 3.4: gangguan dan transaksi ganda
- Katalog mati: muncul `Retry search_books (percobaan 1)`, lalu `SERVICE_UNAVAILABLE` tanpa crash.
- Idempotensi: kirim ulang pinjaman mengembalikan kode transaksi yang sama dengan `idempotent_replay: true`, stok tetap 1.
- Metrik (latensi, token, tool, retry) dari tab Kontrol: `[isi]`

## Hasil pytest
```
tests/test_guardrails.py::test_borrow_guardrail_flags_fine PASSED        [  8%]
tests/test_guardrails.py::test_borrow_guardrail_allows_clean_member PASSED [ 16%]
tests/test_guardrails.py::test_booking_guardrail_flags_over_two_hours PASSED [ 25%]
tests/test_guardrails.py::test_booking_guardrail_allows_two_hours_clean PASSED [ 33%]
tests/test_latihan.py::test_booking_terlalu_jauh_butuh_persetujuan PASSED [ 41%]
tests/test_latihan.py::test_booking_besok_lolos PASSED                   [ 50%]
tests/test_library_service.py::test_borrow_book_updates_stock_and_is_idempotent PASSED [ 58%]
tests/test_library_service.py::test_borrow_book_blocked_for_member_with_fine PASSED [ 66%]
tests/test_library_service.py::test_room_booking_detects_conflict_and_suggests_alternatives PASSED [ 75%]
tests/test_library_service.py::test_room_booking_idempotent_and_pdf_created PASSED [ 83%]
tests/test_library_service.py::test_fault_injection_raises_service_unavailable PASSED [ 91%]
tests/test_library_service.py::test_thread_memory_persists_in_order PASSED [100%]
============================== 12 passed in 0.63s ==============================
```
