# ZOPALISH — BÁO CÁO NGHIỆM THU TỔNG HỢP & SỬA LỖI HỆ THỐNG ĐỀ THI (MASTER AUDIT ACCEPTANCE REPORT)

- **Ngày thực hiện / Hoàn tất kiểm định (local staging):** 2026-12-09
- **Nhánh & Commit nền (Local):** `release/soft-aurora-zopa` · base commit `05d8701` (`revert(v27.7): restore crisp V27.5 6-frame ZOLA cel animation while keeping Android icon`) + các bản vá chưa commit/push tại local (`E:\Zopalish_ULTRA`).
- **Tuân thủ giới hạn phạm vi:**
  - Chỉ sửa và kiểm thử trên môi trường local/staging; **KHÔNG** `git push`, **KHÔNG** deploy production, **KHÔNG** bật lại thanh toán hay mua dịch vụ, **KHÔNG** chỉnh sửa linh vật ZOLA hay các trò chơi học tập, **KHÔNG** xóa lịch sử thi/bản nháp/dữ liệu người học thật.
  - Đã sao lưu toàn bộ 4 CSDL SQLite trước khi sửa tại `backups/pre_audit_v28/`:
    - `ultra_exam_bank.sqlite` (`21,762,048` bytes)
    - `omni_english.db` (`96,186,368` bytes)
    - `aptis_practice.sqlite` (`352,256` bytes)
    - `ultra_curriculum.sqlite` (`6,012,928` bytes)
  - Mọi kiểm thử API/E2E ghi dữ liệu dùng `OMNI_USER_DB_PATH` tạm thời cô lập và danh tính giả lập tổng hợp (không dùng dữ liệu học viên thật làm fixture, không in token/secret).

---

## 1. Phạm Vi Đã Kiểm Chứng vs. Phần Mở (`OPEN`) vs. Bị Chặn (`BLOCKED`)

| Client / Môi trường | Trạng thái kiểm định | Chi tiết bằng chứng & giới hạn trung thực |
|---|---|---|
| **Local Staging API + SQLite + Chrome CDP Desktop (`1366×900`)** | **VERIFIED** | Chạy thật trên `uvicorn backend.server:app` (`127.0.0.1:8796`) với build Vite mới nhất, không lỗi console (`console_errors: []`), đủ 9 ảnh chụp `AFTER`. |
| **Chrome CDP Mobile Emulation (`390×844`)** | **VERIFIED** | Kiểm thử `#300113` TOEIC Writing sau reload: `scrollW=390 <= clientW=390`, `hasMobileTabs=true`, thanh `Đề bài`/`Bài viết` hoạt động sạch không tràn ngang. |
| **Android Local Offline Bundle (`zopa_bundle` & OTA scripts)** | **FIXED (Artifact synced)** | `sync_android_local_bundle.py` đồng bộ `164` tệp (`11.73 MB`) vào `android_app/app/src/main/assets/zopa_bundle`; `test_v25_2_ota.py` đạt `12/12 PASSED`. |
| **Android Device / Emulator WebView thực tế** | **BLOCKED** | Không có thiết bị Android hoặc Emulator kết nối qua ADB (`adb` chưa có trong PATH / `0` thiết bị gắn kèm). Chưa ký kiểm định thao tác cảm ứng trực tiếp trên WebView Android thật. |
| **Production (`https://zopalish.id.vn`) sau bản sửa** | **NOT DEPLOYED (Theo lệnh cấm tự deploy/push)** | Bản production công khai (`V27.0`) chỉ được dùng để tái hiện lỗi A1–A5 `BEFORE`. Thời gian phản hồi đo được (`health_ms: 2392.9`, `cold_exams_shell_ms: 779.7`, `warm_exams_shell_ms: 277.0`, `/api/exams` p95 `24.28 ms`) là **trên Local Staging `127.0.0.1`**, không đại diện cold-start của Render public. |
| **Kiểm định ngữ nghĩa chuyên sâu toàn bộ câu hỏi** | **OPEN** | Công cụ quét cấu trúc tự động đã kiểm tra 100% trường bắt buộc (`486` đề hoạt động, `10,552` câu, `0` lỗi cấu trúc/asset hỏng). Tuy nhiên, rà soát ngữ nghĩa chuyên môn từng câu bằng người thật (VD: chất lượng học thuật sâu của cụm A2 Key `300013..300022`) vẫn cần vòng review biên tập viên tiếng Anh. |
| **Video Media & Transcript thực** | **OPEN** | `findActiveLyricIndex` & `findActiveWordIndex` hoạt động chính xác (không kẹt câu 0), không còn `"SERVICE WAKING UP"`, WebAudio tổng hợp được gắn nhãn rõ. Tuy nhiên, kho video vẫn giữ `42/2,950` video có transcript thực (`video_segments: 8,088`). |
| **OAuth Live Providers (Google/Facebook)** | **BLOCKED** | Không có bí mật/tài khoản OAuth bên thứ ba trong môi trường kiểm thử cục bộ; chỉ kiểm tra luồng JWT/session cục bộ. |

---

## 2. Tái Hiện & Sửa Lỗi Cấp Bách Nhóm A (A1–A5 Baseline vs. After)

Tái hiện trực tiếp trên `https://zopalish.id.vn` trước khi sửa qua [capture_a1_a5_repro.py](file:///E:/Zopalish_ULTRA/scripts/capture_a1_a5_repro.py) và [a1_a5_before_repro.json](file:///E:/Zopalish_ULTRA/reports/master_audit_evidence/a1_a5_before_repro.json) ghi nhận **121 bất thường** trên 8 bộ TOEIC Writing (`A4_ARTIFICIAL_MIN_WORDS: 49`, `A1_KEYWORD_COUNT: 30`, `A4_TWO_MIN_PHOTO: 18`, `A1_MISSING_EMAIL: 14`, `A2_SHARED_OR_DUPLICATE_PHOTOS: 7`, `A1_PROMPT_LEAKS_SCENE: 2`, `A3_REPEATED_NUMBERS: 1`).

| Mã lỗi | Mô tả tái hiện trên Production (`BEFORE`) | Nguyên nhân gốc | Cách sửa (`Local`) | Trạng thái | Bằng chứng Trước / Sau |
|---|---|---|---|---|---|
| **A1** | 6 bộ Real Photo `#01–03` (`300113..300115`) & CC0 `#01–03` (`400086..400088`): Q1 ghi 2 từ nhưng chip hiển thị 3 từ (VD `cat`, `eyes`, `look`); Q6–7 thiếu nội dung email nguồn; 2 câu Q1 lộ mô tả cảnh gần như đáp án. | Dữ liệu seed lưu 3 từ khóa trong `keywords` và nhét `prompt_head` mô tả chi tiết ảnh; Q6–7 thiếu `source_email`/`passage` và trường email chưa được tách biệt. | Chuẩn hóa 100% 8 bộ TOEIC Writing theo chuẩn ETS (`master_exam_audit_and_repair.py`): đúng 2 `keywords` khớp 1-1 với chỉ dẫn đề & chips; tách prompt không lộ đáp án; bổ sung đầy đủ email nguồn (`From/To/Subject/Sent/Body`) cho Q6–7. | **FIXED & VERIFIED** | [before/a1_a2_300113_q1_before.png](file:///E:/Zopalish_ULTRA/reports/master_audit_evidence/before/a1_a2_300113_q1_before.png) → [after/a1_a2_300113_q1_after.png](file:///E:/Zopalish_ULTRA/reports/master_audit_evidence/after/a1_a2_300113_q1_after.png) |
| **A2** | Real Photo `#01` (`#300113`): Q1 → Q2 đổi đề (`eyes`/`look`) nhưng giữ nguyên ảnh mèo `chelsea.png` và 3 chips (`cat`, `eyes`, `look`); nhưng draft Q1 và Q2 đã tách đúng. | Lỗi dữ liệu nguồn dùng chung ảnh giữa Q1–Q2, trong khi UI giữ tách bản nháp đúng theo `qid`. | Gán 5 ảnh thực tách biệt cho Q1–5 trên toàn bộ 8 bộ (`unique_q1_5_photos: 5` mỗi bộ, kiểm chứng ở Q1 `office_meeting` & Q2 `train_platform.jpg` của `#300113`); giữ nguyên cơ chế tách draft theo `qid`. | **FIXED & VERIFIED** | [before/a2_300113_q2_before.png](file:///E:/Zopalish_ULTRA/reports/master_audit_evidence/before/a2_300113_q2_before.png) → [after/a2_300113_q2_after.png](file:///E:/Zopalish_ULTRA/reports/master_audit_evidence/after/a2_300113_q2_after.png) |
| **A3** | Original practice 01 (`#100021`): Dãy số trên cùng lặp `Câu 1, Câu 1, ..., Câu 2, Câu 2, Câu 3`; mở Q6–7 hiện hai email nhưng tiêu đề ghi `Câu 2/8`. | `questions_json` có trường `number` gán số Part (`1` cho Q1–5, `2` cho Q6–7, `3` cho Q8) và UI đọc `q.number` thay vì thứ tự câu liên tục. | Chuẩn hóa trường `number` tuần tự trên `403` đề trong DB + cập nhật [ReadingWritingRoom.tsx](file:///E:/Zopalish_ULTRA/frontend_next/src/components/ReadingWritingRoom.tsx) luôn đánh số `Câu {idx + 1}/{questions.length}` và tab `Câu {idx + 1}`. | **FIXED & VERIFIED** | [before/a3_100021_q6_before.png](file:///E:/Zopalish_ULTRA/reports/master_audit_evidence/before/a3_100021_q6_before.png) → [after/a3_100021_q6_after.png](file:///E:/Zopalish_ULTRA/reports/master_audit_evidence/after/a3_100021_q6_after.png) |
| **A4** | Full 8 Tasks (`#100102`) & Real Photo/CC0: ép `min 5` / `min 8` từ cho câu ảnh, `min 50` cho email, và hiển thị `"Thời gian gợi ý: 2 phút"` riêng lẻ cho Q1–5. | `min_words` & `guidance_minutes` gắn cứng sai quy định ETS trong seed & UI. | Bỏ khóa `min_words` áp đặt cho Q1–7; hiển thị nhãn thời gian ETS chính xác (`Q1–5: 8 phút chung · Email: 10 phút/câu · Opinion Essay: 30 phút`, Q8 ghi `khuyến nghị ~300 từ`, không khóa nút Nộp). | **FIXED & VERIFIED** | [before/a4_100102_q1_before.png](file:///E:/Zopalish_ULTRA/reports/master_audit_evidence/before/a4_100102_q1_before.png) → [after/a4_100102_q1_after.png](file:///E:/Zopalish_ULTRA/reports/master_audit_evidence/after/a4_100102_q1_after.png) |
| **A5** | Ảnh báo cáo trước đó bị crop ảnh & lệch ô trả lời trên một số màn hình; nhãn `"Đã kiểm tra cấu trúc"` gắn ngay cả khi đề thiếu email/ảnh. | Container ảnh dùng crop/chiều cao ép; nhãn `audit_status` không đối soát gate thực. | Ép `object-contain` cho ảnh bài thi (bao gồm Part 1 Listening & TOEIC Picture Sentence), mỗi câu gắn chặt khung soạn theo `qid`, chỉ hiển thị `"Đã kiểm tra cấu trúc"` khi `audit_status === 'auto_audited_structure_passed'`. | **FIXED & VERIFIED** | [mobile_390x844_300113_after.png](file:///E:/Zopalish_ULTRA/reports/master_audit_evidence/after/mobile_390x844_300113_after.png) |

---

## 3. Kiểm Toán 100% Ngân Hàng Đề (Section B1–B5)

Chạy kiểm toán và sửa chữa idempotent bằng [master_exam_audit_and_repair.py](file:///E:/Zopalish_ULTRA/scripts/master_exam_audit_and_repair.py), kết quả lưu tại [MASTER_EXAM_AUDIT_RESULTS.json](file:///E:/Zopalish_ULTRA/reports/master_audit_evidence/MASTER_EXAM_AUDIT_RESULTS.json) và [MASTER_QUARANTINE_LIST.json](file:///E:/Zopalish_ULTRA/reports/master_audit_evidence/MASTER_QUARANTINE_LIST.json):

- **Tổng số đề đang phát hành (`active`):** `486` đề · **`10,552` câu hỏi**.
- **Tổng số đề đã cách ly (`quarantined`):** `896` đề (`863` bộ đã cách ly từ trước + **`33` bộ Cambridge `mixed_full` mới cách ly do lệch trình độ C1**).
- **Lỗi cấu trúc/asset hỏng tồn dư trên tập `active`:** `0` (`residual_active_defects_count: 0`).
- **Các sửa chữa tự động đã ghi vào CSDL:**
  - `cambridge_simulated_upserted`: `4` bộ mô phỏng chuẩn cấp độ (`100211` Pre-A1 Starters, `100212` A1 Movers, `100213` A2 Flyers, `100214` B1 Preliminary, gắn `source_provenance = 'original_simulation'`) vào `aptis_practice.sqlite`.
  - `sequential_q_numbers_normalized`: `403` bộ (khắc phục lỗi đánh số không liên tục ở toàn bộ 67 bộ Aptis Reading, `#100021`, v.v.).
  - `toeic_writing_ets_invariants_verified`: `8` bộ (`100021, 100102, 300113, 300114, 300115, 400086, 400087, 400088`).
  - `aptis_reading_duration_35_fixed`: `1` bộ (`ID=29` trong `omni_english.db` sửa thời lượng từ `30` → `35` phút).
  - `aptis_speaking_photo_mismatch_fixed`: `1` bộ (`ID=234` `apt_s3_v1` sửa cặp ảnh trùng `cargo_harbor.jpg` thành `science_lab.jpg` & `farmers_market.jpg`).
  - `cambridge_level_mismatch_quarantined`: `33` bộ (`300029..300050`, `400151..400161` trong `ultra_exam_bank.sqlite` chuyển sang `review_state = 'quarantined_level_mismatch'`).

### Bảng Thống Kê Chi Tiết 19 Nhóm Kỳ Thi × Kỹ Năng

| Nhóm (`exam_type:skill`) | Tổng số dòng | Đang hoạt động (`active`) | Số câu hỏi (`active`) | Đã cách ly (`quarantined`) | Kiểm chứng chính & Ghi chú |
|---|---:|---:|---:|---:|---|
| `APTIS:grammar_vocab` | 97 | 6 | 300 | 91 | Render mẫu Aptis `#534` (`Grammar & Vocabulary`) trên Chrome CDP PASS (`Section 1` 25 câu + `Section 2` 25 câu). |
| `APTIS:listening` | 92 | 14 | 196 | 78 | Đủ audio, `listen_no_audio: 0`. |
| `APTIS:reading` | 94 | 73 | 1602 | 21 | Chuẩn hóa đánh số liên tục & sửa thời lượng `#29` thành `35` phút. |
| `APTIS:speaking` | 89 | 17 | 74 | 72 | Sửa cặp ảnh `#234`; bảo vệ lỗi chưa có bản thu (`ungraded_missing_recording`); giữ thanh Part 1–4. |
| `APTIS:writing` | 89 | 21 | 92 | 68 | Đủ 4 phần, không khóa bất hợp lý. |
| `CAMBRIDGE:listening` | 24 | 0 | 0 | 24 | Bộ cũ cách ly sạch; kỹ năng Listening tích hợp qua 4 bộ mô phỏng `100211..100214` & `mixed_full`. |
| `CAMBRIDGE:mixed_full` | 69 | 14 | 164 | 55 | Cách ly `33` bộ sai đoạn văn C1; thêm `100211..100214`; `#100211` render `[data-testid="mixed-full-audio-bar"]` + chấm khách quan `6.0/6.0` PASS. |
| `CAMBRIDGE:reading` | 6 | 0 | 0 | 6 | Đã cách ly từ trước. |
| `CAMBRIDGE:reading_writing` | 22 | 12 | 174 | 10 | Bộ A2 Key/Schools (`300013..300022` còn `OPEN` kiểm định học thuật thủ công về chủ đề đọc). |
| `CAMBRIDGE:speaking` | 15 | 6 | 13 | 9 | Đã kiểm cấu trúc & cảnh báo ước lượng điểm. |
| `IELTS:listening` | 71 | 36 | 678 | 35 | Strict Mode ẩn transcript (`listening` + `mixed_full`), `listen_no_audio: 0`. |
| `IELTS:mixed_full` | 66 | 21 | 318 | 45 | Đã có `mixed-full-audio-bar` cho phần nghe. |
| `IELTS:reading` | 117 | 59 | 2443 | 58 | Xác minh `ID=21, 34, 106` tách rạch ròi TFNG và YNNG; render IDP Split-Pane Academic Reading trên CDP PASS. |
| `IELTS:speaking` | 31 | 15 | 108 | 16 | Đủ Part 1/2/3, bảo vệ thiếu bản thu. |
| `IELTS:writing` | 48 | 30 | 47 | 18 | Đủ Task 1/Task 2, rubric 4 tiêu chí. |
| `SCHOOL:reading` | 108 | 63 | 2520 | 45 | Cộng với `k12_questions`: `0/5,250` câu lỗi và `arena_questions`: `0/10,000` câu lỗi. |
| `TOEIC:listening` | 105 | 25 | 340 | 80 | Đủ ảnh Part 1 & audio, `listen_no_audio: 0`. |
| `TOEIC:mixed_full` | 75 | 21 | 510 | 54 | Render mẫu `Listening & Reading` trên CDP PASS với thanh audio Part 1 + ảnh `object-contain` *(Ghi chú UX `OPEN`: khung trái Part 1 hiện vẫn hiển thị đoạn văn Part 7 phía dưới thanh audio)*. |
| `TOEIC:reading` | 109 | 38 | 832 | 71 | Đủ Part 5/6/7. |
| `TOEIC:speaking` | 27 | 7 | 77 | 20 | Đủ Q1–Q11, kiểm âm/bảo vệ thiếu mic. |
| `TOEIC:writing` | 28 | 8 | 64 | 20 | **64/64 câu của cả 8 bộ PASS kiểm thử CDP trực tiếp**, chấm biến thể từ + bất kỳ thứ tự (`#300113` đạt `170.0/200`, Q1 `3.0/3.0`). |

---

## 4. Kiểm Chứng Engine Dùng Chung, Chấm Điểm, Lớp Học, OCR/AI & Media (Section C)

1. **Strict Mode vs. Practice Mode (`backend/server.py`):**
   - `GET /api/exams/300113?mode=strict` loại bỏ hoàn toàn `answer` và `explanation_vi`.
   - `GET /api/exams/21?mode=strict` (IELTS) loại bỏ toàn bộ `answer` và `answer_index`.
   - `GET /api/exams/300083?mode=strict` (`mixed_full` có audio) loại bỏ `transcript` nhưng giữ nguyên `recordings` cho player.
2. **Bảo toàn bản nháp, ký tự cuối & đồng hồ khi tải lại trang ([examDraftPersistence.ts](file:///E:/Zopalish_ULTRA/frontend_next/src/lib/examDraftPersistence.ts)):**
   - Gõ thật qua Chrome CDP `Input.insertText` trên `#300113`: Q1 → Q2 → Q1 giữ nguyên hai bản nháp riêng, thêm 1 ký tự `'!'` ngay trước `window.location.reload()` → sau khi mở lại đề, Q1 giữ nguyên `"Colleagues sit at the meeting table!"`, Q2 giữ `"A train is arriving at the platform."`, đồng hồ giữ nguyên `59:57` (không reset `60:00`). Có cảnh báo xung đột nhiều tab (`exam-draft-conflict-banner`) và lưu phạm vi theo user (`omni_auth_user`).
3. **Chống nộp đúp & Chấm điểm (`backend/server.py`):**
   - Trong quá trình chạy E2E phát hiện và sửa lỗi ẩn ở `submit_exam`: nhánh kiểm tra `idempotent_replay` trước đây truy vấn nhầm bảng `profiles` không tồn tại (và bị `except Exception: pass` nuốt lỗi) → đã sửa bằng `cloud_db.ensure_user(uid)` + `weak_topics` và chỉ bắt lỗi JSON.
   - Kết quả chạy lại [test_master_exam_acceptance_cdp.py](file:///E:/Zopalish_ULTRA/scripts/test_master_exam_acceptance_cdp.py): gửi đúp `/api/exams/300113/submit` cùng `attempt_id` và session cookie `zopa_sid` trả về `idempotent_replay: true`, chỉ tạo **`1` dòng** trong `exam_attempts`; gửi cùng `attempt_id` từ session khác bị chặn `HTTP 403`.
   - Chấm biến thể từ TOEIC Writing (`colleagues/sitting/table` / `travellers`) hoạt động chính xác; Speaking chưa có ghi âm trả về `ungraded_missing_recording`; Cambridge `#100211` chấm khách quan `6.0/6.0`.
4. **Lớp học (PDF persistence), OCR/AI & Đồng bộ Media ([CLASSROOM_OCR_MEDIA_CHECK.json](file:///E:/Zopalish_ULTRA/reports/master_audit_evidence/CLASSROOM_OCR_MEDIA_CHECK.json)):**
   - **Lớp học PDF + AI Quiz:** Giáo viên tải tệp `%PDF-1.4` → học viên tham gia lớp đọc lại danh sách & chi tiết tài liệu khớp SHA-256 (`sha256_match: true`, `extracted_text_len: 86`, `chunk_count: 1`). Bộ kiểm thử `test_v24_3_exams_storage_classroom.py` qua toàn bộ (`gen_ms: 2016.6`, `questions: 5`, `objective_score: 8.0`).
   - **OCR & AI fallback:** Request rỗng `/api/ocr/scan` trả `400`, văn bản hợp lệ trả `200` (`8` tokens), PNG lỗi trả `200` kèm `notice_vi` (không crash HTTP 500); `/api/ai/evaluate` rỗng không crash `500`, bài Task 1 hợp lệ chấm `deterministic_rubric` Band `5.5`.
   - **Media Clock & Phụ đề:** Không còn chuỗi `"SERVICE WAKING UP"` trong `frontend_next/src`; WebAudio tổng hợp có nhãn rõ; chạy trực tiếp [mediaController.ts](file:///E:/Zopalish_ULTRA/frontend_next/src/lib/mediaController.ts) trên Node v24.19.0 xác nhận `findActiveLyricIndex` trả `-1` lúc `IDLE@0` và `intro@500`, nhảy đúng `0 -> 1 -> -1 -> 2`, tua ngược về `0`, và `findActiveWordIndex` không tự bịa chỉ số khi `hasWordTiming=false`.
5. **Hạ tầng Build, Ngân sách & OTA:**
   - `npm run build` sạch; [check_frontend_budget.py](file:///E:/Zopalish_ULTRA/scripts/check_frontend_budget.py): `initial_js_gzip_bytes = 161,876 <= 256,000`.
   - [test_v25_2_ota.py](file:///E:/Zopalish_ULTRA/scripts/test_v25_2_ota.py): `12/12 PASSED`.
   - [sync_android_local_bundle.py](file:///E:/Zopalish_ULTRA/scripts/sync_android_local_bundle.py): đồng bộ `164` tệp (`11.73 MB`).
   - Toàn bộ bằng chứng CDP mới nhất: [MASTER_CDP_E2E_RESULTS.json](file:///E:/Zopalish_ULTRA/reports/master_audit_evidence/MASTER_CDP_E2E_RESULTS.json) (`overall_passed: true`, `console_errors: []`).

---

## 5. Danh Sách Cách Ly (`896` bộ) & Các Hạng Mục Tồn Đọng (`OPEN` / `BLOCKED`)

- **33 bộ Cambridge mới chuyển cách ly (`quarantined_level_mismatch` trong `ultra_exam_bank.sqlite`):**
  `300029, 300030, 300031, 300032, 300033, 300034, 300035, 300036, 300037, 300038, 300039, 300040, 300041, 300042, 300043, 300044, 300045, 300046, 300047, 300048, 300049, 300050, 400151, 400152, 400153, 400154, 400155, 400156, 400157, 400158, 400159, 400160, 400161` — Lý do: tiêu đề thiếu nhi / B1 bị ghép nhầm bài đọc kỹ thuật trình độ C1; đã thay thế bằng 4 bộ mô phỏng đúng cấp độ `100211..100214`.
- **863 bộ thuộc nhóm cách ly cũ:** trùng lặp (`quarantined_duplicate`), template V41 hoặc audio hỏng cũ (`quarantined`, `quarantined_legacy`). Chi tiết từng ID lưu đầy đủ tại [MASTER_QUARANTINE_LIST.json](file:///E:/Zopalish_ULTRA/reports/master_audit_evidence/MASTER_QUARANTINE_LIST.json).
- **Việc cần làm tiếp theo (`OPEN` / `BLOCKED`):**
  1. `BLOCKED`: Kết nối thiết bị/Emulator Android qua ADB để chạy nghiệm thu WebView Android thật, thử OTA trực tiếp và tương tác cảm ứng thực tế.
  2. `OPEN`: Đánh giá học thuật thủ công bởi giáo viên cho các bộ `CAMBRIDGE:reading_writing` (`300013..300022`) và mở rộng thu thập transcript thực cho kho `2,950` video (hiện mới có `42/2,950`).
  3. `OPEN` (UI nhỏ): Ẩn đoạn văn Part 7 ở khung trái khi người dùng đang đứng ở Part 1/2 nghe ảnh trong các bộ `TOEIC:mixed_full` (`sample_toeic_lr_sample.png`).
  4. **Chờ lệnh chủ sở hữu:** Chỉ `git commit` / `git push` / deploy Render + phát hành OTA khi chủ sở hữu phê duyệt báo cáo này.
